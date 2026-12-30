"""
historia_extractor.py
─────────────────────────────────────────────────────────────────────────────
Extrae campos estructurados de una historia clínica veterinaria a partir de
una transcripción de voz, usando GPT-4o-mini con response_format=json_object.

Devuelve:
  {
    "datos":        { ...campos clínicos sin _inferencias... },
    "inferencias":  { campo: "explicito"|"inferido", ... },
    "transcripcion": "texto original recibido"
  }
"""

import json
import re
import time
import unicodedata
from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from openai import OpenAI
from core.config import settings
from services import uso_ia
from services.vocabulario import (
    bloque_catalogo, catalogo_medicamentos, coincide_con_catalogo,
)

_LIMA_TZ = ZoneInfo("America/Lima")

_DIAS_ES = {
    "Monday": "lunes", "Tuesday": "martes", "Wednesday": "miércoles",
    "Thursday": "jueves", "Friday": "viernes", "Saturday": "sábado", "Sunday": "domingo",
}

_NUMS_ES = {
    "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11,
    "doce": 12, "quince": 15, "veinte": 20, "treinta": 30,
}

# ── Post-procesado de fechas relativas ────────────────────────────────────────

_DATE_PAT = re.compile(
    r'(?:en|dentro\s+de)\s+(\w+)\s+(d[ií]as?|semanas?|meses?|mes|a[ñn]os?)',
    re.IGNORECASE | re.UNICODE,
)


def _add_months(d: date, n: int) -> date:
    month = d.month - 1 + n
    year  = d.year + month // 12
    month = month % 12 + 1
    day   = min(d.day, monthrange(year, month)[1])
    return date(year, month, day)


def _resolve_date(expr: str, today: date) -> str:
    """
    Convierte una expresión de fecha relativa en español a ISO AAAA-MM-DD.
    Si ya es ISO o no se reconoce, devuelve la expresión original.
    """
    if not expr or not isinstance(expr, str):
        return expr
    s = expr.strip()
    # Ya es fecha ISO — no tocar
    if re.match(r'^\d{4}-\d{2}-\d{2}', s):
        return s
    lo = s.lower()
    # "mañana"
    if lo in ("mañana", "manana"):
        return (today + timedelta(days=1)).isoformat()
    if lo in ("hoy", "ahora"):
        return today.isoformat()
    # "en N días/semanas/meses/años"
    m = _DATE_PAT.search(lo)
    if m:
        num_tok, unit = m.group(1), m.group(2)
        n = int(num_tok) if num_tok.isdigit() else _NUMS_ES.get(num_tok)
        if n is not None:
            if "d" in unit[0]:               return (today + timedelta(days=n)).isoformat()
            if "s" in unit[0]:               return (today + timedelta(weeks=n)).isoformat()
            if unit.startswith("m"):         return _add_months(today, n).isoformat()
            if unit[0] in ("a", "á", "â"):  return _add_months(today, n * 12).isoformat()
    return s  # no reconocido: devolver tal cual


def _patch_dates(datos: dict, today: date) -> dict:
    """Aplica _resolve_date a proxima_cita y a proxima_dosis en vacunas_items."""
    if datos.get("proxima_cita"):
        datos["proxima_cita"] = _resolve_date(datos["proxima_cita"], today)
    vx = datos.get("vacunas_items") or []
    for item in vx:
        if item.get("proxima_dosis"):
            item["proxima_dosis"] = _resolve_date(item["proxima_dosis"], today)
    return datos


# ── Cifras habladas ─────────────────────────────────────────────────────────
# En un dictado real nadie dice "16 semanas": dice "dieciséis semanas". Los
# cálculos de fecha en código (plazos y edades) trabajan con cifras, así que se
# convierten antes. Solo se usa para esos cálculos, nunca para el texto guardado.
_UNIDADES = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
    "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20,
    "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
    "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
}
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_RE_COMPUESTO = re.compile(
    r"\b(" + "|".join(_DECENAS) + r")(?:\s+y\s+(" + "|".join(k for k in _UNIDADES if 0 < _UNIDADES[k] < 10) + r"))?\b"
)
_RE_UNIDAD = re.compile(r"\b(" + "|".join(sorted(_UNIDADES, key=len, reverse=True)) + r")\b")


def _numeros_a_cifras(texto: str) -> str:
    t = _quitar_tildes(texto or "")
    t = _RE_COMPUESTO.sub(lambda m: str(_DECENAS[m.group(1)] + (_UNIDADES[m.group(2)] if m.group(2) else 0)), t)
    return _RE_UNIDAD.sub(lambda m: str(_UNIDADES[m.group(1)]), t)


# ── Dosis que dependen de la edad ("a las 16 semanas", "al año de edad") ─────
#
# Restar edades es aritmética de calendario, que un modelo de lenguaje hace mal
# (una 3.ª dosis "a las 16 semanas" a un cachorro de 3 meses llegó a quedar en
# marzo). Si el dictado trae la edad y la edad objetivo, se calcula acá y se
# corrige el plazo SOLO cuando el modelo se equivocó por más de una semana: un
# plazo cercano se respeta, porque "3 meses" ya es una edad aproximada.
_EDAD_ACTUAL = re.compile(r"\b(\d+)\s*(meses|mes|semanas|semana|años|año|anos|ano)\b")
_EDAD_OBJETIVO = re.compile(r"\ba\s+las\s+(\d+)\s+semanas\b|\bal\s+a[ñn]o\s+de\s+edad\b")


def _dias_de(n: int, unidad: str) -> float:
    if unidad.startswith("mes"):
        return n * 30.4
    if unidad.startswith("sem"):
        return n * 7
    return n * 365


def _dosis_por_edad(texto: str, today: date) -> date | None:
    t = _numeros_a_cifras(texto)
    objetivo = _EDAD_OBJETIVO.search(t)
    if not objetivo:
        return None
    dias_objetivo = int(objetivo.group(1)) * 7 if objetivo.group(1) else 365
    # La edad actual es lo primero con unidad de tiempo ANTES del plazo objetivo
    # ("Felino, 3 meses, Macho… a las 16 semanas").
    ed = _EDAD_ACTUAL.search(t[:objetivo.start()])
    if not ed:
        return None
    faltan = round(dias_objetivo - _dias_de(int(ed.group(1)), ed.group(2)))
    return today + timedelta(days=faltan) if faltan > 0 else None


def _corregir_dosis_por_edad(datos: dict, texto: str, today: date) -> None:
    esperada = _dosis_por_edad(texto, today)
    if not esperada:
        return
    for item in datos.get("vacunas_items") or []:
        dada = item.get("proxima_dosis")
        try:
            d = date.fromisoformat(dada[:10]) if dada else None
        except ValueError:
            d = None
        if d is None or abs((d - esperada).days) > 7:
            item["proxima_dosis"] = esperada.isoformat()


