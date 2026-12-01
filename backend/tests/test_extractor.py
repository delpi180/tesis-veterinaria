"""
Tests del pipeline de extracción de historia clínica.
La llamada a OpenAI se mockea para que sean rápidos y deterministas.
"""
import json
from unittest.mock import patch, MagicMock

from services import historia_extractor as H


def test_schema_estricto_bien_formado():
    s = H.HISTORIA_SCHEMA
    assert s["additionalProperties"] is False
    # todas las propiedades deben estar en required (regla de structured outputs strict)
    assert set(s["required"]) == set(s["properties"].keys())
    # enums cerrados incluyen null
    assert None in s["properties"]["mucosas"]["enum"]
    assert "ictericas" in s["properties"]["mucosas"]["enum"]


def test_validar_rangos():
    assert H._validar_rangos({"temperatura_c": 39.2}) == {}
    assert "temperatura_c" in H._validar_rangos({"temperatura_c": 392})
    assert "frecuencia_cardiaca" in H._validar_rangos({"frecuencia_cardiaca": 999})
    assert H._validar_rangos({"temperatura_c": None}) == {}
    # valores límite válidos
    assert H._validar_rangos({"condicion_corporal": 9}) == {}


def test_resolver_fechas_relativas():
    from datetime import date
    hoy = date(2026, 6, 12)
    assert H._resolve_date("mañana", hoy) == "2026-06-13"
    assert H._resolve_date("en una semana", hoy) == "2026-06-19"
    assert H._resolve_date("en dos meses", hoy) == "2026-08-12"
    # ya ISO → sin cambios
    assert H._resolve_date("2026-12-25", hoy) == "2026-12-25"


def _fake_completion(payload: dict):
    msg = MagicMock()
    msg.content = json.dumps(payload)
    msg.refusal = None
    comp = MagicMock()
    comp.choices = [MagicMock(message=msg)]
    comp.usage = MagicMock(prompt_tokens=10, completion_tokens=20)
    return comp


def test_extraer_historia_estructura(monkeypatch):
    payload = {
        "motivo_consulta": "vómitos",
        "temperatura_c": 392,          # fuera de rango a propósito
        "mucosas": "palidas",
        "proxima_cita": "en una semana",
        "tratamiento_items": [{"medicamento": "metronidazol", "dosis": "12h",
                               "via": None, "frecuencia": None, "duracion": "5 días"}],
        "vacunas_items": [],
        "_inferencias": {"mucosas": "explicito", "hidratacion": "inferido"},
    }
    # rellenar el resto de claves del esquema con null
    for k in H.HISTORIA_SCHEMA["properties"]:
        payload.setdefault(k, None)

    fake_client = MagicMock()
    fake_client.chat.completions.create.return_value = _fake_completion(payload)

    monkeypatch.setattr(H.settings, "openai_api_key", "test-key")
    with patch.object(H, "OpenAI", return_value=fake_client):
        r = H.extraer_historia("Vómitos, temperatura 392, mucosas pálidas, control en una semana")

    # datos correctos
    assert r["datos"]["motivo_consulta"] == "vómitos"
    assert r["datos"]["mucosas"] == "palidas"
    # fecha relativa resuelta
    assert r["datos"]["proxima_cita"].startswith("2026-")
    # alerta de rango detectada
    assert "temperatura_c" in r["alertas_rango"]
    # inferencia de hidratacion descartada (campo en null), mucosas conservada
    assert "mucosas" in r["inferencias"]
    assert "hidratacion" not in r["inferencias"]


# ── Valores clínicos sin respaldo en el dictado ──────────────────────────────

def test_guardia_vacia_lo_que_el_dictado_no_menciona():
    datos = {"pronostico": "favorable", "hidratacion": "grave_10", "estado_sensorio": "alerta",
             "condicion_corporal": 5, "mucosas": "rosadas", "motivo_consulta": "golpe de calor"}
    texto = "Bulldog, colapso tras paseo. Jadeo intenso, T 41,5 °C, mucosas congestivas."
    quitados = H._quitar_sin_respaldo(datos, texto)
    assert set(quitados) == {"pronostico", "hidratacion", "estado_sensorio", "condicion_corporal"}
    assert datos["mucosas"] == "rosadas"            # "mucosas" sí se dijo
    assert datos["motivo_consulta"] == "golpe de calor"   # solo toca campos clínicos


def test_guardia_respeta_lo_dictado():
    datos = {"pronostico": "reservado", "hidratacion": "moderada_7", "estado_sensorio": "deprimido",
             "condicion_corporal": 5}
    texto = "Está decaído, deshidratado, CC 5/9. Pronóstico reservado."
    assert H._quitar_sin_respaldo(datos, texto) == []
    assert datos["pronostico"] == "reservado" and datos["condicion_corporal"] == 5


def test_guardia_no_toca_nulos():
    datos = {"pronostico": None}
    assert H._quitar_sin_respaldo(datos, "sin nada") == []


def test_resolver_hoy_y_cero_dias():
    hoy = H.date(2026, 6, 12)
    assert H._resolve_date("hoy", hoy) == "2026-06-12"
    assert H._resolve_date("en 0 días", hoy) == "2026-06-12"
    assert H._resolve_date("en 4 semanas", hoy) == "2026-07-10"       # 28 días exactos
    assert H._resolve_date("en 30 días", hoy) == "2026-07-12"
    assert H._resolve_date("en 12 meses", hoy) == "2027-06-12"
    assert H._resolve_date("en 8 meses", hoy) == "2027-02-12"


