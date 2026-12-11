"""Campos y flujos igualados a Volki: cliente, producto, servicio, venta y turno.

Todo lo creado se borra al final, también si una prueba falla.
"""
import uuid

import pytest

from database import SessionLocal
from models import (
    CierreCaja, Cita, Cliente, MovimientoInventario, Paciente, Producto, Servicio, Venta, VentaBorrador,
)


@pytest.fixture
def limpieza():
    """Cada prueba anota (modelo, id) de lo que crea."""
    creados = []
    yield creados
    db = SessionLocal()
    try:
        for modelo, id_ in reversed(creados):
            fila = db.get(modelo, id_)
            if not fila:
                continue
            if modelo is Producto:
                db.query(MovimientoInventario).filter(MovimientoInventario.producto_id == id_).delete()
            db.delete(fila)
            db.commit()
    finally:
        db.close()


def _cliente(client, admin, limpieza, **extra):
    r = client.post("/api/clientes/", json={"nombre": "QA Rosa", "apellido": "Volki", **extra}, headers=admin)
    assert r.status_code == 201, r.text
    limpieza.append((Cliente, r.json()["id"]))
    return r.json()


def _producto(client, admin, limpieza, **extra):
    r = client.post("/api/productos/", json={
        "nombre": f"QA Volki {uuid.uuid4().hex[:6]}", "categoria": "medicamento", "precio": 50, "stock": 10, **extra,
    }, headers=admin)
    assert r.status_code == 201, r.text
    limpieza.append((Producto, r.json()["id"]))
    return r.json()


def test_cliente_sin_documento_y_con_campos_de_volki(client, admin, limpieza):
    datos = {"ciudad": "Trujillo", "whatsapp": "999888777", "email": "qa@example.com", "observaciones": "Paga los viernes"}
    a = _cliente(client, admin, limpieza, **datos)
    b = _cliente(client, admin, limpieza, dni="")       # dos sin documento no chocan
    assert a["nombre"] == "QA Rosa Volki" and a["apellido"] == "Volki"
    assert a["dni"] is None and b["dni"] is None
    assert {k: a[k] for k in datos} == datos
    # Guardar de nuevo no repite el apellido
    r = client.put(f"/api/clientes/{a['id']}", json={"nombre": a["nombre"], "apellido": "Volki"}, headers=admin)
    assert r.json()["nombre"] == "QA Rosa Volki"


def test_producto_y_servicio_con_campos_de_volki(client, admin, limpieza):
    codigo = f"QA-{uuid.uuid4().hex[:8]}"
    p = _producto(client, admin, limpieza, codigo=codigo, codigo_barras="775000", costo=20, iva_pct=18,
                  etiquetas=["QA"], instrucciones="Cada 8 horas")
    assert (p["codigo"], p["iva_pct"], p["etiquetas"]) == (codigo, 18, ["QA"])
    repetido = client.post("/api/productos/", json={"nombre": "QA otro", "precio": 1, "codigo": codigo}, headers=admin)
    assert repetido.status_code == 409

    r = client.post("/api/servicios/", json={
        "nombre": "QA Hemograma", "precio": 40, "tipo": "complementario", "tipo_complementario": "Hemograma",
        "laboratorio": "QA Lab", "tipo_muestra": "Sangre",
    }, headers=admin)
    assert r.status_code == 201, r.text
    limpieza.append((Servicio, r.json()["id"]))
    assert r.json()["laboratorio"] == "QA Lab"


def test_venta_anonima_con_descuento_por_linea(client, admin, limpieza):
    p = _producto(client, admin, limpieza, iva_pct=18)
    cuerpo = {"items": [{"producto_id": p["id"], "cantidad": 2, "descuento_pct": 10}]}
    debiendo = client.post("/api/ventas/", json={**cuerpo, "monto_pagado": 0}, headers=admin)
    assert debiendo.status_code == 422      # sin cliente no hay a quién cobrarle después

    r = client.post("/api/ventas/", json=cuerpo, headers=admin)
    assert r.status_code == 201, r.text
    v = r.json()
    limpieza.append((Venta, v["id"]))
    assert v["cliente_id"] is None and v["total"] == 90.0 and v["monto_adeudado"] == 0
    assert v["items"][0]["iva_pct"] == 18 and v["items"][0]["subtotal"] == 90.0


def test_venta_con_deuda_abono_y_caja(client, admin, limpieza):
    db = SessionLocal()
    try:
        from core.tiempo import hoy_peru
        if db.query(CierreCaja).filter(CierreCaja.fecha == hoy_peru()).first():
            pytest.skip("La caja de hoy ya está cerrada en la base de prueba")
    finally:
        db.close()
    cli = _cliente(client, admin, limpieza)
    p = _producto(client, admin, limpieza)
    antes = client.get("/api/dashboard/cierre-caja", headers=admin).json()["efectivo_esperado"]

    r = client.post("/api/ventas/", json={
        "cliente_id": cli["id"], "monto_pagado": 30, "items": [{"producto_id": p["id"], "cantidad": 2}],
    }, headers=admin)
    assert r.status_code == 201, r.text
    v = r.json()
    limpieza.append((Venta, v["id"]))
    assert v["total"] == 100.0 and v["monto_adeudado"] == 70.0

    de_mas = client.post(f"/api/ventas/{v['id']}/pagos", json={"monto": 80}, headers=admin)
    assert de_mas.status_code == 422
    abono = client.post(f"/api/ventas/{v['id']}/pagos", json={"monto": 50}, headers=admin)
    assert abono.status_code == 201, abono.text
    assert abono.json()["monto_adeudado"] == 20.0

    # La caja cuenta lo cobrado (30 + 50), no el total vendido
    despues = client.get("/api/dashboard/cierre-caja", headers=admin).json()["efectivo_esperado"]
    assert round(despues - antes, 2) == 80.0


def test_borrador_no_toca_el_stock(client, admin, limpieza):
    p = _producto(client, admin, limpieza)
    r = client.post("/api/ventas/borradores", json={"total": 100, "datos": {"lineas": [{"id": p["id"]}]}}, headers=admin)
    assert r.status_code == 201, r.text
    b = r.json()
    limpieza.append((VentaBorrador, b["id"]))
    assert any(x["id"] == b["id"] for x in client.get("/api/ventas/borradores", headers=admin).json())
    assert client.get(f"/api/productos/{p['id']}", headers=admin).json()["stock"] == 10
    assert client.delete(f"/api/ventas/borradores/{b['id']}", headers=admin).status_code == 204


def test_turno_con_color_y_hora_de_fin(client, admin, limpieza):
    cli = _cliente(client, admin, limpieza, telefono="944111222", whatsapp="955222333")
    r = client.post(f"/api/clientes/{cli['id']}/pacientes/", json={"nombre": "QA Michi", "especie": "Felino"}, headers=admin)
    assert r.status_code == 201, r.text
    limpieza.append((Paciente, r.json()["id"]))
    t = client.post("/api/citas/", json={
        "paciente_id": r.json()["id"], "fecha_hora": "2031-03-04T10:00:00-05:00",
        "fecha_fin": "2031-03-04T10:45:00-05:00", "color": "verde", "motivo": "Control",
    }, headers=admin)
    assert t.status_code == 201, t.text
    limpieza.append((Cita, t.json()["id"]))
    assert t.json()["color"] == "verde" and t.json()["fecha_fin"]
    assert t.json()["telefono"] == "955222333"      # los avisos van al WhatsApp
