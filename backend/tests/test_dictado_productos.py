"""Inventario y cuenta por voz, sin IA (lógica pura)."""
from types import SimpleNamespace as NS

import pytest

from services.dictado_productos import buscar, interpretar_entrada, interpretar_venta


def P(i, n): return NS(id=i, nombre=n)


PRODUCTOS = [P(1, "Amoxicilina 500 mg x 20 TAB"), P(2, "Metronidazol 250 mg x 30 TAB"), P(3, "Bravecto 10-20 kg"),
             P(4, "Bravecto 20-40 kg"), P(5, "Alimento Premium Adulto 3 kg"), P(6, "Alimento Gatitos 1.5 kg"),
             P(7, "Collar antipulgas mediano"), P(8, "Correa retráctil 5 m"), P(9, "Shampoo medicado 250 ml")]
SERVICIOS = [P(1, "Consulta general"), P(2, "Consulta de urgencia"), P(3, "Vacunación"), P(4, "Baño y corte"),
             P(5, "Cirugía"), P(6, "Radiografía")]
GENTE = [{"palabras": {"lucia", "ramirez"}, "cliente_id": 10}, {"palabras": {"rocco"}, "cliente_id": 10, "paciente_id": 1},
         {"palabras": {"lucia", "torres"}, "cliente_id": 11}]


def venta(texto):
    r = interpretar_venta(texto, PRODUCTOS, SERVICIOS, GENTE)
    return r, [(x["nombre"], x["cantidad"]) for x in r["lineas"]]


@pytest.mark.parametrize("dicho,esperado", [
    ("amoxicilina", [1]), ("brabecto 15 kilos", [3]), ("bravecto para perro de 30 kilos", [4]),
    ("bravecto", [3, 4]), ("correa", [8]), ("champú", []), ("shampoo", [9]), ("tornillos", []),
    ("alimento para gatitos", [6]), ("vacuna antirrábica", []),
])
def test_buscar_en_catalogo(dicho, esperado):
    assert [p.id for p in buscar(dicho, PRODUCTOS)] == esperado


def test_entrada_de_mercaderia_del_ejemplo_de_la_pantalla():
    r = interpretar_entrada(
        "Llegaron veinte cajas de amoxicilina a tres soles cada una, diez pipetas de Bravecto a ochenta soles, y agrega "
        "un producto nuevo: alimento Royal Canin de tres kilos, comida, a sesenta y cinco soles, cinco bolsas.")
    assert [(i["nombre"], i["cantidad"], i["precio"], i["unidad"], i["categoria"]) for i in r] == [
        ("Amoxicilina", 20, 3.0, "caja", "medicamento"),
        ("Bravecto", 10, 80.0, "pipeta", "medicamento"),
        ("Alimento Royal Canin de 3 kilos", 5, 65.0, "bolsa", "comida"),
    ]


def test_entrada_en_serie_y_precio_con_centimos():
    r = interpretar_entrada("Primer producto pipeta Frontline, medicamento, precio 80, stock 10; "
                            "siguiente producto correa azul a doce soles con cincuenta, tres unidades")
    assert [(i["nombre"], i["cantidad"], i["precio"]) for i in r] == [("Pipeta Frontline", 10, 80.0), ("Correa azul", 3, 12.5)]


def test_sin_productos_no_inventa():
    assert interpretar_entrada("buenos dias") == [] or interpretar_entrada("hoy") == []


def test_cuenta_completa_por_voz():
    r, lineas = venta("Cobra a la cuenta de Rocco una consulta general, dos amoxicilinas y baño y corte, paga con Yape")
    assert lineas == [("Consulta general", 1), ("Amoxicilina 500 mg x 20 TAB", 2), ("Baño y corte", 1)]
    assert r["metodo_pago"] == "yape" and r["titulares"][0]["paciente_id"] == 1
    assert not r["sin_encontrar"]


def test_al_hablar_no_hay_comas():
    r, lineas = venta("cuenta de Rocco una consulta general dos amoxicilinas y baño y corte paga con yape")
    assert lineas == [("Consulta general", 1), ("Amoxicilina 500 mg x 20 TAB", 2), ("Baño y corte", 1)]
    assert venta("tres shampoo medicado de 250 ml una correa de 5 metros")[1] == [
        ("Shampoo medicado 250 ml", 3), ("Correa retráctil 5 m", 1)]
    e = interpretar_entrada("llegaron veinte cajas de amoxicilina a treinta y cinco soles y un alimento "
                            "diez correas de cuero a cuarenta soles")
    assert [(i["nombre"], i["cantidad"], i["precio"], i["categoria"]) for i in e] == [
        ("Amoxicilina", 20, 35.0, "medicamento"), ("Alimento", 1, None, "comida"), ("Correas de cuero", 10, 40.0, "accesorio")]


def test_cuenta_con_monto_variable_descuento_y_algo_desconocido():
    r, lineas = venta("cirugía a trescientos cincuenta soles, radiografía y un unicornio, con diez por ciento de descuento, tarjeta")
    assert lineas == [("Cirugía", 1), ("Radiografía", 1)]
    assert r["lineas"][0]["monto"] == 350 and r["descuento_pct"] == 10 and r["metodo_pago"] == "tarjeta"
    assert len(r["sin_encontrar"]) == 1 and "unicornio" in r["sin_encontrar"][0]


def test_si_hay_duda_da_opciones():
    r, _ = venta("un bravecto para Lucia")
    assert [o["id"] for o in r["lineas"][0]["opciones"]] == [3, 4]
    assert {t["cliente_id"] for t in r["titulares"]} == {10, 11}      # dos Lucías: elige la persona
    assert len(venta("consulta")[0]["lineas"][0]["opciones"]) == 2