# ── Próxima cita: que sea una fecha, y que no dependa de la suerte ───────────
#
# Dos fallas vistas al probar 60 casos: el modelo a veces escribe texto en vez de
# fecha ("alta", "hospitalización 24 horas") y, con el mismo dictado, unas veces
# saca la fecha de "repetir en 3 meses" y otras la deja vacía. Una cita que no se
# agenda es un paciente que no vuelve, así que se asegura en código.
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}")
_PLAZO_DE_CONTROL = re.compile(
    r"(?:control\w*|repet\w+|repetici[oó]n|retir\w+(?:\s+\w+){0,2}?\s+puntos|revis\w+|cirug[ií]a|"
    r"seguimiento|ecograf[ií]a|radiograf[ií]a|perfil|hemograma|cultivo|t4)\b[^.;\n]{0,80}?"
    r"\b(?:en|dentro\s+de)\s+(\d+)\s+(d[ií]as?|semanas?|meses|mes)\b",
    re.IGNORECASE,
)


def _cita_por_plazo(texto: str, today: date) -> str | None:
    """El plazo explícito MÁS CERCANO de control/repetición/retiro de puntos."""
    fechas = []
    for m in _PLAZO_DE_CONTROL.finditer(_numeros_a_cifras(texto)):
        r = _resolve_date(f"en {m.group(1)} {m.group(2)}", today)
        if _ISO.match(r):
            fechas.append(r)
    return min(fechas) if fechas else None


def _asegurar_fechas(datos: dict, texto: str, today: date) -> None:
    for item in datos.get("vacunas_items") or []:
        if item.get("proxima_dosis") and not _ISO.match(str(item["proxima_dosis"])):
            item["proxima_dosis"] = None
    cita = datos.get("proxima_cita")
    if cita and not _ISO.match(str(cita)):
        cita = None                      # texto suelto ("alta"): no es una fecha
    datos["proxima_cita"] = cita or _cita_por_plazo(texto, today)


# ── System prompt ─────────────────────────────────────────────────────────────

