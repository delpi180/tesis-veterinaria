"""Mediciones de tiempo con código de caso (voz con IA y manual)."""
from types import SimpleNamespace

import pytest

from core.config import settings
from routers import mediciones_tiempos as M

requiere_tesis = pytest.mark.skipif(not settings.modulos_tesis, reason="Módulos de tesis desactivados")


def _h(**kw):
    base = dict(id=1, caso_codigo="V01", creado_en=None, paciente=None, paciente_id=7,
                veterinario_nombre="Dra. Pérez", metodo_registro="ia", segundos_registro=95,
                etapas_registro={"grabacion_s": 40.2, "transcripcion_s": 3.1, "extraccion_s": 2.4,
                                 "revision_s": 30.0, "guardado_s": 0.4})
    base.update(kw)
    return SimpleNamespace(**base)


def test_fila_con_ia_calcula_la_latencia_del_sistema():
    f = M._fila(_h())
    assert f["caso"] == "V01" and f["total_s"] == 95
    assert f["grabacion_s"] == 40.2 and f["revision_s"] == 30.0 and f["guardado_s"] == 0.4
    assert f["latencia_ia_s"] == pytest.approx(5.5)       # voz a texto + texto a historia
    assert f["paciente"] == "#7"                           # sin paciente cargado, no revienta


def test_fila_manual_no_inventa_etapas():
    f = M._fila(_h(metodo_registro="manual", etapas_registro=None))
    assert f["grabacion_s"] is None and f["latencia_ia_s"] is None and f["total_s"] == 95


def test_latencia_solo_si_estan_las_dos_etapas():
    f = M._fila(_h(etapas_registro={"transcripcion_s": 3.0}))
    assert f["latencia_ia_s"] is None


def test_resumen_con_valores_y_vacio():
    r = M._resumen([10, 20, 30])
    assert r["n"] == 3 and r["media"] == 20 and r["mediana"] == 20
    assert M._resumen([])["n"] == 0 and M._resumen([])["p95"] is None


@requiere_tesis
def test_flujo_completo_con_caso(client, admin, doctor):
    cli = client.get("/api/clientes/", headers=admin).json()
    if not cli or not cli[0]["pacientes"]:
        pytest.skip("Sin pacientes para probar")
    pid = cli[0]["pacientes"][0]["id"]
    hid = None
    try:
        h = client.post(f"/api/pacientes/{pid}/historias/", headers=doctor, json={
            "motivo_consulta": "QA caso", "segundos_registro": 90, "metodo_registro": "ia",
            "caso_codigo": "QA01",
            "etapas_registro": {"grabacion_s": 30, "transcripcion_s": 3, "extraccion_s": 2, "revision_s": 20},
        }).json()
        hid = h["id"]
        assert h["caso_codigo"] == "QA01"

        r = client.post(f"/api/mediciones/historias/{hid}/guardado", headers=doctor, json={"guardado_s": 0.6})
        assert r.status_code == 204

        d = client.get("/api/mediciones/tiempos?metodo=ia", headers=admin).json()
        fila = next(f for f in d["filas"] if f["id"] == hid)
        assert fila["caso"] == "QA01" and fila["guardado_s"] == 0.6 and fila["latencia_ia_s"] == 5
        assert "QA01" in d["casos"]

        # Sin código no aparece salvo que se pida
        assert client.put(f"/api/mediciones/historias/{hid}/caso", headers=admin, json={"caso_codigo": None}).status_code == 204
        d = client.get("/api/mediciones/tiempos?metodo=ia", headers=admin).json()
        assert all(f["id"] != hid for f in d["filas"])
        d = client.get("/api/mediciones/tiempos?metodo=ia&solo_con_caso=false", headers=admin).json()
        assert any(f["id"] == hid for f in d["filas"])
        # Corregir el código lo normaliza
        client.put(f"/api/mediciones/historias/{hid}/caso", headers=admin, json={"caso_codigo": " g03 "})
        d = client.get("/api/mediciones/tiempos?metodo=ia", headers=admin).json()
        assert next(f for f in d["filas"] if f["id"] == hid)["caso"] == "G03"
    finally:
        if hid:
            from sqlalchemy import text
            from database import SessionLocal
            db = SessionLocal()
            db.execute(text("DELETE FROM historias_clinicas WHERE id=:h"), {"h": hid})
            db.commit(); db.close()


@requiere_tesis
def test_mover_consulta_a_otra_mascota_conserva_la_medicion(client, admin, doctor):
    cli = client.get("/api/clientes/", headers=admin).json()
    ids = [p["id"] for c in cli for p in c["pacientes"]]
    if len(ids) < 2:
        pytest.skip("Hacen falta dos pacientes")
    origen, destino = ids[:2]
    hid = None
    try:
        h = client.post(f"/api/pacientes/{origen}/historias/", headers=doctor, json={
            "motivo_consulta": "QA mover", "segundos_registro": 77, "metodo_registro": "manual",
            "caso_codigo": "QA02", "proxima_cita": "2031-03-04T10:00:00",
        }).json()
        hid = h["id"]

        r = client.put(f"/api/mediciones/historias/{hid}/paciente", headers=doctor, json={"paciente_id": destino})
        assert r.status_code == 204

        assert client.get(f"/api/pacientes/{destino}/historias/{hid}", headers=doctor).status_code == 200
        assert client.get(f"/api/pacientes/{origen}/historias/{hid}", headers=doctor).status_code == 404
        d = client.get("/api/mediciones/tiempos?metodo=manual", headers=admin).json()
        fila = next(f for f in d["filas"] if f["id"] == hid)
        assert fila["paciente_id"] == destino and fila["total_s"] == 77 and fila["caso"] == "QA02"

        from database import SessionLocal
        from models import Cita
        db = SessionLocal()
        try:
            citas = db.query(Cita).filter(Cita.notas.like(f"%historia clínica #{hid}%")).all()
            assert citas and all(c.paciente_id == destino for c in citas)
        finally:
            db.close()

        r = client.put(f"/api/mediciones/historias/{hid}/paciente", headers=doctor, json={"paciente_id": 99999999})
        assert r.status_code == 404
    finally:
        if hid:
            from sqlalchemy import text
            from database import SessionLocal
            db = SessionLocal()
            db.execute(text("DELETE FROM citas WHERE notas LIKE :n"), {"n": f"%historia clínica #{hid}%"})
            db.execute(text("DELETE FROM historias_clinicas WHERE id=:h"), {"h": hid})
            db.commit(); db.close()
