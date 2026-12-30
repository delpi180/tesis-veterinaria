"""Lo que un comprador intentaría romper: expediente, permisos, claves y datos imposibles."""
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text

from core import ratelimit
from core.tiempo import hoy_peru
from database import SessionLocal

CLAVE = "clave-larga-1"


@pytest.fixture
def pac(client, admin):
    marca = uuid.uuid4().hex[:6]
    cli = client.post("/api/clientes/", json={"nombre": f"QA Rev {marca}"}, headers=admin).json()
    p = client.post(f"/api/clientes/{cli['id']}/pacientes/", json={"nombre": f"QA{marca}", "especie": "Canino"}, headers=admin).json()
    yield {**p, "cliente_id": cli["id"]}
    with SessionLocal() as db:
        for t in ("recetas", "tratamientos", "citas", "historias_clinicas"):
            db.execute(text(f"DELETE FROM {t} WHERE paciente_id=:p"), {"p": p["id"]})
        db.execute(text("DELETE FROM pacientes WHERE id=:p"), {"p": p["id"]})
        db.execute(text("DELETE FROM clientes WHERE id=:c"), {"c": cli["id"]})
        db.commit()


@pytest.fixture
def cuenta(client, admin):
    nombre = f"qa_{uuid.uuid4().hex[:8]}"
    r = client.post("/api/usuarios/", json={"usuario": nombre, "nombre": "QA Rev", "password": CLAVE, "rol": "veterinario"}, headers=admin)
    assert r.status_code == 201, r.text
    yield {"id": r.json()["id"], "usuario": nombre}
    client.delete(f"/api/usuarios/{r.json()['id']}", headers=admin)
    ratelimit.limpiar(f"cuenta:{nombre}")


def _historia(client, h, p, **extra):
    return client.post(f"/api/pacientes/{p['id']}/historias/", json={"motivo_consulta": "Control QA", **extra}, headers=h)


def test_anular_exige_veterinario_y_motivo_y_no_borra(client, admin, doctor, pac):
    h = _historia(client, doctor, pac).json()
    url = f"/api/pacientes/{pac['id']}/historias/{h['id']}"
    assert client.post(f"{url}/anular", json={"motivo": "me equivoqué"}, headers=admin).status_code == 403
    assert client.post(f"{url}/anular", json={"motivo": "  "}, headers=doctor).status_code == 422
    assert client.delete(url, headers=doctor).status_code == 405                # ya no existe el borrado
    assert client.post(f"{url}/anular", json={"motivo": "Era otro paciente"}, headers=doctor).status_code == 204

    # Desaparece de todas las lecturas, también al pedirla por su número o querer editarla
    assert client.get(url, headers=doctor).status_code == 404
    assert client.put(url, json={"motivo_consulta": "x"}, headers=doctor).status_code == 404
    assert client.get(f"/api/pacientes/{pac['id']}/historias/", headers=doctor).json() == []
    assert client.get(f"/api/pacientes/{pac['id']}/resumen-previo", headers=doctor).json()["total_consultas"] == 0
    # …pero se puede revisar completa, con su motivo
    a, = client.get(f"/api/pacientes/{pac['id']}/historias-anuladas", headers=admin).json()
    assert (a["motivo_consulta"], a["anulada_motivo"], a["anulada_por"]) == ("Control QA", "Era otro paciente", "QA Doctor")


def test_una_mascota_con_expediente_no_se_borra_aunque_este_anulado(client, admin, doctor, pac):
    h = _historia(client, doctor, pac).json()
    assert client.delete(f"/api/pacientes/{pac['id']}", headers=doctor).status_code == 409
    client.post(f"/api/pacientes/{pac['id']}/historias/{h['id']}/anular", json={"motivo": "prueba QA"}, headers=doctor)
    r = client.delete(f"/api/pacientes/{pac['id']}", headers=admin)
    assert r.status_code == 409 and "consultas" in r.json()["detail"]
    assert client.delete(f"/api/clientes/{pac['cliente_id']}", headers=admin).status_code == 409


def test_una_mascota_registrada_por_error_si_se_borra(client, admin, pac):
    assert client.delete(f"/api/pacientes/{pac['id']}", headers=admin).status_code == 204


@pytest.mark.parametrize("dato,ok", [
    ({"peso_kg": -5}, False), ({"peso_kg": 0}, False), ({"peso_kg": 0.03}, True), ({"peso_kg": 650}, True),
    ({"temperatura_c": 90}, False), ({"temperatura_c": 3.85}, False), ({"temperatura_c": 41.5}, True),
    ({"frecuencia_cardiaca": 0}, False), ({"frecuencia_respiratoria": 30}, True),
])
def test_signos_vitales_posibles(client, doctor, pac, dato, ok):
    r = _historia(client, doctor, pac, **dato)
    assert r.status_code == (201 if ok else 422), r.text
    if not ok:
        assert "no es posible" in r.text


