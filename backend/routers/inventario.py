import logging
import unicodedata

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from core.config import settings
from database import get_db
from models import MovimientoInventario, Producto
from schemas import (
    InventarioInterpretarReq, InvItemPreview,
    InventarioAplicarReq, ProductoOut,
)
from services.inventario_extractor import interpretar_inventario
from services.dictado_productos import buscar, interpretar_entrada
from services.transcription import transcribe_audio
from routers.productos import _generar_codigo

router = APIRouter(prefix="/api/inventario", tags=["Inventario IA"])
logger = logging.getLogger("vetlospinos")


# ── Matching difuso de nombres contra productos existentes ───────────────────

def _norm(s: str) -> str:
    s = (s or "").strip().lower()
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _match_producto(nombre: str, productos: list[Producto]) -> Producto | None:
    hallados = buscar(nombre, productos)
    return hallados[0] if hallados else None


def _interpretar(texto: str) -> list[dict]:
    """Con IA si está disponible; si no, con las reglas propias."""
    try:
        return interpretar_inventario(texto)
    except Exception as e:
        if not settings.ia_respaldo:
            raise HTTPException(status_code=502, detail="La IA no respondió. Intenta de nuevo o agrega el producto a mano.")
        logger.warning("La IA no respondió; el inventario se interpreta con reglas: %s", e)
        return interpretar_entrada(texto)


def _armar_preview(items: list[dict], db: Session) -> list[dict]:
    productos = db.query(Producto).all()
    preview = []
    for it in items:
        hallados = buscar(it["nombre"], productos)
        # «Correa de cuero» se parece a «Correa retráctil», pero quizá sea otra: se pregunta
        dudoso = len(hallados) > 1 or (hallados and not buscar(it["nombre"], productos, minimo=0.7))
        if hallados:
            match = hallados[0]
            preview.append({
                **it,
                "producto_id":  match.id,
                "codigo":       match.codigo,
                "categoria":    it["categoria"] or match.categoria,
                "accion":       "entrada",
                "stock_actual": match.stock,
                # Reponer el tamaño equivocado descuadra dos productos: si hay duda, elige la persona.
                "opciones": [{"id": p.id, "nombre": p.nombre, "codigo": p.codigo, "stock": p.stock}
                             for p in hallados] if dudoso else [],
            })
        else:
            preview.append({
                **it,
                "producto_id":  None, "codigo": None,
                "accion":       "nuevo", "stock_actual": None,
            })
    return preview


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/interpretar", response_model=list[InvItemPreview])
def interpretar(body: InventarioInterpretarReq, db: Session = Depends(get_db)):
    if not body.texto.strip():
        raise HTTPException(status_code=400, detail="El texto no puede estar vacío.")
    return _armar_preview(_interpretar(body.texto), db)


@router.post("/interpretar-audio", response_model=list[InvItemPreview])
async def interpretar_audio(audio: UploadFile = File(...), db: Session = Depends(get_db)):
    import os
    allowed = {".wav", ".mp3", ".mp4", ".m4a", ".webm", ".ogg", ".flac"}
    ext = os.path.splitext(audio.filename or "")[-1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Formato de audio no soportado: '{ext}'.")
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="El audio está vacío.")
    try:
        import asyncio
        texto = await asyncio.to_thread(transcribe_audio, data, filename=audio.filename or "inv.webm")
        items = await asyncio.to_thread(_interpretar, texto)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return _armar_preview(items, db)



@router.post("/aplicar")
def aplicar(body: InventarioAplicarReq, db: Session = Depends(get_db)):
    """Aplica la lista confirmada: crea productos nuevos y suma stock a los existentes."""
    creados, actualizados = [], []
    try:
        for it in body.items:
            if it.accion == "nuevo":
                if not it.precio or it.precio <= 0:
                    raise HTTPException(status_code=422, detail=f"'{it.nombre}': un producto nuevo requiere precio.")
                p = Producto(
                    nombre=it.nombre, categoria=it.categoria, unidad=it.unidad,
                    precio=it.precio, stock=it.cantidad, activo=True,
                )
                p.codigo = _generar_codigo(db, it.categoria)
                db.add(p)
                db.flush()
                db.add(MovimientoInventario(
                    producto_id=p.id, tipo="entrada", cantidad=it.cantidad,
                    stock_resultante=p.stock, motivo="Alta por dictado (entrada de mercadería)",
                ))
                creados.append(p.nombre)
            else:  # entrada a producto existente
                p = db.get(Producto, it.producto_id)
                if not p:
                    raise HTTPException(status_code=404, detail=f"Producto id={it.producto_id} no existe.")
                p.stock += it.cantidad
                if it.precio and it.precio > 0:
                    p.precio = it.precio   # actualizar precio de compra si se indicó
                db.add(MovimientoInventario(
                    producto_id=p.id, tipo="entrada", cantidad=it.cantidad,
                    stock_resultante=p.stock, motivo="Entrada por dictado (reposición)",
                ))
                actualizados.append(p.nombre)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error al aplicar inventario: {e}")

    return {
        "creados": creados,
        "actualizados": actualizados,
        "total": len(creados) + len(actualizados),
    }
