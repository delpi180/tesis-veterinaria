"""Las vacunas salen de dos sitios: las anotadas dentro de una consulta y las
registradas en la pestaña «Vacunas» de la ficha. Aquí se juntan para que la
bandeja de pendientes, el carnet y el resumen no pierdan ninguna."""
from datetime import datetime, time, timezone
from types import SimpleNamespace

from sqlalchemy.orm import Session, joinedload

from core.tiempo import PERU_TZ
from models import Paciente, RegistroClinico


def con_vacunas_de_ficha(db: Session, historias, paciente_id: int | None = None) -> list:
    """Devuelve las historias recibidas más las vacunas de la ficha (con la misma
    forma: paciente_id, paciente, fecha, vacunas_items), de la más nueva a la más vieja."""
    consulta = (
        db.query(RegistroClinico)
        .options(joinedload(RegistroClinico.paciente).joinedload(Paciente.cliente))
        .filter(RegistroClinico.tipo == "vacuna")
    )
    if paciente_id is not None:
        consulta = consulta.filter(RegistroClinico.paciente_id == paciente_id)

    de_ficha = [
        SimpleNamespace(
            paciente_id=r.paciente_id,
            paciente=r.paciente,
            fecha=datetime.combine(r.fecha, time(12), tzinfo=PERU_TZ),
            vacunas_items=[{
                "vacuna": r.producto,
                "lote": r.lote,
                "proxima_dosis": r.proxima_fecha.isoformat() if r.proxima_fecha else None,
            }],
        )
        for r in consulta.all()
    ]
    antiguo = datetime.min.replace(tzinfo=timezone.utc)
    return sorted([*historias, *de_ficha], key=lambda h: h.fecha or antiguo, reverse=True)