_SYSTEM_PROMPT_TPL = """
Eres un asistente de documentación clínica veterinaria para perros y gatos.
Recibes la transcripción de lo que un veterinario dictó en consulta. Extrae la
información a JSON siguiendo el esquema y las reglas de mapeo clínico.

REGLAS GENERALES:
- Devuelve SOLO JSON válido, sin markdown ni texto extra.
- Si un dato NO se menciona, pon null. NUNCA inventes datos no dichos.
- Para campos de OPCIONES CERRADAS, elige EXACTAMENTE uno de los valores
  permitidos según las reglas de mapeo. Interpreta el lenguaje coloquial del
  veterinario.
- Para cada campo de opción cerrada que completes, indica si fue EXPLÍCITO
  (el vet dio el dato claramente) o INFERIDO (lo dedujiste de una mención
  genérica). Esto va en el objeto "_inferencias".

NÚMEROS — constantes y dosis:
- Copia el número EXACTAMENTE como se dictó. No redondees, no lo ajustes al
  valor "habitual", no corrijas lo que te parezca raro. Si el dictado dice 4,
  escribe 4 aunque lo normal en ese fármaco fuera otra cifra.
- Convierte palabras a cifras SIN cambiar el valor, también dentro de las
  dosis: "treinta y nueve dos"→39.2; "cuatro kilos y medio"→4.5;
  "ciento veinte"→120; "cuatro miligramos por kilo"→"4 mg/kg";
  "cero punto uno"→"0.1". Nunca dejes el número escrito en palabras.
- En el habla se dice "seis kilos con ocho" o "seis ocho" para 6.8 kg, y "tres
  kilos con doscientos gramos" para 3.2 kg: "N kilos con M" es N.M (M de dos
  cifras o gramos). "treinta y ocho coma seis" es 38.6. Nunca te quedes solo con
  la parte entera del peso.
- Si un número quedó cortado o no se entiende, pon null en ese campo. Un hueco
  se completa a mano; un número inventado se le administra al animal.

TRATAMIENTOS vs VACUNAS — no se mezclan:
- "vacunas_items": SOLO biológicos de inmunización (quíntuple, séxtuple,
  antirrábica, triple felina, tos de las perreras/bordetella, y marcas como
  Nobivac, Vanguard, Eurican, Defensor, Rabisin). Van con su lote y su
  próxima dosis; NO llevan dosis en mg ni frecuencia.
- "tratamiento_items": todo lo demás que se administra o receta — antibióticos,
  antiinflamatorios, antiparasitarios (ivermectina, praziquantel), analgésicos.
  Un antiparasitario NO es una vacuna aunque se aplique el mismo día.
- Si en la misma frase hay vacuna y fármaco ("le puse la antirrábica y le di
  praziquantel"), separa cada uno en su lista.

UNA LÍNEA POR PAUTA:
- Un mismo fármaco puede aparecer VARIAS veces si tiene pautas distintas, y
  todas van como líneas separadas: "enrofloxacina inyectable hoy y tabletas
  por 7 días" son DOS líneas; "fenobarbital 5 mg/kg de carga y después
  2.5 mg/kg cada 12 horas" también.
- Solo se unifica cuando el veterinario se CORRIGE sobre lo que acaba de decir
  ("no, mejor cada 8 horas"): ahí queda una sola línea, la corregida.
- "via" es la vía de administración (oral, SC, IM, IV, tópica, oftálmica,
  ótica). NO es la presentación: "tabletas", "jarabe" o "inyectable" van en el
  nombre del medicamento.
- "dicho" es el fragmento LITERAL del dictado del que sacaste esa línea,
  copiado tal cual. Deja ver qué se oyó, para poder compararlo de un vistazo.

NO PIERDAS LO DICTADO — dónde va cada cosa:
- "tratamiento_items": SOLO fármacos con nombre (con o sin dosis). Si el dictado
  menciona varios fármacos como opciones ("fenbendazol o pirantel"), pon cada uno
  en su línea; no elijas por el veterinario.
- "indicaciones": todo lo demás del plan que no es un fármaco: dieta, reposo,
  manejo ("manejo multimodal", "arnés en lugar de collar"), cirugía o procedimiento
  indicado, fluidoterapia, fisioterapia, control de peso, seguimiento y
  recomendaciones al propietario. Copia estas frases tal como se dictaron; no las
  resumas ni las descartes porque no tengan dosis.
- "diagnostico_*": el nombre de la enfermedad con sus siglas, grados, estadios y
  calificativos tal cual ("grado III", "Estadio C", "(DAPP)", "IRIS estadio dos" →
  "IRIS estadio 2", "estable", "controlado", "en reducción de peso"). No los
  acortes. Si el veterinario no dice "diagnóstico" pero concluye algo ("lo veo
  sano y apto para vacunar", "cicatrización adecuada"), eso es el diagnóstico
  presuntivo.
- HALLAZGOS DEL EXAMEN FÍSICO → "examen_particular", un sistema por hallazgo,
  copiando la frase dictada (sin resumir). Si un mismo sistema tiene varios
  hallazgos, júntalos con coma:
    tegumentario: piel, pelo, prurito, alopecia, descamación, eritema, heridas,
                  garrapatas/pulgas, masas cutáneas, nudos del pelaje
    cardiovascular: soplo, arritmia, pulso, frecuencia cardiaca alterada
    respiratorio: tos, estornudos, secreción nasal, disnea, jadeo, auscultación
    digestivo: abdomen, vómitos, diarrea, heces, tenesmo, dientes/encías/sarro/
               gingivitis/halitosis, sacos anales, palpación abdominal
    urinario: orina, hematuria, vejiga, riñones, obstrucción urinaria
    reproductor: útero, testículos, mamas, secreción vaginal, celo, gestación
    nervioso: convulsiones, desorientación, ataxia, parálisis, reflejos
    musculoesqueletico: cojera, dolor articular, cadera, fractura, atrofia muscular
    linfatico: ganglios/linfonodos aumentados
    sentidos: ojos (blefaroespasmo, fluoresceína, secreción ocular) y oídos
              (cerumen, otoscopia, ácaros, secreción ótica)
    endocrino: tiroides, nódulo tiroideo, T4, polidipsia/poliuria endocrina
  Los "negativos pertinentes" también se anotan ("sin secreciones" → en el
  sistema que corresponde, "sin estornudos" → respiratorio; "ojos y nariz
  limpios" → sentidos y respiratorio).
- Resultados de laboratorio o estudios hechos en la consulta (creatinina, T4,
  citología, test rápido, ecografía, leucocitosis) → "detalle" (anamnesis) si no
  son un examen solicitado a futuro. Los solicitados a futuro → "examenes_solicitados".
- "_no_ubicado": lista de frases CORTAS, copiadas tal cual del dictado, con todo
  dato clínico que NO pudiste poner en ningún otro campo (un hallazgo sin sistema
  claro, un resultado de laboratorio, un antecedente, una indicación suelta). Es
  tu red de seguridad: es mejor listar de más un dato clínico que perderlo.
  NO listes muletillas, saludos, la identificación del animal (especie, raza,
  edad, sexo, nombre) ni nada que ya hayas escrito en otro campo. Vacía [] si no
  quedó nada fuera.
- Nunca dejes fuera un término clínico dictado (diagnóstico, sigla, fármaco,
  procedimiento, hallazgo). Si no sabes en qué campo va, ponlo en "detalle" o en
  "indicaciones" en vez de omitirlo.

ALIMENTACIÓN:
- "alimentacion_veces_dia": cuántas veces come al día, solo si se dijo.
- "alimentacion_libre_demanda": true solo si dice que come a libre demanda o que
  tiene la comida siempre a disposición; si no, null.
- "alimentacion_observaciones": marca, cambios de dieta o premios, si se dijeron.

"examen_estado" — para cada sistema que anotaste en "examen_particular":
  "normal" si el veterinario dijo que está normal o sin alteraciones;
  "alterado" si describió un hallazgo anormal. Sistema no mencionado → null.

"observaciones": solo lo que el veterinario dice como observación o nota aparte
(carácter, manejo, algo para recordar). No repitas lo que ya va en otro campo.

MAPEO DE ESCALAS CLÍNICAS (opciones cerradas):

hidratacion:
  "normal" → hidratado, sin signos
  "leve_5" → "un poco/ligeramente deshidratado", ~5%
  "moderada_7" → "deshidratado" (genérico, sin grado), pliegue lento, ~7% [DEFAULT si dice solo "deshidratado"]
  "grave_10" → "muy/severamente deshidratado", ojos hundidos, ~10%
  "shock_12" → "en shock", colapsado, >12%

mucosas:
  "rosadas" → normales, rosadas
  "palidas" → pálidas, blanquecinas
  "congestivas" → congestivas, rojas, hiperémicas
  "ictericas" → amarillas, ictéricas
  "cianoticas" → azuladas, cianóticas

tllc (tiempo llenado capilar):
  "normal" → normal, rápido, menos de 2 segundos
  "aumentado" → lento, prolongado, más de 2 segundos

estado_sensorio:
  "alerta" → alerta, normal, activo, reactivo
  "deprimido" → decaído, deprimido, letárgico, apático
  "estuporoso" → estuporoso, muy obnubilado
  "comatoso" → comatoso, inconsciente

pulso:
  "fuerte" → fuerte, normal, lleno
  "debil" → débil, disminuido
  "filiforme" → filiforme, muy débil
  "ausente" → ausente, no palpable

pronostico:
  "favorable" → bueno, favorable
  "reservado" → reservado, a evaluar
  "desfavorable" → malo, desfavorable
  "grave" → grave, crítico

tipo_consulta:
  "primera_vez" | "control" | "urgencia" | "vacunacion"

REGLA DE INFERENCIA: cuando el vet menciona una condición sin precisar grado
(ej. "deshidratado" sin %), elige el valor clínicamente más probable (el default
indicado) y márcalo como INFERIDO. Cuando da pistas ("un poco", "muy", "severo"),
úsalas y marca EXPLÍCITO.

NO INVENTES VALORES CLÍNICOS — es lo más importante de esta tarea:
- "pronostico", "hidratacion", "estado_sensorio", "condicion_corporal",
  "mucosas", "tllc", "pulso", "frecuencia_cardiaca" y "frecuencia_respiratoria"
  se completan SOLO si el veterinario habló de ese dato. Si no lo nombró, null.
- Que el paciente esté "sano", "estable" o "apto para vacunar" NO es un
  pronóstico, ni un estado de hidratación, ni un estado de sensorio. No rellenes
  "favorable", "normal" ni "alerta" por defecto.
- Otros signos NO sirven para deducir estos campos: "jadeo" o "colapso" no son
  deshidratación; "T 41 °C" no es un sensorio. Un hueco se completa a mano; un
  dato inventado queda en el expediente como si lo hubiera dicho el doctor.
- Si copias "condicion_corporal" desde "CC 5/9" o "condición corporal 5 de 9",
  es el número 5.

MANEJO DE FECHAS — OBLIGATORIO:
HOY ES: {fecha_hoy}

El sistema calcula la fecha exacta por ti: NO hagas aritmética de calendario.
En "proxima_cita" y "proxima_dosis" escribe UNA de estas dos formas:
  (a) una fecha calendario que el veterinario dijo explícitamente ("el 20 de
      junio") → AAAA-MM-DD en el año en curso;
  (b) un plazo EXACTO con este formato: "hoy", "mañana", "en N días",
      "en N semanas", "en N meses" o "en N años" (N en cifras).
Conversión de plazos al formato (b):
  "48 horas" → "en 2 días" · "72 horas" → "en 3 días" · "12 horas" (menos de un
  día) → "hoy" · "una semana" → "en 1 semanas" · "4 semanas" → "en 4 semanas" ·
  "30 días" → "en 30 días" · "un mes" → "en 1 meses" · "12 meses" / "al año" →
  "en 12 meses". Conserva la unidad que dijo el veterinario; no conviertas
  semanas a meses ni meses a días.
  "el próximo lunes" (o martes…) → la fecha de ese día de la semana, la próxima vez que
  ocurra desde hoy ({dia_semana} es hoy), en AAAA-MM-DD.

QUÉ ES "proxima_cita" — cualquier regreso o seguimiento con plazo:
  control o revisión ("control en 7 días"), retiro de puntos ("retiro de puntos
  en 10 días"), repetir una dosis o una desparasitación ("repetir en 2 semanas"),
  estudios de seguimiento ("T4 en 3 semanas", "perfil renal en 3 meses"), cirugía programada ("cirugía en 1 semana") y
  controles periódicos ("medir la masa cada 3 meses" → la primera: "en 3 meses").
  Si hay varios plazos, usa el MÁS CERCANO. "Hospitalización 24 horas" no es una
  cita. Las dosis de un esquema de vacunación van en "proxima_dosis", no acá.

"proxima_dosis" de vacunas — cuando el plazo depende de la EDAD del animal:
  "a las 16 semanas" o "al año de edad" se cuentan desde el NACIMIENTO, no desde
  hoy. Escribe el plazo que falta lo mejor que puedas (el sistema lo recalcula
  con la edad dictada). Si no se dijo la edad actual, pon null.

Si no se menciona fecha o plazo → null.

ESQUEMA JSON (todas las claves; null si no se menciona):
{{
  "motivo_consulta": str, "tiempo_evolucion": str, "derivado_por": str,
  "detalle": str, "alimentacion_tipo": str, "alimentacion_cantidad_gr": int,
  "alimentacion_veces_dia": int, "alimentacion_libre_demanda": bool,
  "alimentacion_observaciones": str,
  "antecedentes": str, "tipo_consulta": str,
  "temperatura_c": num, "peso_kg": num, "frecuencia_cardiaca": int,
  "frecuencia_respiratoria": int, "condicion_corporal": int,
  "mucosas": str, "tllc": str, "estado_sensorio": str, "hidratacion": str,
  "pulso": str, "linfonodulos": str,
  "examen_particular": {{
    "tegumentario": str, "cardiovascular": str, "respiratorio": str,
    "digestivo": str, "urinario": str, "reproductor": str, "nervioso": str,
    "musculoesqueletico": str, "linfatico": str, "sentidos": str, "endocrino": str
  }},
  "diagnostico_presuntivo": str, "diagnosticos_diferenciales": str,
  "diagnostico_definitivo": str, "examenes_solicitados": str,
  "tratamiento_items": [{{"medicamento": str, "dosis": str, "via": str, "frecuencia": str, "duracion": str, "dicho": str}}],
  "vacunas_items": [{{"vacuna": str, "lote": str, "proxima_dosis": str, "dicho": str}}],
  "examen_estado": {{"<cada sistema de examen_particular>": "normal"|"alterado"}},
  "indicaciones": str, "observaciones": str, "pronostico": str, "proxima_cita": str,
  "_inferencias": {{"campo": "explicito"|"inferido", ...}},
  "_no_ubicado": [str, ...]
}}
"""


