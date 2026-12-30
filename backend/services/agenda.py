"""Choques de horario: un doctor no puede tener dos turnos que se pisen."""
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from models import Cita

# Los turnos sin hora de fin (los que agenda la propia consulta) ocupan media hora,
# que es lo que se ve en el calendario.
DURACION = timedelta(minutes=30)


def turno_encima(db: Session, veterinario_id, inicio, fin=None, excluir_id=None) -> Cita | None:
    """El turno activo de ese doctor que se cruza con [inicio, fin), si lo hay."""
    if not veterinario_id or not inicio:
        return None
    if not fin or fin <= inicio:
        fin = inicio + DURACION
    q = db.query(Cita).filter(
        Cita.veterinario_id == veterinario_id,
        Cita.estado != "cancelada",
        Cita.fecha_hora < fin,
        func.coalesce(Cita.fecha_fin, Cita.fecha_hora + DURACION) > inicio,
    )
    if excluir_id is not None:
        q = q.filter(Cita.id != excluir_id)
    return q.order_by(Cita.fecha_hora).first()
