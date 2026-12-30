"""¿La sesión sigue valiendo? La cuenta debe existir, estar activa y conservar su contraseña.

Comprobarlo en la BD en CADA petición sería una consulta extra: se guarda unos segundos.
Al editar o borrar a alguien se llama a `olvidar`, y el corte es inmediato en este
proceso; en otra copia del servidor tarda como mucho `_TTL_SEG`.
"""
import logging
import time

from core.security import huella_de
from database import SessionLocal
from models import Usuario

logger = logging.getLogger(__name__)
_TTL_SEG = 30
_cache: dict[str, tuple[float, str | None]] = {}     # usuario → (cuándo, huella; None = no habilitado)


def olvidar(usuario: str | None = None) -> None:
    _cache.clear() if usuario is None else _cache.pop(usuario, None)


def sesion_vigente(usuario: str, huella: str) -> bool:
    ahora = time.time()
    entrada = _cache.get(usuario)
    if not entrada or ahora - entrada[0] >= _TTL_SEG:
        try:
            with SessionLocal() as db:
                fila = db.query(Usuario.activo, Usuario.password_hash).filter(Usuario.usuario == usuario).first()
        except Exception as e:
            # Si la BD falla, no se deja a todos fuera por un corte breve: la firma ya se validó.
            logger.warning("No se pudo verificar la cuenta '%s': %s", usuario, e)
            return True
        entrada = _cache[usuario] = (ahora, huella_de(fila.password_hash) if fila and fila.activo else None)
    return entrada[1] is not None and entrada[1] == huella