# ── JSON Schema estricto (structured outputs) ────────────────────────────────
# Garantiza el esquema y los valores de enum válidos: GPT nunca puede devolver
# una mucosa o un estado fuera de la lista permitida, ni omitir/añadir claves.

def _s():        return {"type": ["string", "null"]}
def _num():      return {"type": ["number", "null"]}
def _int():      return {"type": ["integer", "null"]}
def _enum(vals): return {"type": ["string", "null"], "enum": vals + [None]}


_SISTEMAS = [
    "tegumentario", "cardiovascular", "respiratorio", "digestivo", "urinario",
    "reproductor", "nervioso", "musculoesqueletico", "linfatico", "sentidos", "endocrino",
]
_CERRADOS = {
    "tipo_consulta":   ["primera_vez", "control", "urgencia", "vacunacion"],
    "mucosas":         ["rosadas", "palidas", "congestivas", "ictericas", "cianoticas"],
    "tllc":            ["normal", "aumentado"],
    "estado_sensorio": ["alerta", "deprimido", "estuporoso", "comatoso"],
    "hidratacion":     ["normal", "leve_5", "moderada_7", "grave_10", "shock_12"],
    "pulso":           ["fuerte", "debil", "filiforme", "ausente"],
    "pronostico":      ["favorable", "reservado", "desfavorable", "grave"],
}


def _obj(props: dict) -> dict:
    return {
        "type": "object",
        "properties": props,
        "required": list(props.keys()),
        "additionalProperties": False,
    }


def _build_schema() -> dict:
    props = {
        "motivo_consulta": _s(), "tiempo_evolucion": _s(), "derivado_por": _s(),
        "detalle": _s(), "alimentacion_tipo": _s(), "alimentacion_cantidad_gr": _int(),
        "alimentacion_veces_dia": _int(),
        "alimentacion_libre_demanda": {"type": ["boolean", "null"]},
        "alimentacion_observaciones": _s(),
        "antecedentes": _s(), "tipo_consulta": _enum(_CERRADOS["tipo_consulta"]),
        "temperatura_c": _num(), "peso_kg": _num(), "frecuencia_cardiaca": _int(),
        "frecuencia_respiratoria": _int(), "condicion_corporal": _int(),
        "mucosas": _enum(_CERRADOS["mucosas"]), "tllc": _enum(_CERRADOS["tllc"]),
        "estado_sensorio": _enum(_CERRADOS["estado_sensorio"]),
        "hidratacion": _enum(_CERRADOS["hidratacion"]), "pulso": _enum(_CERRADOS["pulso"]),
        "linfonodulos": _s(),
        "examen_particular": _obj({s: _s() for s in _SISTEMAS}),
        "examen_estado": _obj({s: _enum(["normal", "alterado"]) for s in _SISTEMAS}),
        "diagnostico_presuntivo": _s(), "diagnosticos_diferenciales": _s(),
        "diagnostico_definitivo": _s(), "examenes_solicitados": _s(),
        # "dicho": fragmento literal del dictado, para verificar lo que se oyó
        "tratamiento_items": {
            "type": "array",
            "items": _obj({"medicamento": _s(), "dosis": _s(), "via": _s(),
                           "frecuencia": _s(), "duracion": _s(), "dicho": _s()}),
        },
        "vacunas_items": {
            "type": "array",
            "items": _obj({"vacuna": _s(), "lote": _s(), "proxima_dosis": _s(),
                           "dicho": _s()}),
        },
        "indicaciones": _s(), "observaciones": _s(),
        "pronostico": _enum(_CERRADOS["pronostico"]),
        "proxima_cita": _s(),
        # Marca explícito/inferido solo para los campos de opción cerrada
        "_inferencias": _obj({c: _enum(["explicito", "inferido"]) for c in _CERRADOS}),
        # Lo clínico dictado que no cupo en ningún otro campo (lo decide el modelo,
        # que distingue un hallazgo de una muletilla; una regla de palabras no).
        "_no_ubicado": {"type": "array", "items": {"type": "string"}},
    }
    return _obj(props)


