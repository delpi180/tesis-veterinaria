from datetime import timedelta

from core.tiempo import hoy_peru


def test_reporte_cuadra(client, admin):
    r = client.get("/api/dashboard/reportes", headers=admin).json()
    assert len(r["ingresos_por_dia"]) == r["dias"]
    assert round(sum(d["total"] for d in r["ingresos_por_dia"]), 2) == round(r["actual"]["ingreso"], 2) == round(r["ingreso_total"], 2)
    assert round(sum(m["total"] for m in r["metodos_pago"]), 2) == round(r["ingreso_total"], 2)


def test_el_periodo_anterior_tiene_el_mismo_largo(client, admin):
    q = "/api/dashboard/reportes?desde={}&hasta={}"
    actual = client.get(q.format("2026-12-11", "2026-12-20"), headers=admin).json()
    previo = client.get(q.format("2026-12-01", "2026-12-10"), headers=admin).json()
    assert actual["anterior"] == previo["actual"]


def test_fechas_al_reves(client, admin):
    assert client.get("/api/dashboard/reportes?desde=2026-12-20&hasta=2026-12-01", headers=admin).status_code == 422


def test_el_mes_no_se_queda_en_las_ultimas_50_ventas(client, admin):
    """La pantalla Ventas sumaba solo la primera página y mostraba ingresos de menos."""
    hoy = hoy_peru()
    q = f"desde={hoy - timedelta(days=29)}&hasta={hoy}"
    lista = client.get(f"/api/ventas/?{q}&limit=500", headers=admin).json()
    vigentes = [v for v in lista if not v.get("anulada")]
    r = client.get(f"/api/dashboard/reportes?{q}", headers=admin).json()
    assert r["actual"]["ventas"] == len(vigentes)
    assert r["items_vendidos"] == sum(i["cantidad"] for v in vigentes for i in v["items"])
    assert r["top_por_monto"] == sorted(r["top_por_monto"], key=lambda x: -x["monto"])
