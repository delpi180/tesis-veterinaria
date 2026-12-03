"""Mediciones de tiempo de la tesis: registro con IA (voz) y registro manual.

Solo se monta con MODULOS_TESIS (ver main.py). Cada fila es UNA historia clínica
registrada en una sesión de prueba, con el código del caso que se estaba
registrando (V01, G03…) para poder anotarla y trazarla.

Qué se mide, en segundos y en el navegador (lo que vive el usuario):
  * manual: del momento en que elige «Escribir» hasta pulsar Guardar, y lo que
    tarda el sistema en guardar.
  * con IA: grabación (cuánto habla), voz a texto, texto a historia (juntas son
    la latencia del sistema), revisión (desde que la IA responde hasta Guardar)
    y guardado.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.orm.attributes import flag_modified

from database import get_db
from models import Cita, DocumentoPaciente, HistoriaClinica, Paciente, Tratamiento
from services.estadistica import descriptivos, percentil

router = APIRouter(prefix="/api/mediciones", tags=["Mediciones"])

_ETAPAS = ("grabacion_s", "transcripcion_s", "extraccion_s", "revision_s", "guardado_s")


def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _fila(h: HistoriaClinica) -> dict:
    e = h.etapas_registro if isinstance(h.etapas_registro, dict) else {}
    et = {k: _num(e.get(k)) for k in _ETAPAS}
    espera = [v for v in (et["transcripcion_s"], et["extraccion_s"]) if v is not None]
    return {
        "id": h.id,
        "caso": h.caso_codigo,
        "fecha": h.creado_en.isoformat() if h.creado_en else None,
        "paciente": h.paciente.nombre if h.paciente else f"#{h.paciente_id}",
        "paciente_id": h.paciente_id,
        "veterinario": h.veterinario_nombre,
        "metodo": h.metodo_registro,
        # Hasta pulsar «Guardar» (lo que se midió desde que se eligió el modo).
        "total_s": _num(h.segundos_registro),
        **et,
        # Lo que espera el usuario por el sistema: voz a texto + texto a historia.
        "latencia_ia_s": round(sum(espera), 2) if len(espera) == 2 else None,
    }


def _resumen(vals: list) -> dict:
    d = descriptivos(vals)
    return {"n": d["n"], "media": d["media"], "mediana": d["mediana"], "sd": d["sd"],
            "min": d["min"], "max": d["max"], "p95": percentil(vals, 95) if vals else None}


@router.get("/tiempos")
def tiempos_por_metodo(
    metodo: Literal["ia", "manual"],
    solo_con_caso: bool = Query(True, description="Solo las historias que traen código de caso"),
    db: Session = Depends(get_db),
):
    """Filas y resumen de un método. Las más recientes primero."""
    q = (
        db.query(HistoriaClinica)
        .options(joinedload(HistoriaClinica.paciente), joinedload(HistoriaClinica.veterinario))
        .filter(HistoriaClinica.segundos_registro.isnot(None), HistoriaClinica.metodo_registro == metodo)
    )
    if solo_con_caso:
        q = q.filter(HistoriaClinica.caso_codigo.isnot(None), HistoriaClinica.caso_codigo != "")
    filas = [_fila(h) for h in q.order_by(HistoriaClinica.creado_en.desc()).limit(2000).all()]

    def col(k):
        return [f[k] for f in filas if f[k] is not None]

    return {
        "metodo": metodo,
        "filas": filas,
        "resumen": {k: _resumen(col(k)) for k in ("total_s", "latencia_ia_s", *_ETAPAS)},
        "casos": sorted({f["caso"] for f in filas if f["caso"]}),
    }


class Guardado(BaseModel):
    guardado_s: float = Field(..., ge=0, le=600)


@router.post("/historias/{historia_id}/guardado", status_code=204)
def registrar_guardado(historia_id: int, datos: Guardado, db: Session = Depends(get_db)):
    """Cuánto tardó el sistema en guardar la historia. Solo se sabe cuando la
    respuesta ya volvió al navegador, por eso llega aparte y se suma a las etapas."""
    h = db.get(HistoriaClinica, historia_id)
    if not h:
        raise HTTPException(404, "Historia no encontrada.")
    etapas = dict(h.etapas_registro) if isinstance(h.etapas_registro, dict) else {}
    etapas["guardado_s"] = round(datos.guardado_s, 2)
    h.etapas_registro = etapas
    flag_modified(h, "etapas_registro")
    db.commit()


class Caso(BaseModel):
    caso_codigo: str | None = Field(None, max_length=20)


@router.put("/historias/{historia_id}/caso", status_code=204)
def asignar_caso(historia_id: int, datos: Caso, db: Session = Depends(get_db)):
    """Pone o corrige el código de caso de una medición (si se olvidó al registrarla)."""
    h = db.get(HistoriaClinica, historia_id)
    if not h:
        raise HTTPException(404, "Historia no encontrada.")
    codigo = (datos.caso_codigo or "").strip().upper() or None
    h.caso_codigo = codigo
    db.commit()


class Destino(BaseModel):
    paciente_id: int


@router.put("/historias/{historia_id}/paciente", status_code=204)
def mover_a_paciente(historia_id: int, datos: Destino, request: Request, db: Session = Depends(get_db)):
    """Pasa una consulta registrada en la mascota equivocada a la que corresponde.

    Es la misma fila: conserva fecha, veterinario, código de caso y tiempos medidos.
    Con ella se mueven sus tratamientos, sus documentos y el control que agendó.
    El movimiento queda en la bitácora de actividad.
    """
    h = db.get(HistoriaClinica, historia_id)
    if not h:
        raise HTTPException(404, "Historia no encontrada.")
    destino = db.get(Paciente, datos.paciente_id)
    if not destino:
        raise HTTPException(404, "Mascota de destino no encontrada.")
    origen_id = h.paciente_id
    if origen_id == destino.id:
        return
    origen = h.paciente.nombre if h.paciente else "?"

    h.paciente_id = destino.id
    for modelo in (Tratamiento, DocumentoPaciente):
        db.query(modelo).filter(modelo.historia_id == h.id).update(
            {modelo.paciente_id: destino.id}, synchronize_session=False)
    marca = f"Generado automáticamente desde la historia clínica #{h.id}"
    for cita in db.query(Cita).filter(Cita.paciente_id == origen_id, Cita.notas.startswith(marca)).all():
        # «#1» también es el comienzo de «#12»: lo que sigue no puede ser otro dígito.
        if not cita.notas[len(marca):][:1].isdigit():
            cita.paciente_id = destino.id

    request.state.actividad_detalle = (
        f"historia #{h.id} ({h.caso_codigo or 'sin caso'}): "
        f"{origen} #{origen_id} → {destino.nombre} #{destino.id}")
    db.commit()
