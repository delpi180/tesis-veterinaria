"""Al guardar la consulta, la receta y la cuenta salen solas."""
import uuid

import pytest
from sqlalchemy import text

from database import SessionLocal

RP = [{"medicamento": "Meloxicam", "dosis": "1 ml", "via": "Oral", "frecuencia": "cada 24 horas",
       "duracion_dias": 5, "duracion_valor": 5, "duracion_unidad": "días"}]


@pytest.fixture
def pac(client, admin):
    marca = uuid.uuid4().hex[:6]
    cli = client.post("/api/clientes/", json={"nombre": f"QA Rp {marca}"}, headers=admin).json()
    p = client.post(f"/api/clientes/{cli['id']}/pacientes/", json={"nombre": f"QA{marca}", "especie": "Canino"}, headers=admin).json()
    yield p
    db = SessionLocal()
    for q in ("DELETE FROM recetas WHERE paciente_id=:p", "DELETE FROM tratamientos WHERE paciente_id=:p",
              "DELETE FROM citas WHERE paciente_id=:p", "DELETE FROM historias_clinicas WHERE paciente_id=:p",
              "DELETE FROM pacientes WHERE id=:p"):
        db.execute(text(q), {"p": p["id"]})
    db.execute(text("DELETE FROM clientes WHERE id=:c"), {"c": cli["id"]})
    db.commit(); db.close()


def _recetas(client, h, p):
    return client.get(f"/api/pacientes/{p['id']}/recetas/", headers=h).json()


def _guardar(client, h, p, **extra):
    cuerpo = {"motivo_consulta": "Cojera", "diagnostico_presuntivo": "Esguince", "indicaciones": "Reposo",
              "tratamiento_items": RP, **extra}
    r = client.post(f"/api/pacientes/{p['id']}/historias/", json=cuerpo, headers=h)
    assert r.status_code == 201, r.text
    return r.json(), cuerpo


def test_la_via_dictada_va_en_su_columna():
    from services.recetas import items_de
    i = items_de([{"medicamento": "Metronidazol", "dosis": "media tableta, vía Oral"}])[0]
    assert (i["dosis"], i["via"]) == ("media tableta", "Oral")


def test_la_consulta_deja_la_receta_hecha(client, doctor, pac):
    h, _ = _guardar(client, doctor, pac)
    [r] = _recetas(client, doctor, pac)
    assert r["historia_id"] == h["id"] and r["diagnostico"] == "Esguince" and r["indicaciones"] == "Reposo"
    assert r["items"] == [{"medicamento": "Meloxicam", "dosis": "1 ml", "via": "Oral",
                           "frecuencia": "cada 24 horas", "duracion": "5 días"}]
    assert r["veterinario_nombre"]


def test_sin_medicamentos_no_hay_receta(client, doctor, pac):
    _guardar(client, doctor, pac, tratamiento_items=[])
    assert _recetas(client, doctor, pac) == []


def test_corregir_la_consulta_corrige_la_receta_sin_duplicarla(client, doctor, pac):
    h, cuerpo = _guardar(client, doctor, pac)
    url = f"/api/pacientes/{pac['id']}/historias/{h['id']}"
    cuerpo["tratamiento_items"] = [{**RP[0], "dosis": "2 ml"}]
    assert client.put(url, json=cuerpo, headers=doctor).status_code == 200
    [r] = _recetas(client, doctor, pac)
    assert r["items"][0]["dosis"] == "2 ml"
    cuerpo["tratamiento_items"] = []
    client.put(url, json=cuerpo, headers=doctor)
    assert _recetas(client, doctor, pac) == []


def test_lo_editado_a_mano_en_recetas_no_se_pisa(client, doctor, pac):
    h, cuerpo = _guardar(client, doctor, pac)
    [r] = _recetas(client, doctor, pac)
    client.put(f"/api/pacientes/{pac['id']}/recetas/{r['id']}", json={"indicaciones": "Hielo"}, headers=doctor)
    cuerpo["tratamiento_items"] = [{**RP[0], "dosis": "9 ml"}]
    client.put(f"/api/pacientes/{pac['id']}/historias/{h['id']}", json=cuerpo, headers=doctor)
    [r] = _recetas(client, doctor, pac)
    assert r["indicaciones"] == "Hielo" and r["items"][0]["dosis"] == "1 ml"


def test_recepcion_llena_la_consulta_pero_no_emite_receta(client, admin, pac):
    vet = client.get("/api/usuarios/doctores", headers=admin).json()[0]["id"]
    _guardar(client, admin, pac, veterinario_id=vet)
    assert _recetas(client, admin, pac) == []


def test_anular_la_consulta_conserva_la_receta(client, doctor, pac):
    h, _ = _guardar(client, doctor, pac)
    assert client.post(f"/api/pacientes/{pac['id']}/historias/{h['id']}/anular", json={"motivo": "paciente equivocado"}, headers=doctor).status_code == 204
    assert _recetas(client, doctor, pac)[0]["historia_id"] == h["id"]


def test_cuenta_desde_la_consulta(client, admin, doctor, pac):
    prod = next(p for p in client.get("/api/productos/", headers=admin).json() if p["stock"] > 3)
    h, _ = _guardar(client, doctor, pac, tratamiento_items=[{**RP[0], "producto_id": prod["id"]}])
    c = client.get(f"/api/ventas/desde-consulta/{h['id']}", headers=admin).json()
    assert c["paciente_id"] == pac["id"]
    assert ("producto", prod["id"], 1) in [(x["tipo"], x["id"], x["cantidad"]) for x in c["lineas"]]
    assert any(x["tipo"] == "servicio" for x in c["lineas"])


def test_dictar_la_cuenta(client, admin, pac):
    r = client.post("/api/ventas/interpretar", headers=admin, json={"texto": f"cuenta de {pac['nombre']}, consulta general, paga con plin"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["metodo_pago"] == "plin" and j["lineas"][0]["nombre"] == "Consulta general"


def test_receta_dictada_sin_ia(client, doctor):
    r = client.post("/api/procesar-receta", headers=doctor,
                    json={"texto": "Metronidazol media tableta vía oral cada doce horas por cinco días. Indicaciones dieta blanda."})
    assert r.status_code == 200, r.text
    i = r.json()["items"][0]
    assert i["medicamento"] == "Metronidazol" and i["frecuencia"] == "cada 12 horas" and i["duracion"] == "5 dias"
