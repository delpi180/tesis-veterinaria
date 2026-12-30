"""Alertas al recetar. Se prueba tanto lo que debe avisar como lo que NO: una
alarma que suena siempre termina ignorada."""
import pytest
from services.seguridad_medicacion import revisar


def tipos(*a, **k):
    return [x["tipo"] for x in revisar(*a, **k)]


@pytest.mark.parametrize("alergia,med,avisa", [
    ("Penicilina", "Amoxicilina 500 mg x 20 TAB", True),
    ("amoxicilina", "Ampicilina", True),
    ("Alérgico a los AINES", "Meloxivet 4mg", True),
    ("Metronidazol", "METRONIDAZOL 250 mg", True),
    ("Pollo", "Amoxicilina", False),
    ("No refiere alergia a penicilina", "Amoxicilina", False),
    ("Ninguna", "Amoxicilina", False),
    (None, "Amoxicilina", False),
])
def test_alergias(alergia, med, avisa):
    assert ("alergia" in tipos([med], alergias=alergia)) is avisa


def test_dos_aines_y_aine_con_corticoide():
    assert tipos(["Meloxicam", "Carprofeno"]) == ["interaccion"]
    assert tipos(["Prednisolona"], en_curso=["Meloxicam 1.5 mg"]) == ["interaccion"]
    assert tipos(["Meloxicam", "Amoxicilina"]) == []


def test_duplicado_solo_si_ya_lo_tomaba():
    assert tipos(["Meloxicam 1 mg"], en_curso=["Meloxicam 4 mg"]) == ["duplicado"]
    assert tipos(["Meloxicam inyectable", "Meloxicam tabletas"]) == []


def test_especie_y_condicion():
    assert tipos(["Paracetamol"], especie="Felino") == ["especie"]
    assert tipos(["Paracetamol"], especie="Canino") == []
    assert tipos(["Meloxicam"], condiciones="Insuficiencia renal crónica") == ["condicion"]


def test_lo_grave_va_primero():
    r = revisar(["Meloxicam"], alergias="AINE", condiciones="renal")
    assert [a["nivel"] for a in r] == ["alta", "media"]


def test_endpoint(client, admin):
    pac = client.get("/api/pacientes/", headers=admin).json()
    pac = (pac if isinstance(pac, list) else pac["items"])[0]
    url = f"/api/pacientes/{pac['id']}/revisar-medicacion"
    r = client.post(url, json={"medicamentos": ["Meloxicam", "Carprofeno"]}, headers=admin)
    assert r.status_code == 200
    assert any(a["tipo"] == "interaccion" for a in r.json()["alertas"])
    assert client.post(url, json={"medicamentos": []}).status_code == 401
    assert client.post("/api/pacientes/999999/revisar-medicacion",
                       json={"medicamentos": []}, headers=admin).status_code == 404
