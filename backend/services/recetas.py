"""La receta que sale sola de la consulta.

Lo que el doctor indica en Rp./ se escribía dos veces: en la consulta y otra vez en
Recetas. Ahora al guardar la consulta queda también la receta, enlazada a ella.

Reglas:
- Solo la emite un veterinario (recepción puede llenar consultas, no recetar).
- Corregir la consulta corrige su receta, salvo que alguien la haya editado a mano
  en Recetas: ese cambio es una decisión y no se pisa.
"""
import re

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from core.tiempo import PERU_TZ, hoy_peru
from models import HistoriaClinica, Receta


def _duracion(item: dict) -> str | None:
    """El mismo texto que muestra la pantalla (textoDuracion en historiaClinica.ts)."""
    if item.get("cronico"):
        return "Tratamiento crónico"
    if item.get("duracion_valor"):
        return f"{item['duracion_valor']} {item.get('duracion_unidad') or 'días'}"
    if item.get("duracion_dias"):
        n = item["duracion_dias"]
        return f"{n} día{'s' if str(n) != '1' else ''}"
    return item.get("duracion") or None


def items_de(tratamiento_items) -> list[dict]:
    """Los medicamentos de la consulta con la forma que usa una receta."""
    salida = []
    for i in tratamiento_items or []:
        if not isinstance(i, dict) or not (i.get("medicamento") or "").strip():
            continue
        dosis, via = i.get("dosis") or None, i.get("via") or None
        if dosis and not via and (m := re.match(r"(.+?),\s*vía\s+(\S+)\s*$", dosis, re.I)):
            dosis, via = m[1], m[2]              # el dictado junta «media tableta, vía Oral»
        salida.append({
            "medicamento": i["medicamento"].strip(), "dosis": dosis,
            "via": via, "frecuencia": i.get("frecuencia") or None,
            "duracion": _duracion(i),
        })
    return salida


def contenido(h: HistoriaClinica) -> dict:
    momento = h.fecha or h.creado_en
    return {
        "fecha": momento.astimezone(PERU_TZ).date() if momento else hoy_peru(),
        "diagnostico": h.diagnostico_definitivo or h.diagnostico_presuntivo or h.motivo_consulta or None,
        "indicaciones": h.indicaciones or None,
        "items": items_de(h.tratamiento_items),
    }


def sincronizar_desde_historia(db: Session, h: HistoriaClinica, usuario, antes: dict | None = None) -> Receta | None:
    """Crea o actualiza la receta de esta consulta. No hace commit.

    `antes` es el `contenido()` de la consulta previo a editarla: si la receta todavía
    es igual a eso, nadie la tocó a mano y se puede poner al día.
    """
    if not usuario or usuario.rol != "veterinario":
        return None
    nuevo = contenido(h)
    receta = db.query(Receta).filter(Receta.historia_id == h.id).first()
    if receta:
        intacta = antes is not None and all(getattr(receta, k) == v for k, v in antes.items())
        if not intacta or nuevo == antes:
            return receta
        if not nuevo["items"]:
            db.delete(receta)      # la consulta ya no receta nada
            return None
    else:
        if not nuevo["items"]:
            return None
        # Consultas viejas con su receta hecha a mano: no se duplica.
        if antes is not None and db.query(Receta.id).filter(
            Receta.paciente_id == h.paciente_id, Receta.fecha == nuevo["fecha"], Receta.historia_id.is_(None),
        ).first():
            return None
        receta = Receta(paciente_id=h.paciente_id, historia_id=h.id,
                        veterinario_id=h.veterinario_id or usuario.id)
        db.add(receta)
    for k, v in nuevo.items():
        setattr(receta, k, v)
    receta.actualizado_por = usuario.usuario
    receta.actualizado_en = datetime.now(timezone.utc)
    return receta
