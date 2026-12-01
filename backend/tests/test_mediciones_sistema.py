"""Mediciones de tesis: recolector de señales de infraestructura.

La primera parte es lógica pura (no toca la BD). La segunda usa los endpoints y
solo corre con MODULOS_TESIS=true, igual que el resto de módulos de tesis.
"""
import pytest

from core import metricas_sistema as ms
from core.config import settings

requiere_tesis = pytest.mark.skipif(
    not settings.modulos_tesis,
    reason="Módulos de tesis desactivados",
)


# ── Lógica pura ──────────────────────────────────────────────────────────────

def test_percentil_interpola_como_numpy():
    xs = [10, 20, 30, 40, 50]
    assert ms.percentil(xs, 50) == 30
    assert ms.percentil(xs, 0) == 10
    assert ms.percentil(xs, 100) == 50
    assert ms.percentil(xs, 95) == pytest.approx(48.0)
    assert ms.percentil([7], 99) == 7
    assert ms.percentil([], 50) is None


def test_normalizar_ruta_agrupa_ids():
    assert ms.normalizar_ruta("/api/pacientes/12/historias/") == "/api/pacientes/{id}/historias"
    assert ms.normalizar_ruta("/api/pacientes/12/historias/345") == "/api/pacientes/{id}/historias/{id}"
    assert ms.normalizar_ruta("/api/health") == "/api/health"


def test_recolector_ventana():
    r = ms.Recolector()
    for estado, lat in [(200, 10), (200, 20), (200, 30), (404, 5), (500, 400)]:
        r.entrar()
        r.salir("GET", "/api/pacientes/3", lat, estado)
    s = r.cerrar_ventana()
    assert s["peticiones"] == 5
    assert s["errores_5xx"] == 1 and s["errores_4xx"] == 1
    assert s["tasa_error"] == pytest.approx(0.2)
    assert s["lat_max_ms"] == 400
    assert s["lat_p50_ms"] == 20
    assert s["rutas"][0]["ruta"] == "GET /api/pacientes/{id}"
    assert s["rutas"][0]["n"] == 5


def test_recolector_en_vuelo_maximo():
    r = ms.Recolector()
    for _ in range(4):
        r.entrar()
    for _ in range(4):
        r.salir("GET", "/api/x", 1, 200)
    assert r.cerrar_ventana()["en_vuelo_max"] == 4
    # La ventana siguiente arranca sin nada en vuelo.
    assert r.cerrar_ventana()["en_vuelo_max"] == 0


def test_recolector_ignora_lo_que_no_es_api():
    r = ms.Recolector()
    r.entrar()
    r.salir("GET", "/assets/app.js", 3, 200)
    s = r.cerrar_ventana()
    assert s["peticiones"] == 0
    assert s["lat_p95_ms"] is None


def test_recolector_ventana_vacia_no_se_guarda():
    assert ms.guardar_ventana({"peticiones": 0}) is False


def test_recolector_limita_rutas_distintas():
    r = ms.Recolector()
    for i in range(ms.MAX_RUTAS + 30):
        r.entrar()
        r.salir("GET", f"/api/ruta{i}/x", 1, 200)
    assert len(r._rutas) == ms.MAX_RUTAS


# ── Endpoints ────────────────────────────────────────────────────────────────

@requiere_tesis
def test_sistema_actual_y_muestra(client, admin):
    client.get("/api/clientes/", headers=admin)    # genera tráfico medible
    act = client.get("/api/mediciones/sistema/actual", headers=admin)
    assert act.status_code == 200
    assert "lat_p95_ms" in act.json() and "pool_total" in act.json()

    r = client.post("/api/mediciones/sistema/muestra", headers=admin)
    assert r.status_code == 201
    hist = client.get("/api/mediciones/sistema?horas=1", headers=admin).json()
    assert hist["intervalo_seg"] == settings.medir_sistema_intervalo_seg
    assert isinstance(hist["muestras"], list)