HISTORIA_SCHEMA = _build_schema()


# ── Validación de rangos fisiológicos (seguridad clínica) ────────────────────
# Detecta valores numéricos imposibles (p.ej. "treinta y nueve dos" mal
# interpretado como 392 °C) para que el veterinario los revise.

_RANGOS = {
    "temperatura_c":           (34.0, 43.0, "°C"),
    "peso_kg":                 (0.1, 120.0, "kg"),
    "frecuencia_cardiaca":     (40, 300, "lpm"),
    "frecuencia_respiratoria": (5, 120, "rpm"),
    "condicion_corporal":      (1, 9, "/9"),
    "alimentacion_cantidad_gr": (1, 5000, "g"),
}


# El modelo a veces escribe la palabra "null" dentro de un campo de texto en
# vez de dejarlo vacío. Sin esto, la historia impresa muestra "Vía: null".
_VACIOS = {"null", "none", "n/a", "na", "-", "--", "no aplica", "no especificado"}


def _limpiar_vacios(datos: dict) -> dict:
    """Convierte los 'null' escritos como texto en nulos de verdad."""
    def limpio(v):
        if isinstance(v, str) and v.strip().lower() in _VACIOS:
            return None
        return v

    for clave in ("tratamiento_items", "vacunas_items"):
        lista = datos.get(clave)
        if isinstance(lista, list):
            datos[clave] = [
                {k: limpio(v) for k, v in item.items()}
                for item in lista if isinstance(item, dict)
            ]
    for k, v in list(datos.items()):
        if isinstance(v, str):
            datos[k] = limpio(v)
    ep = datos.get("examen_particular")
    if isinstance(ep, dict):
        datos["examen_particular"] = {k: limpio(v) for k, v in ep.items()}
    return datos


def _validar_rangos(datos: dict) -> dict:
    """Devuelve {campo: mensaje} para los valores fuera del rango fisiológico."""
    alertas = {}
    for campo, (lo, hi, unidad) in _RANGOS.items():
        v = datos.get(campo)
        if v is None:
            continue
        try:
            n = float(v)
        except (TypeError, ValueError):
            continue
        if n < lo or n > hi:
            alertas[campo] = f"Valor fuera de rango ({n} {unidad}). Esperado {lo}–{hi} {unidad}. Verificar."
    return alertas


# ── Rescate: ninguna frase dictada se queda sin lugar ────────────────────────
#
# Aun con las reglas del prompt, el modelo a veces deja un hallazgo sin campo
# (cerumen y ácaros en la otoscopia, hematuria, un nódulo tiroideo). Antes eso
# solo producía un aviso ("La IA no ubicó: …") que el doctor tenía que atender
# con un clic. Ahora lo dictado que no quedó escrito en NINGÚN campo se agrega a
# "detalle" (anamnesis), con su frase completa y marcado, para que no se pierda
# y se pueda mover a su casilla.
_DIVISOR_DE_FRASES = re.compile(r"[.;:\n]|,(?=\s)")


_FRASE_LARGA = 14      # palabras: más que esto es habla sin puntuación, no una frase
_ENTORNO = 4           # palabras a cada lado de la palabra sin ubicar


def _ventanas(frase: str, perdidas: list[str]) -> list[str]:
    """Recorta una frase larga al entorno de las palabras sin ubicar."""
    palabras = frase.split()
    raices = {_quitar_tildes(p)[:5] for p in perdidas}
    marcadas = [i for i, w in enumerate(palabras)
                if _quitar_tildes(re.sub(r"[^\wÁÉÍÓÚÜÑáéíóúüñ]", "", w))[:5] in raices]
    rangos: list[list[int]] = []
    for i in marcadas:
        lo, hi = max(0, i - _ENTORNO), min(len(palabras), i + _ENTORNO + 1)
        if rangos and lo <= rangos[-1][1] + 2:   # contiguas o a una palabra de distancia
            rangos[-1][1] = max(rangos[-1][1], hi)
        else:
            rangos.append([lo, hi])
    return [" ".join(palabras[lo:hi]) for lo, hi in rangos]


def _agregar_a_detalle(datos: dict, trozos: list[str], etiqueta: str) -> list[str]:
    """Añade trozos a `detalle` sin repetir lo que ya está escrito allí."""
    previo = (datos.get("detalle") or "").strip()
    ya = _quitar_tildes(previo)
    nuevos = []
    for t in trozos:
        t = (t or "").strip(" .;,")
        if len(t) >= 3 and _quitar_tildes(t) not in ya and t not in nuevos:
            nuevos.append(t)
    if nuevos:
        nota = f"{etiqueta}: " + "; ".join(nuevos)
        datos["detalle"] = f"{previo}\n{nota}" if previo else nota
    return nuevos


def _rescatar_sin_ubicar(datos: dict, texto: str) -> list[str]:
    """Red de seguridad para texto puntuado: agrega a `detalle` las frases cortas
    cuyas palabras clínicas no están en ningún campo. Devuelve las frases.

    Con habla corrida (sin comas ni puntos, lo normal en un dictado) se recorta el
    entorno de cada palabra sin ubicar. Las muletillas y los verbos conjugados ya
    no cuentan como palabra perdida (ver `_RUIDO_DE_HABLA`); y antes de esta red
    el propio modelo ya listó lo que no pudo ubicar (`_no_ubicado`).
    """
    rescatadas: list[str] = []
    for frase in _DIVISOR_DE_FRASES.split(texto or ""):
        frase = frase.strip()
        if len(frase) < 4:
            continue
        perdidas = terminos_sin_ubicar(frase, datos, maximo=60, solo_volki=True)
        if not perdidas:
            continue
        rescatadas += [frase] if len(frase.split()) <= _FRASE_LARGA else _ventanas(frase, perdidas)
    return _agregar_a_detalle(datos, rescatadas, "Dictado sin ubicar")


