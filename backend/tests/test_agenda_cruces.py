"""Mover y alargar turnos en el calendario sin que un doctor quede con dos a la vez."""
from datetime import datetime, timedelta, timezone

from tests.test_agenda_simultanea import _borrar_citas, _pacientes, _tres_doctores


def test_cruces_por_duracion(client, admin):
    doc, otro = [d["id"] for d in _tres_doctores(client, admin)[:2]]
    p1, p2 = _pacientes(client, admin, 2)
    base = (datetime.now(timezone.utc) + timedelta(days=430)).replace(hour=15, minute=0, second=0, microsecond=0)
    en = lambda m: (base + timedelta(minutes=m)).isoformat()
    ids = []

    def crear(p, ini, fin, vet=doc):
        r = client.post("/api/citas/", headers=admin, json={
            "paciente_id": p, "fecha_hora": en(ini), "fecha_fin": en(fin) if fin else None, "veterinario_id": vet})
        if r.status_code == 201:
            ids.append(r.json()["id"])
        return r

    try:
        cirugia = crear(p1, 0, 90)
        assert cirugia.status_code == 201
        assert crear(p2, 60, 90).status_code == 409          # en medio de la cirugía
        assert "se cruza" in crear(p2, -15, None).json()["detail"]  # sin fin: ocupa 30 min
        assert crear(p2, 60, 90, otro).status_code == 201    # otro doctor sí puede
        seguido = crear(p2, 90, 120)
        assert seguido.status_code == 201                    # justo al terminar
        url = f"/api/citas/{ids[0]}"
        assert client.put(url, json={"fecha_fin": en(100)}, headers=admin).status_code == 409   # alargar
        assert client.put(url, json={"notas": "ok"}, headers=admin).status_code == 200
        r = client.put(url, json={"fecha_hora": en(-120)}, headers=admin)                       # arrastrar
        assert r.status_code == 200
        assert datetime.fromisoformat(r.json()["fecha_fin"]) == base + timedelta(minutes=-30)   # dura lo mismo
        client.put(url, json={"estado": "cancelada"}, headers=admin)
        assert crear(p1, -120, -90).status_code == 201
        assert client.put(url, json={"estado": "pendiente"}, headers=admin).status_code == 409  # reactivar
    finally:
        _borrar_citas(ids)
