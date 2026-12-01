"""Señales de infraestructura ("golden signals") del backend, para la tesis.

Solo se monta con MODULOS_TESIS (ver main.py). La latencia por etapa de la voz
(Deepgram, OpenAI, revisión) ya la guarda cada historia; esto es lo que vive el
SERVIDOR: latencia de las peticiones, tráfico, errores y saturación, por
ventanas de tiempo (ver core/metricas_sistema).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from core import metricas_sistema
from core.config import settings
from database import get_db
from models import MedicionSistema

router = APIRouter(prefix="/api/mediciones", tags=["Mediciones"])


# ── Infraestructura ──────────────────────────────────────────────────────────

@router.get("/sistema/actual")
def sistema_actual():
    """Ventana en curso (aún sin guardar) + estado actual del proceso."""
    return metricas_sistema.recolector.instantanea()


@router.post("/sistema/muestra", status_code=201)
def sistema_guardar_ahora(db: Session = Depends(get_db)):
    """Cierra la ventana y la guarda ya, sin esperar al intervalo.

    Sirve para marcar el final de un escenario de prueba: así las cifras de
    infraestructura quedan cortadas justo donde termina la sesión.
    """
    resumen = metricas_sistema.recolector.cerrar_ventana()
    guardada = metricas_sistema.guardar_ventana(resumen, build="manual")
    return {"guardada": guardada, "resumen": resumen}


def _fila_sistema(m: MedicionSistema) -> dict:
    return {
        "id": m.id,
        "fecha": m.creado_en.isoformat() if m.creado_en else None,
        "ventana_seg": m.ventana_seg,
        "peticiones": m.peticiones,
        "rps": m.rps,
        "errores_5xx": m.errores_5xx,
        "errores_4xx": m.errores_4xx,
        "tasa_error": m.tasa_error,
        "lat_p50_ms": m.lat_p50_ms,
        "lat_p95_ms": m.lat_p95_ms,
        "lat_p99_ms": m.lat_p99_ms,
        "lat_max_ms": m.lat_max_ms,
        "cpu_pct": m.cpu_pct,
        "mem_mb": m.mem_mb,
        "mem_pct": m.mem_pct,
        "hilos": m.hilos,
        "pool_en_uso": m.pool_en_uso,
        "pool_total": m.pool_total,
        "en_vuelo_max": m.en_vuelo_max,
        "rutas": m.rutas or [],
        "build": m.build,
    }


@router.get("/sistema")
def historial_sistema(
    horas: int = Query(24, ge=1, le=24 * 60),
    limite: int = Query(5000, ge=1, le=20000),
    db: Session = Depends(get_db),
):
    desde = datetime.now(timezone.utc) - timedelta(hours=horas)
    filas = (
        db.query(MedicionSistema)
        .filter(MedicionSistema.creado_en >= desde)
        .order_by(MedicionSistema.creado_en.desc())
        .limit(limite)
        .all()
    )
    return {
        "intervalo_seg": settings.medir_sistema_intervalo_seg,
        "muestras": [_fila_sistema(m) for m in filas],
    }