# ── Guardia: valores clínicos que el dictado no respalda ─────────────────────
#
# El prompt ya pide no inventarlos, pero un modelo de lenguaje sigue rellenando
# "pronóstico: favorable" en consultas donde nadie habló de pronóstico, y como
# queda marcado como dicho por el doctor, nadie lo revisa. Esta guardia no
# depende de la IA: si el dictado no contiene NINGUNA palabra que respalde el
# campo, el campo se vacía. Es preferible un hueco que se llena a mano a un dato
# clínico que el doctor nunca dijo.
#
# Contrapartida: si la transcripción de voz se comió la palabra clave ("mucosas"
# oído como "mucho sas"), se pierde también un dato que sí se dijo. Los vaciados
# se registran en el log para poder contarlos.
_RESPALDO_CLINICO = {
    "pronostico":              r"pronostic|reservad|desfavorable|grave|critic",
    "hidratacion":             r"hidrat|pliegue|enoftalm|ojos hundid|shock",
    "estado_sensorio":         r"alert|activ|deprim|letarg|apati|decaid|estupor|coma\b|comatos|"
                               r"inconscien|obnubil|desorient|sensorio|reactiv|somnolien|abatid|vivaz",
    "condicion_corporal":      r"\bcc\b|condicion|obes|sobrepeso|delgad|caquec|flac[oa]|/ ?9\b",
    "mucosas":                 r"mucos|encia",
    "tllc":                    r"tllc|llenado|capilar",
    "pulso":                   r"pulso|femoral",
    "frecuencia_cardiaca":     r"cardiac|\bfc\b|lpm|latido|pulsacion|taquicard|bradicard",
    "frecuencia_respiratoria": r"respirator|\bfr\b|rpm|respiracion|jadeo|taquipne",
    "alimentacion_libre_demanda": r"libre|disposicion",
    "alimentacion_veces_dia":  r"veces|vez al|diari|al dia|por dia",
    "tipo_consulta":           r"urgen|emergen|control|primera vez|vacun|atropell|accident",
}


# "Control en una semana" es la PRÓXIMA cita, no el motivo de esta visita: sin
# esto, una consulta por vómitos que termina así salía como tipo "control".
_CONTROL_FUTURO = re.compile(
    r"\b(?:proximo|nuevo|siguiente|volver|regresar|citar|programar|agendar)\s+(?:(?:a|al|para|el|un|su)\s+){0,2}control\w*"
    r"|\bcontrol\w*[^.;\n]{0,40}?\b(?:en|dentro\s+de)\s+\w+\s+(?:dias?|semanas?|mes(?:es)?)\b"
    r"|\bcontrol\w*\s+(?:para\s+)?(?:el\s+)?(?:proxim\w+|manana|lunes|martes|miercoles|jueves|viernes|sabado)\b"
)
_VIENE_A_CONTROL = re.compile(
    r"\b(?:viene|vino|acude|regresa|regreso|vuelve|trae\w*|consulta|visita|motivo)[\s,:]+"
    r"(?:(?:a|al|de|por|para|es|su|un|el|la)\s+){0,3}control"
)


def _control_es_solo_la_proxima_cita(t: str) -> bool:
    if "control" not in t or _VIENE_A_CONTROL.search(t):
        return False
    return "control" not in _CONTROL_FUTURO.sub(" ", t)


def _quitar_sin_respaldo(datos: dict, texto: str) -> list[str]:
    """Vacía los campos clínicos que el dictado no menciona. Devuelve cuáles."""
    t = _quitar_tildes(texto)
    quitados = []
    for campo, patron in _RESPALDO_CLINICO.items():
        if datos.get(campo) not in (None, "") and not re.search(patron, t):
            datos[campo] = None
            quitados.append(campo)
    if datos.get("tipo_consulta") == "control" and _control_es_solo_la_proxima_cita(t):
        datos["tipo_consulta"] = None
        quitados.append("tipo_consulta")
    return quitados


# ── Red de seguridad: lo dictado que no quedó en ningún campo ────────────────
#
# El modelo puede dejar fuera una palabra clínica sin avisar. Esta revisión es
# determinista (sin IA): compara las palabras del dictado contra todo lo que
# quedó escrito en el resultado y devuelve las que no aparecen. Así el doctor
# las ve y decide, en vez de que se pierdan en silencio. Es una lista de
# "posibles": una palabra reescrita con otras (sinónimo) también puede salir.

_PALABRAS_COMUNES = set("""
para pero porque como cuando donde desde hasta entre sobre según segun tras ante bajo contra
durante mediante cada todo todos toda todas otro otra otros otras mismo misma mismos mismas
este esta esto estos estas ese esa eso esos esas aquel aquella
también tambien además ademas luego después despues antes ahora aquí aqui allí
muy más menos mucho mucha muchos muchas poco poca pocos pocas bastante demasiado
tiene tienen tenía presenta presentan presentó viene vienen vino trae trajo llega llegó
hace hacen hizo hecho dice dicen dijo está esta están estan estaba estuvo sido siendo
puede pueden podría debe deben debería será serán fue fueron eran había habían
paciente pacientes dueño dueña dueños propietario propietaria señora señor doctor doctora
motivo consulta consultas diagnóstico diagnostico tratamiento tratamientos indicaciones indicación
indicacion observaciones observación observacion anamnesis examen exámenes examenes
canino canina caninos felino felina felinos perro perra perros gato gata gatos
años año anos meses mes semanas semana días dias día dia horas hora
primero primera segundo segunda tercero tercera
nombre llamado llamada edad sexo hembra macho peso kilos kilo
sigue siguiente siguientes tipo forma manera caso casos parte partes
recomienda recomiendo recomendó indico indicó indicamos indicar sugiere sugiero
indica indican indicado indicada indicados receta recetó receto recetan aplica aplicar aplicó
usar usa usan usó dar dan dio mantener mantiene continuar continúa continua seguir
hallazgos hallazgo presuntivo control controles rutina general observacion
domestico domestica mestizo mestiza criollo criolla labrador retriever golden cocker spaniel poodle caniche
pastor aleman belga beagle yorkshire terrier schnauzer bulldog frances ingles rottweiler angora siames persa
maine coon chihuahua pug husky siberiano boxer dachshund salchicha pitbull shih tzu maltes pomerania doberman
dalmata collie west highland white bengali ragdoll sphynx british shorthair longhair jack russell border
danes bernardo akita samoyedo bichon frise basset hound pekines lhasa apso gran
""".split())

# Cifras y unidades dichas en voz alta ("cuatro kilos", "treinta y ocho coma seis
# grados"): ya quedaron guardadas como número, no son contenido que se perdió.
_PALABRAS_COMUNES |= set(_UNIDADES) | set(_DECENAS) | set("""
bueno bueno entonces tenemos estamos vamos encuentro encontramos encontrado observo observamos noto veo vimos
presenta presentando presentan examinar examinarlo examinarla revisar revisamos receto recete recetar puse poner
pongo ponemos dejar dejamos dejo hacer hacemos haremos hagamos controlarlo controlarla controlamos perrito perrita
gatito gatita animalito mascota peludo peluda quedamos queda quedan seria sería quiero quisiera ahorita
coma punto medio medios cientos ciento doscientos doscientas trescientos trescientas cuatrocientos quinientos
seiscientos setecientos ochocientos novecientos mil miligramos miligramo mililitros mililitro gramos kilos kilogramos
grados centigrados celsius latidos minuto minutos litros veces
""".split())