def test_el_resultado_de_extraer_no_trae_pronostico_inventado(monkeypatch):
    payload = {"motivo_consulta": "primera vacunación", "pronostico": "favorable",
               "estado_sensorio": "alerta", "peso_kg": 4.2,
               "_inferencias": {"pronostico": "explicito", "estado_sensorio": "inferido"}}
    for k in H.HISTORIA_SCHEMA["properties"]:
        payload.setdefault(k, None)
    fake = MagicMock()
    fake.chat.completions.create.return_value = _fake_completion(payload)
    monkeypatch.setattr(H.settings, "openai_api_key", "test-key")
    with patch.object(H, "OpenAI", return_value=fake):
        r = H.extraer_historia("Canino Labrador 2 meses 4,2 kg. Motivo: primera vacunación.")
    assert r["datos"]["pronostico"] is None
    assert r["datos"]["estado_sensorio"] is None
    assert "pronostico" not in r["inferencias"]       # sin marca colgando de un campo vacío
    assert r["datos"]["peso_kg"] == 4.2


def test_dosis_por_edad_se_calcula_en_codigo():
    hoy = H.date(2026, 12, 1)
    # 3 meses (~91 días) y "a las 16 semanas" (112 días) -> faltan ~3 semanas
    assert H._dosis_por_edad("Felino, 3 meses, Macho. Control: 3.ª dosis a las 16 semanas.", hoy) == H.date(2026, 12, 22)
    # 4 meses y "al año de edad" -> faltan ~8 meses
    f = H._dosis_por_edad("Canino, 4 meses. Control: refuerzo al año de edad.", hoy)
    assert H.date(2027, 7, 25) <= f <= H.date(2027, 8, 10)
    # sin edad actual, sin plazo por edad, o ya pasada la edad objetivo -> nada
    assert H._dosis_por_edad("Control: 3.ª dosis a las 16 semanas.", hoy) is None
    assert H._dosis_por_edad("Canino, 3 meses. Control en 3 semanas.", hoy) is None
    assert H._dosis_por_edad("Canino, 2 años. Control: a las 16 semanas.", hoy) is None


def test_correccion_solo_si_el_modelo_se_equivoco_por_mas_de_una_semana():
    hoy = H.date(2026, 12, 1)
    texto = "Felino, 3 meses. Control: 3.ª dosis a las 16 semanas."
    mal = {"vacunas_items": [{"vacuna": "triple felina", "proxima_dosis": "2027-03-02"}]}
    H._corregir_dosis_por_edad(mal, texto, hoy)
    assert mal["vacunas_items"][0]["proxima_dosis"] == "2026-12-22"
    cerca = {"vacunas_items": [{"vacuna": "triple felina", "proxima_dosis": "2026-12-29"}]}
    H._corregir_dosis_por_edad(cerca, texto, hoy)
    assert cerca["vacunas_items"][0]["proxima_dosis"] == "2026-12-29"   # dentro de 7 días: se respeta


def test_proxima_cita_siempre_es_fecha_o_nula():
    hoy = H.date(2026, 12, 1)
    d = {"proxima_cita": "alta", "vacunas_items": [{"vacuna": "x", "proxima_dosis": "pronto"}]}
    H._asegurar_fechas(d, "Alta médica.", hoy)
    assert d["proxima_cita"] is None
    assert d["vacunas_items"][0]["proxima_dosis"] is None
    d = {"proxima_cita": "2026-12-08"}
    H._asegurar_fechas(d, "control en 7 días", hoy)
    assert d["proxima_cita"] == "2026-12-08"      # una fecha válida del modelo no se toca


def test_respaldo_de_cita_por_plazo_explicito():
    hoy = H.date(2026, 12, 1)
    casos = {
        "Tratamiento: fenbendazol. Control: repetir el interno en 3 meses.": "2027-03-01",
        "Control: retiro de puntos en 10 días.": "2026-12-11",
        "Control: T4 en 3 semanas.": "2026-12-22",
        "Control: control en 4 semanas, perfil renal en 3 meses.": "2026-12-29",   # el más cercano
    }
    for texto, esperado in casos.items():
        d = {"proxima_cita": None}
        H._asegurar_fechas(d, texto, hoy)
        assert d["proxima_cita"] == esperado, texto
    # sin plazo, o con plazo en horas (monitoreo de hospitalización): nada
    for texto in ("Alta. Control anual.", "Control: creatinina y potasio en 12 horas.", "Hospitalización 24 horas."):
        d = {"proxima_cita": None}
        H._asegurar_fechas(d, texto, hoy)
        assert d["proxima_cita"] is None, texto


# ── Rescate de lo dictado que ningún campo recogió ───────────────────────────

def test_rescate_agrega_a_detalle_lo_que_no_tiene_campo():
    datos = {"motivo_consulta": "se rasca las orejas", "detalle": None, "examen_particular": {}}
    texto = "Se rasca las orejas. Cerumen oscuro y ácaros en la otoscopia."
    r = H._rescatar_sin_ubicar(datos, texto)
    assert any("cerumen" in f.lower() for f in r)
    assert "cerumen oscuro" in datos["detalle"].lower()
    assert datos["detalle"].startswith("Dictado sin ubicar")


def test_rescate_no_duplica_lo_que_ya_esta_en_su_campo():
    datos = {"motivo_consulta": "vómitos", "mucosas": "rosadas", "hidratacion": "leve_5",
             "temperatura_c": 38.6, "detalle": None, "examen_particular": {"digestivo": "abdomen blando"}}
    texto = "Vómitos. Mucosas rosadas, deshidratación leve, T 38,6, abdomen blando."
    assert H._rescatar_sin_ubicar(datos, texto) == []
    assert datos["detalle"] is None


def test_rescate_ignora_razas_y_rotulos():
    datos = {"motivo_consulta": "primera vacunación", "detalle": None}
    assert H._rescatar_sin_ubicar(datos, "Canino, Labrador, 2 meses. Hallazgos: primera vacunación.") == []