def test_turnos_imposibles(client, admin, pac):
    manana, ayer = hoy_peru() + timedelta(days=400), hoy_peru() - timedelta(days=1)

    def crear(ini, fin=None):
        return client.post("/api/citas/", json={"paciente_id": pac["id"], "fecha_hora": ini, "fecha_fin": fin}, headers=admin)
    assert crear(f"{manana}T10:00:00-05:00", f"{manana}T09:00:00-05:00").status_code == 422
    assert crear(f"{ayer}T10:00:00-05:00").status_code == 422
    assert crear(f"{hoy_peru()}T00:05:00-05:00").status_code == 201             # llegó hoy sin cita
    c = crear(f"{manana}T03:00:00-05:00", f"{manana}T03:30:00-05:00")           # urgencia de madrugada
    assert c.status_code == 201
    url = f"/api/citas/{c.json()['id']}"
    assert client.put(url, json={"fecha_fin": f"{manana}T02:00:00-05:00"}, headers=admin).status_code == 422
    assert client.put(url, json={"fecha_hora": f"{ayer}T03:00:00-05:00"}, headers=admin).status_code == 422
    assert client.put(url, json={"notas": "ok"}, headers=admin).status_code == 200


def test_un_turno_de_ayer_aun_se_puede_marcar_atendido(client, admin, pac):
    c = client.post("/api/citas/", json={"paciente_id": pac["id"], "fecha_hora": f"{hoy_peru()}T09:00:00-05:00"}, headers=admin).json()
    with SessionLocal() as db:
        db.execute(text("UPDATE citas SET fecha_hora = fecha_hora - interval '1 day' WHERE id=:i"), {"i": c["id"]}); db.commit()
    assert client.put(f"/api/citas/{c['id']}", json={"estado": "atendida"}, headers=admin).status_code == 200


def test_el_veterinario_no_toca_dinero_ni_catalogo(client, admin, doctor):
    p = client.get("/api/productos/", headers=doctor)
    assert p.status_code == 200 and client.get("/api/servicios/", headers=doctor).status_code == 200   # los usa al recetar
    pid = p.json()[0]["id"]
    for metodo, url in [("get", "/api/ventas/"), ("post", "/api/ventas/"), ("get", "/api/ventas/borradores"),
                        ("put", f"/api/productos/{pid}"), ("post", f"/api/productos/{pid}/ajuste-stock"),
                        ("post", "/api/productos/"), ("delete", f"/api/productos/{pid}"), ("post", "/api/servicios/"),
                        ("post", "/api/inventario/aplicar"), ("get", "/api/dashboard/reportes"),
                        ("get", "/api/dashboard/cierre-caja"), ("get", "/api/dashboard/resumen")]:
        extra = {} if metodo in ("get", "delete") else {"json": {}}
        assert getattr(client, metodo)(url, headers=doctor, **extra).status_code == 403, url
    assert client.get("/api/ventas/", headers=admin).status_code == 200


def _entrar(client, usuario, clave, ip):
    return client.post("/api/auth/login", json={"usuario": usuario, "password": clave}, headers={"x-forwarded-for": ip})


def test_cambiar_la_contrasena_cierra_las_sesiones(client, admin, cuenta):
    viejo = {"Authorization": f"Bearer {_entrar(client, cuenta['usuario'], CLAVE, '10.1.1.1').json()['token']}"}
    assert client.get("/api/clientes/?limit=1", headers=viejo).status_code == 200
    r = client.put(f"/api/usuarios/{cuenta['id']}", json={"password": "otra-clave-2"}, headers=admin)
    assert r.status_code == 200
    assert client.get("/api/clientes/?limit=1", headers=viejo).status_code == 401
    nuevo = {"Authorization": f"Bearer {_entrar(client, cuenta['usuario'], 'otra-clave-2', '10.1.1.1').json()['token']}"}
    assert client.get("/api/clientes/?limit=1", headers=nuevo).status_code == 200


def test_cambiar_de_ip_no_salta_el_limite_de_intentos(client, cuenta):
    codigos = [_entrar(client, cuenta["usuario"].upper() if i % 2 else cuenta["usuario"], "mala", f"10.9.{i}.1").status_code for i in range(20)]
    for i in range(20):
        ratelimit.limpiar(f"10.9.{i}.1")
    assert codigos[0] == 401 and codigos[-1] == 429


def test_claves_cortas_no(client, admin, cuenta):
    r = client.put(f"/api/usuarios/{cuenta['id']}", json={"password": "abcd"}, headers=admin)
    assert r.status_code == 422 and "8 caracteres" in r.text
