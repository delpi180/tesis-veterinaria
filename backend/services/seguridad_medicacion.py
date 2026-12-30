"""Revisión automática de lo que se va a recetar, antes de guardarlo.

Son reglas escritas en código, no una pregunta a la IA: una alerta de seguridad
tiene que dar siempre la misma respuesta, poder probarse y seguir funcionando
aunque el servicio de IA esté caído.

Qué revisa
  1. Alergias anotadas en la ficha (por nombre o por familia del medicamento).
  2. Dos antiinflamatorios (AINE) a la vez, o un AINE junto con un corticoide.
  3. AINE en un paciente con enfermedad renal, hepática o cardíaca anotada.
  4. Paracetamol en gatos.
  5. Un medicamento que el paciente ya está tomando.

Fuentes de 2 y 3: FDA, «Veterinary NSAIDs» y «What veterinarians should tell
clients about pain control». De 4: Merck Veterinary Manual, «Toxicoses from
human analgesics», y ASPCA.

Es un apoyo: avisa, NO bloquea. La decisión es del veterinario, y que no haya
alertas no significa que la combinación sea segura.
"""
import re
import unicodedata
from typing import Iterable

# Inicio de palabra → familia. Se busca por inicio para reconocer también marcas
# derivadas del principio activo ("Meloxivet" → meloxicam).
_FAMILIAS: dict[str, tuple[str, ...]] = {
    "penicilinas": ("amoxi", "ampicil", "penicil", "clavamox", "synulox"),
    "cefalosporinas": ("cefal", "cefov", "ceftri", "cefazo", "convenia"),
    "sulfas": ("sulfa", "trimetoprim"),
    "quinolonas": ("enroflox", "marboflox", "ciproflox", "baytril"),
    "AINE": ("melox", "carprof", "ketoprof", "firocox", "robenacox", "deracox",
             "tolfenam", "flunixin", "rimadyl", "previcox", "onsior", "metacam",
             "aspirin", "ibuprof", "diclofen", "naprox"),
    "corticoides": ("dexameta", "prednis", "hidrocort", "triamcin", "betameta"),
    "paracetamol": ("paracetam", "acetamin", "panadol", "tylenol"),
}
# Cómo puede estar escrita la alergia a una familia entera.
_ALERGIA_A_FAMILIA = {
    "penicilinas": r"penicilin|betalactam",
    "cefalosporinas": r"cefalospor|betalactam",
    "sulfas": r"\bsulfa",
    "quinolonas": r"quinolon",
    "AINE": r"\baines?\b|antiinflamator",
    "corticoides": r"cortic|cortison",
    "paracetamol": r"paracetam|acetamin",
}
_ORGANO_EN_RIESGO = re.compile(r"renal|rinon|hepati|higado|cardi")
_NO_ES_ALERGIA = re.compile(r"^\s*(no|ninguna|ninguno|niega|sin)\b")


def _plano(t: str | None) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _palabras(t: str | None) -> list[str]:
    return re.findall(r"[a-z]{4,}", _plano(t))


def familias(medicamento: str) -> set[str]:
    return {
        fam for p in _palabras(medicamento)
        for fam, raices in _FAMILIAS.items() if p.startswith(raices)
    }


def _principio(medicamento: str) -> str:
    """Primera palabra larga: 'Amoxicilina 500 mg x 20 TAB' → 'amoxicilina'."""
    return next(iter(_palabras(medicamento)), "")


def _alergia_que_coincide(alergias: str, med: str) -> bool:
    texto = _plano(alergias)
    if not texto or _NO_ES_ALERGIA.match(texto):
        return False
    principio = _principio(med)
    if principio and principio in _palabras(alergias):
        return True
    fams = familias(med)
    # "penicilina" cubre a toda su familia; "alergia a la amoxicilina" también
    # alcanza a la ampicilina, porque comparten el mismo anillo.
    return any(re.search(_ALERGIA_A_FAMILIA[f], texto) for f in fams) or bool(
        fams & familias(alergias)
    )


def revisar(
    medicamentos: Iterable[str],
    *,
    especie: str | None = None,
    alergias: str | None = None,
    condiciones: str | None = None,
    en_curso: Iterable[str] = (),
) -> list[dict]:
    """Devuelve las alertas, de la más grave a la menos grave."""
    nuevos = [m.strip() for m in medicamentos if m and m.strip()]
    actuales = [m.strip() for m in en_curso if m and m.strip()]
    alertas: list[dict] = []

    def avisar(nivel, tipo, med, mensaje):
        nueva = {"nivel": nivel, "tipo": tipo, "medicamento": med, "mensaje": mensaje}
        if nueva not in alertas:
            alertas.append(nueva)

    gato = _plano(especie).startswith(("fel", "gat"))
    for i, med in enumerate(nuevos):
        fams = familias(med)

        if _alergia_que_coincide(alergias or "", med):
            avisar("alta", "alergia", med,
                   f"{med}: la ficha tiene anotada una alergia ({(alergias or '').strip()}).")

        if gato and "paracetamol" in fams:
            avisar("alta", "especie", med, f"{med}: el paracetamol es tóxico para los gatos.")

        otros = [(o, False) for o in nuevos[:i]] + [(o, True) for o in actuales]
        for otro, ya_lo_toma in otros:
            donde = f"{otro}, que ya está tomando" if ya_lo_toma else otro
            if _principio(otro) == _principio(med):
                # Repetido dentro de la misma receta puede ser a propósito
                # (inyectable hoy y tabletas después): solo avisa si ya lo tomaba.
                if ya_lo_toma:
                    avisar("media", "duplicado", med, f"{med}: ya tiene este medicamento en curso.")
                continue
            f_otro = familias(otro)
            if "AINE" in fams and "AINE" in f_otro:
                avisar("alta", "interaccion", med,
                       f"{med} con {donde}: son dos antiinflamatorios (AINE); se usa uno solo a la vez.")
            elif ("AINE" in fams and "corticoides" in f_otro) or (
                  "corticoides" in fams and "AINE" in f_otro):
                avisar("alta", "interaccion", med,
                       f"{med} con {donde}: un AINE junto con un corticoide aumenta el riesgo de efectos adversos.")

        if "AINE" in fams and _ORGANO_EN_RIESGO.search(_plano(condiciones)):
            avisar("media", "condicion", med,
                   f"{med}: es un AINE y la ficha anota «{(condiciones or '').strip()}». Valorar el riesgo.")

    return sorted(alertas, key=lambda a: a["nivel"] != "alta")
