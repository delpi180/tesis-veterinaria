"""Si la IA se cae, el doctor igual recibe el formulario a medio llenar."""
import main
from services import historia_extractor as H
from services.extractor_respaldo import extraer_historia_respaldo

DICTADO = (
    "Viene por vómitos y decaimiento desde hace dos días. Temperatura 39.8, peso 12.5 kilos, "
    "frecuencia cardiaca 120, frecuencia respiratoria 28. Mucosas pálidas, está deprimido. "
    "Diagnóstico presuntivo gastroenteritis aguda. "
    "Metronidazol 250 mg oral cada 12 horas por 5 días y omeprazol 10 mg cada 24 horas por 7 días. "
    "Pronóstico favorable. Control en 5 días."
)


def test_extrae_lo_esencial():
    d = extraer_historia_respaldo(DICTADO)["datos"]
    assert (d["temperatura_c"], d["peso_kg"]) == (39.8, 12.5)
    assert (d["frecuencia_cardiaca"], d["frecuencia_respiratoria"]) == (120, 28)
    assert (d["mucosas"], d["estado_sensorio"], d["pronostico"]) == ("palidas", "deprimido", "favorable")
    assert d["motivo_consulta"].startswith("vómitos")
    assert "gastroenteritis" in d["diagnostico_presuntivo"]
    met, ome = d["tratamiento_items"]
    assert (met["medicamento"], met["frecuencia"], met["duracion"]) == ("Metronidazol", "cada 12 horas", "5 días")
    assert (ome["medicamento"], ome["dosis"]) == ("Omeprazol", "10 mg")
    assert d["proxima_cita"]
    assert DICTADO in d["detalle"]          # nada se pierde


def test_numeros_dichos_en_palabras():
    """Un signo vital mal copiado es peor que uno vacío: «ciento diez» llegó a salir como 10."""
    def vitales(texto):
        d = extraer_historia_respaldo(texto)["datos"]
        return (d["temperatura_c"], d["peso_kg"], d["frecuencia_cardiaca"], d["frecuencia_respiratoria"])

    assert vitales(
        "Pesa trece kilos y tiene treinta y nueve punto dos de temperatura. "
        "Frecuencia cardiaca ciento diez. Frecuencia respiratoria veintiocho."
    ) == (39.2, 13, 110, 28)
    assert vitales("Peso doce kilos y medio, temperatura treinta y ocho coma seis, frecuencia cardiaca cien") == (
        38.6, 12.5, 100, None)
    assert vitales("Frecuencia cardiaca doscientos veinte") == (None, None, 220, None)
    assert vitales("Pesa cuatro punto veinticinco kilos") == (None, 4.25, None, None)
    # El número de al lado no se le pega a la temperatura
    assert vitales("Tomo temperatura. Frecuencia cardiaca 110") == (None, None, 110, None)


def test_no_inventa():
    d = extraer_historia_respaldo("Paciente en buen estado general.")["datos"]
    for campo in ("temperatura_c", "peso_kg", "mucosas", "pronostico", "diagnostico_presuntivo", "proxima_cita"):
        assert d[campo] is None, campo
    assert d["tratamiento_items"] == []


def test_valores_dentro_de_las_opciones():
    d = extraer_historia_respaldo(DICTADO)["datos"]
    for campo, valores in H._CERRADOS.items():
        assert d[campo] is None or d[campo] in valores, campo
    assert set(d) == {k for k in H.HISTORIA_SCHEMA["properties"] if not k.startswith("_")}


def _falla(*a, **k):
    raise RuntimeError("OpenAI caído: sk-secreto")


def test_endpoint_cae_al_respaldo(client, doctor, monkeypatch):
    monkeypatch.setattr(main, "extraer_historia", _falla)
    monkeypatch.setattr(main.settings, "modulos_tesis", False)
    r = client.post("/api/procesar-historia", json={"texto": DICTADO}, headers=doctor)
    assert r.status_code == 200 and r.json()["motor"] == "respaldo"


def test_midiendo_la_tesis_la_falla_se_ve(client, doctor, monkeypatch):
    monkeypatch.setattr(main, "extraer_historia", _falla)
    monkeypatch.setattr(main.settings, "modulos_tesis", True)
    r = client.post("/api/procesar-historia", json={"texto": DICTADO}, headers=doctor)
    assert r.status_code == 502 and "sk-" not in r.text


def test_cabeceras_y_codigo_de_peticion(client):
    r = client.get("/api/health", headers={"X-Request-ID": "prueba-1234"})
    assert r.headers["x-request-id"] == "prueba-1234"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/health", headers={"X-Request-ID": "malo\"<>"}).headers["x-request-id"] != "malo\"<>"
