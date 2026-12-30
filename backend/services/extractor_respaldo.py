"""Extractor sin IA: lo que llena el formulario cuando OpenAI no responde.

Antes, una caída de OpenAI (o quedarse sin internet) dejaba al doctor con un
mensaje de error y el dictado sin usar. Este extractor reconoce con reglas lo que
tiene un formato claro —signos vitales, opciones cerradas, medicamentos, fechas—
y deja el dictado completo en «detalle» para que no se pierda nada.

Extrae menos que la IA y no lo disimula: la respuesta va marcada con
`motor = "respaldo"` y la pantalla lo avisa. Nunca se usa con los módulos de
tesis encendidos, porque mezclaría sus tiempos con los de la IA.
"""
import re
import time
from datetime import datetime

from services import historia_extractor as H

_NUM = r"(\d{1,3}(?:[.,]\d{1,2})?)"
_DEC_HABLADO = re.compile(r"(\d+)\s+(?:punto|coma|con)\s+(\d{1,2})\b")
_Y_MEDIO = re.compile(r"(\d+)(\s+(?:kilos?|kg|grados?))?\s+y\s+medio\b")
_CENTENAS = {"cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300}
_RE_CENTENA = re.compile(r"\b(" + "|".join(sorted(_CENTENAS, key=len, reverse=True)) + r")\b(?:\s+(\d{1,2})\b)?")

# Entre el nombre y su número no se cruza un punto ni otro número: antes, en «…de
# temperatura. Frecuencia cardiaca 110», la temperatura podía llevarse el 110.
_VITALES = {
    "temperatura_c": rf"{_NUM}\s*(?:°|grados?)?\s*(?:c\b)?\s*de temperatura|(?:temperatura|\btemp\b|fiebre)[^\d.;]{{0,20}}{_NUM}|{_NUM}\s*grados",
    "peso_kg": rf"(?:\bpesa\b|\bpeso\b)[^\d.;]{{0,12}}{_NUM}|{_NUM}\s*(?:kg|kilos?)\b(?!/)",
    "frecuencia_cardiaca": rf"(?:frecuencia card[ií]aca|\bfc\b)[^\d.;]{{0,12}}{_NUM}|{_NUM}\s*(?:lpm|latidos)",
    "frecuencia_respiratoria": rf"(?:frecuencia respiratoria|\bfr\b)[^\d.;]{{0,12}}{_NUM}|{_NUM}\s*(?:rpm|respiraciones)",
}
_OPCIONES = {
    "mucosas": [("palidas", r"mucosas?\W+(?:\w+\W+){0,2}p[aá]lidas?"), ("rosadas", r"mucosas?\W+(?:\w+\W+){0,2}rosad"),
                ("congestivas", r"mucosas?\W+(?:\w+\W+){0,2}congestiv"), ("ictericas", r"mucosas?\W+(?:\w+\W+){0,2}ict[eé]ric"),
                ("cianoticas", r"mucosas?\W+(?:\w+\W+){0,2}cian[oó]tic")],
    "estado_sensorio": [("deprimido", r"deprimid|decaid|decaíd|let[aá]rgic"), ("alerta", r"\balerta\b|\bactiv[oa]\b")],
    "tipo_consulta": [("urgencia", r"urgencia|emergencia"), ("vacunacion", r"vacunaci[oó]n"),
                      ("control", r"(?:viene|acude|consulta)\s+(?:a|de|por|para)\s+(?:su\s+)?control")],
    "pronostico": [("desfavorable", r"pron[oó]stico\s+desfavorable"), ("favorable", r"pron[oó]stico\s+favorable"),
                   ("reservado", r"pron[oó]stico\s+reservado"), ("grave", r"pron[oó]stico\s+grave")],
}
_FARMACOS = (
    r"amoxicilina|ampicilina|enrofloxacina|metronidazol|cefalexina|doxiciclina|ivermectina|fenbendazol|"
    r"prazicuantel|dexametasona|prednisolona|prednisona|tramadol|meloxicam|carprofeno|omeprazol|ranitidina|"
    r"metoclopramida|ondansetr[oó]n|maropitant|furosemida|enalapril|fenobarbital|sucralfato"
)
_DOSIS = re.compile(r"(\d+(?:[.,]\d+)?|media|una|un)\s*(mg/kg|ml/kg|mg|ml|tabletas?|gotas?|c[aá]psulas?)", re.I)
_VIA = re.compile(r"\b(oral|subcut[aá]nea|intramuscular|intravenosa|t[oó]pica|[oó]tica|oft[aá]lmica)\b", re.I)
_FRECUENCIA = re.compile(r"cada\s+(\d+)\s+(horas?|d[ií]as?)", re.I)
_DURACION = re.compile(r"(?:por|durante)\s+(\d+)\s+(d[ií]as?|semanas?)", re.I)


def _en_cifras(texto: str) -> str:
    """El dictado con los números en cifras: «ciento diez» → 110, «doce kilos y medio» → 12.5."""
    t = H._numeros_a_cifras(texto)
    t = _RE_CENTENA.sub(lambda m: str(_CENTENAS[m.group(1)] + int(m.group(2) or 0)), t)
    t = _DEC_HABLADO.sub(r"\1.\2", t)
    return _Y_MEDIO.sub(lambda m: f"{m.group(1)}.5{m.group(2) or ''}", t)


def _primero(patron: str, texto: str):
    m = re.search(patron, texto, re.I)
    return next((g for g in m.groups() if g), None) if m else None


def _tras(patron: str, texto: str) -> str | None:
    """Lo que sigue a una palabra clave, hasta el final de la frase."""
    m = re.search(rf"(?:{patron})\s*(?:es|:|,|de|por)?\s*([^.;\n]{{3,160}})", texto, re.I)
    return m.group(1).strip(" ,") if m else None


def _tratamientos(texto: str, catalogo: list[str]) -> list[dict]:
    propios = {re.split(r"[\s\d]", c.strip())[0].lower() for c in catalogo if c and c.strip()}
    nombres = "|".join([_FARMACOS] + [re.escape(p) for p in propios if len(p) >= 6])
    marcas = list(re.finditer(rf"\b({nombres})\b", texto, re.I))
    salida, vistos = [], set()
    for i, m in enumerate(marcas):
        nombre = m.group(1)
        if nombre.lower() in vistos:
            continue
        vistos.add(nombre.lower())
        # La pauta llega hasta el siguiente medicamento o el final de la frase.
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        tramo = re.split(r"\.\s|[;\n]", texto[m.start():fin])[0]
        dosis, via = _DOSIS.search(tramo), _VIA.search(tramo)
        frec, dur = _FRECUENCIA.search(tramo), _DURACION.search(tramo)
        salida.append({
            "medicamento": nombre.capitalize(),
            "dosis": dosis.group(0) if dosis else None,
            "via": via.group(1).capitalize() if via else None,
            "frecuencia": frec.group(0).lower() if frec else None,
            "duracion": f"{dur.group(1)} {dur.group(2)}" if dur else None,
            "dicho": tramo.strip(" ,"),
        })
    return salida


def extraer_receta_respaldo(texto: str, db=None) -> dict:
    """Receta dictada sin IA: misma forma que `extraer_receta`."""
    catalogo = H.catalogo_medicamentos(db)
    items = _tratamientos(texto if re.search(r"\d", texto) else _en_cifras(texto), catalogo)
    for item in items:
        item["en_catalogo"] = H.coincide_con_catalogo(item["medicamento"], catalogo)
    return {
        "diagnostico": _tras(r"diagn[oó]stico(?: presuntivo)?", texto),
        "indicaciones": _tras(r"indicaciones|se indica|recomiendo|se recomienda", texto),
        "items": items, "transcripcion": texto, "latencia_ms": None,
    }


def extraer_historia_respaldo(texto: str, db=None, solo_volki: bool = False) -> dict:
    """Misma forma de respuesta que `extraer_historia`, sin llamar a ningún servicio."""
    t0 = time.perf_counter()
    hoy = datetime.now(H._LIMA_TZ).date()
    plano = _en_cifras(texto)

    datos: dict = {k: None for k in H.HISTORIA_SCHEMA["properties"] if not k.startswith("_")}
    datos.update(examen_particular={}, examen_estado={}, tratamiento_items=[], vacunas_items=[])

    for campo, patron in _VITALES.items():
        valor = _primero(patron, plano)
        if valor:
            n = float(valor.replace(",", "."))
            datos[campo] = n if campo in ("temperatura_c", "peso_kg") else int(n)
    for campo, opciones in _OPCIONES.items():
        datos[campo] = next((v for v, p in opciones if re.search(p, texto, re.I)), None)

    datos["motivo_consulta"] = _tras(r"motivo de (?:la )?consulta|viene por|acude por|consulta por", texto) or (
        re.split(r"[.;\n]", texto.strip())[0][:160].strip() or None)
    datos["tiempo_evolucion"] = _primero(r"((?:desde\s+)?hace\s+\w+\s+(?:horas?|d[ií]as?|semanas?|mes(?:es)?))", texto)
    datos["diagnostico_presuntivo"] = _tras(r"diagn[oó]stico(?: presuntivo)?|impresi[oó]n diagn[oó]stica", texto)
    datos["indicaciones"] = _tras(r"indicaciones|se indica|recomiendo|se recomienda", texto)

    catalogo = H.catalogo_medicamentos(db)
    # El texto original conserva tildes; el convertido hace falta cuando el dictado
    # trae los números en palabras ("cada doce horas").
    datos["tratamiento_items"] = _tratamientos(texto if re.search(r"\d", texto) else plano, catalogo)
    for item in datos["tratamiento_items"]:
        item["en_catalogo"] = H.coincide_con_catalogo(item["medicamento"], catalogo)

    H._asegurar_fechas(datos, texto, hoy)
    datos["detalle"] = f"Dictado completo (sin IA): {texto.strip()}"

    return {
        "datos": datos,
        "inferencias": {},
        "alertas_rango": H._validar_rangos(datos),
        "sin_ubicar": [],   # el dictado entero ya quedó en «detalle»
        "transcripcion": texto,
        "latencia_ms": round((time.perf_counter() - t0) * 1000),
        "motor": "respaldo",
    }
