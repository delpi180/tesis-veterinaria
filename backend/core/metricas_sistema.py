"""Señales de infraestructura ("golden signals") del propio backend.

Las cuatro señales que se reportan en la tesis:

  * Latencia   — cuánto tarda en responder (p50 / p95 / p99 / máx).
  * Tráfico    — cuántas peticiones por segundo.
  * Errores    — qué proporción termina en 5xx.
  * Saturación — qué tan lleno está: CPU, memoria, hilos, pool de conexiones
                 de la BD y peticiones simultáneas.

Cómo funciona: un middleware anota cada petición en memoria (barato: una
tupla y un lock), y un hilo en segundo plano cierra la ventana cada
`intervalo` segundos, calcula los percentiles y guarda UNA fila en
`mediciones_sistema`. Se guarda en la BD porque Railway reinicia el proceso en
cada despliegue y lo que vive solo en memoria se pierde.

Solo se activa con MODULOS_TESIS: en la clínica real no corre nada de esto.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("vetlospinos.metricas")

try:                                   # opcional: sin psutil se omite CPU/memoria
    import psutil
except Exception:                      # pragma: no cover
    psutil = None

# Tope de muestras de latencia por ventana: con 60 s y tráfico normal de la
# clínica sobra; si alguien lanza una prueba de carga, se descarta lo excedente
# en vez de crecer la memoria sin límite.
MAX_MUESTRAS = 20_000
MAX_RUTAS = 60
RETENCION_DIAS = 60

_RE_ID = re.compile(r"/\d+")


def normalizar_ruta(path: str) -> str:
    """`/api/pacientes/12/historias/` -> `/api/pacientes/{id}/historias`."""
    return _RE_ID.sub("/{id}", path).rstrip("/") or "/"


def percentil(valores: list[float], p: float) -> float | None:
    """Percentil con interpolación lineal (el mismo criterio que numpy)."""
    if not valores:
        return None
    v = sorted(valores)
    if len(v) == 1:
        return float(v[0])
    k = (len(v) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return float(v[f] + (v[c] - v[f]) * (k - f))


def _r(v):
    return round(v, 1) if v is not None else None


class Recolector:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._en_vuelo = 0
        self._reiniciar(time.monotonic())
        self._proc = psutil.Process() if psutil else None
        if self._proc:
            self._proc.cpu_percent(None)   # la 1.ª lectura siempre da 0: se descarta

    def _reiniciar(self, ahora: float) -> None:
        self._inicio = ahora
        self._lat: list[float] = []
        self._total = 0
        self._e4 = 0
        self._e5 = 0
        self._rutas: dict[str, dict] = {}
        # Lo que ya está en vuelo al abrir la ventana cuenta como su piso.
        self._en_vuelo_max = self._en_vuelo

    # ── Registro (camino caliente) ──────────────────────────────────────────
    def entrar(self) -> None:
        with self._lock:
            self._en_vuelo += 1
            if self._en_vuelo > self._en_vuelo_max:
                self._en_vuelo_max = self._en_vuelo

    def salir(self, metodo: str, path: str, ms: float, estado: int) -> None:
        with self._lock:
            self._en_vuelo = max(0, self._en_vuelo - 1)
            if not path.startswith("/api/"):
                return
            self._total += 1
            if estado >= 500:
                self._e5 += 1
            elif estado >= 400:
                self._e4 += 1
            if len(self._lat) < MAX_MUESTRAS:
                self._lat.append(ms)
            clave = f"{metodo} {normalizar_ruta(path)}"
            r = self._rutas.get(clave)
            if r is None:
                if len(self._rutas) >= MAX_RUTAS:
                    return
                r = self._rutas[clave] = {"n": 0, "e5": 0, "lat": []}
            r["n"] += 1
            if estado >= 500:
                r["e5"] += 1
            if len(r["lat"]) < 2_000:
                r["lat"].append(ms)

    # ── Lectura ─────────────────────────────────────────────────────────────
    def _saturacion(self) -> dict:
        s: dict = {"hilos": threading.active_count()}
        if self._proc:
            try:
                s["cpu_pct"] = round(self._proc.cpu_percent(None), 1)
                s["mem_mb"] = round(self._proc.memory_info().rss / 1024 / 1024, 1)
                s["mem_pct"] = round(self._proc.memory_percent(), 2)
            except Exception:          # pragma: no cover
                pass
        try:
            from database import engine
            pool = engine.pool
            s["pool_en_uso"] = pool.checkedout()
            s["pool_total"] = pool.size() + max(getattr(pool, "_max_overflow", 0), 0)
        except Exception:              # pragma: no cover
            pass
        return s

    def _resumen(self, ahora: float) -> dict:
        ventana = max(ahora - self._inicio, 0.001)
        lat = self._lat
        rutas = []
        for clave, r in self._rutas.items():
            rutas.append({
                "ruta": clave,
                "n": r["n"],
                "errores_5xx": r["e5"],
                "p50_ms": _r(percentil(r["lat"], 50)),
                "p95_ms": _r(percentil(r["lat"], 95)),
                "max_ms": _r(max(r["lat"]) if r["lat"] else None),
            })
        rutas.sort(key=lambda x: x["n"], reverse=True)
        out = {
            "ventana_seg": round(ventana),
            "peticiones": self._total,
            "rps": round(self._total / ventana, 3),
            "errores_5xx": self._e5,
            "errores_4xx": self._e4,
            "tasa_error": round(self._e5 / self._total, 4) if self._total else 0.0,
            "lat_p50_ms": _r(percentil(lat, 50)),
            "lat_p95_ms": _r(percentil(lat, 95)),
            "lat_p99_ms": _r(percentil(lat, 99)),
            "lat_max_ms": _r(max(lat) if lat else None),
            "en_vuelo_max": self._en_vuelo_max,
            "rutas": rutas[:12],
        }
        out.update(self._saturacion())
        return out

    def instantanea(self) -> dict:
        """Estado de la ventana en curso, sin cerrarla."""
        with self._lock:
            return self._resumen(time.monotonic())

    def cerrar_ventana(self) -> dict:
        """Devuelve el resumen de la ventana y empieza una nueva."""
        with self._lock:
            ahora = time.monotonic()
            out = self._resumen(ahora)
            self._reiniciar(ahora)
            return out


recolector = Recolector()


# ── Persistencia ─────────────────────────────────────────────────────────────

def guardar_ventana(resumen: dict, build: str = "") -> bool:
    """Guarda la ventana en la BD. Las ventanas sin tráfico no se guardan:
    sin peticiones no hay latencia que reportar y solo ensucian el CSV."""
    if not resumen.get("peticiones"):
        return False
    from database import SessionLocal
    from models import MedicionSistema
    db = SessionLocal()
    try:
        campos = {c.name for c in MedicionSistema.__table__.columns} - {"id", "creado_en", "build"}
        db.add(MedicionSistema(**{k: v for k, v in resumen.items() if k in campos}, build=build[:20]))
        db.commit()
        return True
    except Exception:
        db.rollback()
        logger.exception("No se pudo guardar la medición del sistema")
        return False
    finally:
        db.close()


def _purgar_antiguas() -> None:
    from database import SessionLocal
    from models import MedicionSistema
    db = SessionLocal()
    try:
        corte = datetime.now(timezone.utc) - timedelta(days=RETENCION_DIAS)
        db.query(MedicionSistema).filter(MedicionSistema.creado_en < corte).delete()
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


_hilo: threading.Thread | None = None
_parar = threading.Event()


def iniciar_muestreo(intervalo_seg: int, build: str = "") -> None:
    """Arranca (una sola vez) el hilo que cierra y guarda una ventana cada
    `intervalo_seg`."""
    global _hilo
    if _hilo and _hilo.is_alive():
        return
    _parar.clear()

    def _bucle() -> None:
        ciclos = 0
        while not _parar.wait(intervalo_seg):
            try:
                guardar_ventana(recolector.cerrar_ventana(), build)
                ciclos += 1
                if ciclos % 60 == 0:
                    _purgar_antiguas()
            except Exception:
                logger.exception("Falló el muestreo del sistema")

    _hilo = threading.Thread(target=_bucle, name="muestreo-sistema", daemon=True)
    _hilo.start()


def detener_muestreo() -> None:
    _parar.set()