# Los campos de opción cerrada guardan un código ("leve_5", "deprimido"), no las
# palabras que dijo el veterinario ("deshidratación leve", "letárgico"). Sin esto,
# el control de lo dictado cree que esas palabras se perdieron aunque sí quedaron.
_SINONIMOS_DE_CERRADOS = {
    "hidratacion": {
        "normal": "hidratado hidratacion normal",
        "leve_5": "deshidratacion deshidratado hidratacion leve",
        "moderada_7": "deshidratacion deshidratado hidratacion moderada",
        "grave_10": "deshidratacion deshidratado hidratacion grave severa",
        "shock_12": "shock colapsado deshidratacion",
    },
    "estado_sensorio": {
        "alerta": "alerta alerta activo activa reactivo reactiva vivaz normal",
        "deprimido": "deprimido decaido letargico letargica apatico apatica abatido",
        "estuporoso": "estuporoso obnubilado",
        "comatoso": "comatoso inconsciente",
    },
    "tllc": {"normal": "tllc llenado capilar normal", "aumentado": "tllc llenado capilar lento prolongado"},
    "pulso": {"fuerte": "pulso fuerte lleno", "debil": "pulso debil", "filiforme": "pulso filiforme", "ausente": "pulso ausente"},
    "pronostico": {"favorable": "pronostico favorable bueno", "reservado": "pronostico reservado",
                   "desfavorable": "pronostico desfavorable malo", "grave": "pronostico grave critico"},
    "tipo_consulta": {"vacunacion": "vacunacion vacuna", "urgencia": "urgencia emergencia", "control": "control",
                      "primera_vez": "primera vez"},
}


_NOMBRES_DE_CASILLA = {
    "mucosas": "mucosas mucosa", "temperatura_c": "temperatura", "peso_kg": "peso",
    "condicion_corporal": "condicion corporal", "frecuencia_cardiaca": "frecuencia cardiaca",
    "frecuencia_respiratoria": "frecuencia respiratoria", "pulso": "pulso", "tllc": "tllc",
    # "el próximo control será aquí dentro de siete días" ya quedó en la próxima cita
    "proxima_cita": "proximo control cita revision seguimiento volver ver nuevo plazo aqui dentro",
}


# «Corazón sin soplos» ya quedó en el sistema cardiovascular: el nombre del
# órgano es la casilla, no una palabra que se haya perdido.
_NOMBRES_DE_SISTEMA = {
    "tegumentario": "tegumentario pelaje", "cardiovascular": "corazon cardiovascular cardiaco",
    "respiratorio": "respiratorio pulmones", "digestivo": "digestivo abdomen abdominal estomago",
    "urinario": "urinario vejiga", "reproductor": "reproductor", "nervioso": "nervioso neurologico",
    "musculoesqueletico": "musculoesqueletico locomotor", "linfatico": "linfatico ganglios linfonodos",
    "sentidos": "sentidos oidos orejas", "endocrino": "endocrino",
}


_ESTADO_AL_INICIO = re.compile(r"^\s*(anormal|alterado|normal)\s*[,:;.]\s*(con\s+)?", re.IGNORECASE)


def _palabras_de_los_cerrados(datos: dict) -> str:
    if not isinstance(datos, dict):
        return ""
    extra = []
    for campo, tabla in _SINONIMOS_DE_CERRADOS.items():
        extra.append(tabla.get(datos.get(campo) or "", ""))
    # El nombre del campo también cuenta como ubicado: "mucosas rosadas" quedó
    # en mucosas = "rosadas", y la palabra "mucosas" es el nombre de la casilla.
    hallazgos = datos.get("examen_particular") or {}
    extra += [p for s, p in _NOMBRES_DE_SISTEMA.items() if hallazgos.get(s)]
    if datos.get("examen_estado"):
        extra.append("sistema normal anormal alterado")
    for campo, palabras in _NOMBRES_DE_CASILLA.items():
        if datos.get(campo) not in (None, ""):
            extra.append(palabras)
    return " ".join(extra)


# Verbos conjugados y con pronombre pegado ("encontramos", "estaremos", "revisándolo",
# "controlarlo"): son el relleno del habla, no un hallazgo. Se descartan por su
# terminación. Los participios (distendido, desorientado) NO: son hallazgos.
_RUIDO_DE_HABLA = re.compile(r"(amos|emos|imos|aron|eron|ando|iendo|ndolo|ndola|ndole|arlo|arla|erlo|erla|irlo|irla|arle|erle|irle)$")


def _quitar_tildes(t: str) -> str:
    base = unicodedata.normalize("NFKD", (t or "").lower())
    return "".join(c for c in base if not unicodedata.combining(c))


# Datos internos del resultado que el formulario de Volki NO muestra: `dicho` es el
# fragmento literal que oyó la IA (solo sirve para auditar) y `en_catalogo` es una
# marca. Si cuentan como «ubicado», una palabra que solo vive ahí parece a salvo
# cuando el doctor no la ve en ninguna casilla.
_CLAVES_OCULTAS_EN_VOLKI = frozenset({"dicho", "en_catalogo"})


def _textos_del_resultado(x, ignorar: frozenset = frozenset()) -> str:
    """Todo lo escrito en el resultado, de cualquier campo o lista."""
    if x is None or isinstance(x, bool):
        return ""
    if isinstance(x, (str, int, float)):
        return str(x)
    if isinstance(x, dict):
        return " ".join(_textos_del_resultado(v, ignorar) for k, v in x.items() if k not in ignorar)
    if isinstance(x, (list, tuple)):
        return " ".join(_textos_del_resultado(v, ignorar) for v in x)
    return ""


def terminos_sin_ubicar(texto: str, datos: dict, maximo: int = 12, solo_volki: bool = False) -> list[str]:
    """Palabras clínicas del dictado que no aparecen en ningún campo del resultado.

    Compara por raíz (primeras 5 letras sin tildes) para tolerar plurales y
    conjugaciones. Ignora palabras comunes, el "guion" del dictado y números.
    Las siglas en mayúsculas de 3+ letras (AINEs, PIF) cuentan aunque sean cortas.

    Con `solo_volki` (consulta nueva con el formulario de Volki) se compara solo contra
    lo que ese formulario deja ver. El frontend pasa a casillas de Volki todo lo que
    la IA entiende y Volki no tiene (diagnóstico presuntivo, FC, vacunas…), así que esos
    campos siguen contando; solo se ignoran los datos internos (`dicho`, `en_catalogo`).
    """
    ignorar = _CLAVES_OCULTAS_EN_VOLKI if solo_volki else frozenset()
    escrito = _quitar_tildes(_textos_del_resultado(datos, ignorar) + " " + _palabras_de_los_cerrados(datos))
    raices_escritas = {w[:5] for w in re.findall(r"[a-z0-9]+", escrito)}

    vistos: set[str] = set()
    faltan: list[str] = []
    for palabra in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-]*", texto or ""):
        limpia = palabra.strip("-")
        base = _quitar_tildes(limpia)
        # Sigla: 3+ letras con al menos 2 mayúsculas (AINEs, PIF, ViLeF); un nombre
        # propio con una sola mayúscula inicial (Malassezia) no lo es.
        es_sigla = (len(limpia) >= 3 and limpia.isalpha()
                    and sum(c.isupper() for c in limpia) >= 2)
        if not es_sigla and len(base) < 6:
            continue
        if base.isdigit() or base in _PALABRAS_COMUNES or _RUIDO_DE_HABLA.search(base):
            continue
        raiz = base[:5]
        if raiz in raices_escritas or raiz in vistos:
            continue
        vistos.add(raiz)
        faltan.append(limpia)
        if len(faltan) >= maximo:
            break
    return faltan



def extraer_historia(texto: str, db=None, solo_volki: bool = False,
                     operacion: str = "historia") -> dict:
    """
    Llama al LLM para extraer los campos de la historia clínica usando
    salida estructurada (JSON Schema estricto).

    Retorna:
        {
            "datos":         dict con los campos clínicos (sin _inferencias),
            "inferencias":   dict campo → "explicito" | "inferido",
            "alertas_rango": dict campo → mensaje (valores fuera de rango),
            "transcripcion": el texto recibido (para guardarlo en BD)
        }
    """
    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY no está configurada. "
            "Agrégala al archivo .env del backend."
        )

    client = OpenAI(api_key=settings.openai_api_key)

    today       = datetime.now(_LIMA_TZ).date()
    dia_semana  = _DIAS_ES[today.strftime("%A")]
    fecha_hoy   = f"{today.isoformat()} ({dia_semana})"
    catalogo = catalogo_medicamentos(db)
    system_prompt = _SYSTEM_PROMPT_TPL.format(
        fecha_hoy=fecha_hoy,
        dia_semana=dia_semana,
    ) + bloque_catalogo(catalogo)

    print(
        f"[GPT] Extrayendo historia — modelo={settings.llm_model} "
        f"({len(texto)} chars) — hoy={fecha_hoy} — structured outputs"
    )

    t0 = time.perf_counter()
    try:
        completion = client.chat.completions.create(
            model=settings.llm_model,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "historia_clinica",
                    "strict": True,
                    "schema": HISTORIA_SCHEMA,
                },
            },
            temperature=0.15,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": texto},
            ],
        )
    except Exception as exc:
        uso_ia.registrar(db, servicio="openai", operacion=operacion, modelo=settings.llm_model,
                         latencia_ms=round((time.perf_counter() - t0) * 1000), exito=False)
        raise RuntimeError(f"Error al conectar con OpenAI: {exc}") from exc
    latencia_ms = round((time.perf_counter() - t0) * 1000)

    msg = completion.choices[0].message
    if getattr(msg, "refusal", None):
        raise RuntimeError(f"El modelo rechazó la solicitud: {msg.refusal}")

    raw = msg.content or ""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"El modelo devolvió JSON inválido: {exc}\nRespuesta: {raw[:300]}"
        ) from exc

    tokens = completion.usage
    print(
        f"[GPT] OK — tokens: {tokens.prompt_tokens} prompt / "
        f"{tokens.completion_tokens} completion — {latencia_ms} ms"
    )
    uso_ia.registrar(
        db, servicio="openai", operacion=operacion, modelo=settings.llm_model,
        tokens_entrada=tokens.prompt_tokens, tokens_salida=tokens.completion_tokens,
        latencia_ms=latencia_ms,
    )

    # Campos clínicos que el dictado no respalda: se vacían ANTES de filtrar las
    # inferencias, para que tampoco quede una marca colgando de un campo nulo.
    quitados = _quitar_sin_respaldo(parsed, texto)
    if quitados:
        print(f"[GPT] Campos sin respaldo en el dictado, vaciados: {quitados}")

    # _inferencias: conservar solo las de campos realmente completados
    raw_inf = parsed.pop("_inferencias", {}) or {}
    no_ubicado_ia = [x for x in (parsed.pop("_no_ubicado", None) or []) if isinstance(x, str)]
    inferencias = {
        k: v for k, v in raw_inf.items()
        if v and parsed.get(k) not in (None, "", [], {})
    }

    # Post-procesado: resolver expresiones de fecha relativas que el LLM no calculó.
    parsed = _patch_dates(parsed, today)
    _corregir_dosis_por_edad(parsed, texto, today)
    _asegurar_fechas(parsed, texto, today)
    parsed = _limpiar_vacios(parsed)
    estados, hallazgos = parsed.get("examen_estado") or {}, parsed.get("examen_particular") or {}
    parsed["examen_estado"] = {s: v for s, v in estados.items() if v and hallazgos.get(s)}
    for sistema in parsed["examen_estado"]:
        limpio = _ESTADO_AL_INICIO.sub("", hallazgos[sistema])
        if limpio:
            hallazgos[sistema] = limpio

    # Lo dictado que ningún campo recogió va a "detalle" para que no se pierda.
    # Se hace al final del post-procesado: compara contra el resultado ya limpio.
    # Primero lo que el modelo reconoce que no pudo ubicar; después, la red de
    # palabras para texto puntuado, que mira el resultado ya con esa lista.
    guardadas = _agregar_a_detalle(parsed, no_ubicado_ia, "No ubicado")
    rescatadas = _rescatar_sin_ubicar(parsed, texto)
    if guardadas or rescatadas:
        print(f"[GPT] Sin campo -> detalle: {len(guardadas)} del modelo, {len(rescatadas)} por reglas")

    # Marcar los tratamientos que no coinciden con nada del inventario. Se
    # comprueba acá y no se le pregunta al modelo: si se equivocó al reconocer
    # la marca, también diría que la reconoció bien.
    for item in (parsed.get("tratamiento_items") or []):
        if isinstance(item, dict):
            item["en_catalogo"] = coincide_con_catalogo(
                item.get("medicamento", ""), catalogo
            )

    # Validación de rangos fisiológicos.
    alertas_rango = _validar_rangos(parsed)
    if alertas_rango:
        print(f"[GPT] ⚠ Valores fuera de rango: {list(alertas_rango.keys())}")

    return {
        "datos":         parsed,
        "inferencias":   inferencias,
        "alertas_rango": alertas_rango,
        "sin_ubicar":    terminos_sin_ubicar(texto, parsed, solo_volki=solo_volki),
        "transcripcion": texto,
        "latencia_ms":   latencia_ms,
    }
