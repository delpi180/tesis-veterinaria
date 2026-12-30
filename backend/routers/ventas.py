import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, selectinload, joinedload

from database import get_db
from models import (
    CierreCaja, Cliente, HistoriaClinica, MovimientoInventario, PagoVenta, Paciente, Producto, Servicio,
    Usuario, Venta, VentaBorrador, VentaItem,
)
from schemas import (
    PagoVentaIn, VentaAnular, VentaBorradorIn, VentaBorradorOut, VentaCreate, VentaOut,
)
from core.deps import usuario_actual, solo_admin
from core.tiempo import PERU_TZ, hoy_peru
from services.dictado_productos import buscar, interpretar_venta
from services.historia_extractor import _quitar_tildes

router = APIRouter(prefix="/api/ventas", tags=["Ventas"])

# Cuánto atrás se busca una venta idéntica para no duplicarla. Suficiente para
# cubrir un reintento tras un corte de red; corto como para no bloquear a un
# cliente que de verdad vuelve a comprar lo mismo (dos bolsas del mismo
# alimento en visitas seguidas, por ejemplo).
VENTANA_ANTIDUPLICADO = timedelta(seconds=30)


def _cargar_venta(db: Session, venta_id: int) -> Venta | None:
    """Carga una venta con cliente, items y el producto/servicio de cada item (evita N+1)."""
    return (
        db.query(Venta)
        .options(
            joinedload(Venta.cliente),
            selectinload(Venta.items).joinedload(VentaItem.producto),
            selectinload(Venta.items).joinedload(VentaItem.servicio),
            selectinload(Venta.items).joinedload(VentaItem.paciente),
            selectinload(Venta.pagos),
        )
        .filter(Venta.id == venta_id)
        .first()
    )


def _loader(q):
    return q.options(
        joinedload(Venta.cliente),
        selectinload(Venta.items).joinedload(VentaItem.producto),
        selectinload(Venta.items).joinedload(VentaItem.servicio),
        selectinload(Venta.items).joinedload(VentaItem.paciente),
        selectinload(Venta.pagos),
    )


# ── Armar la cuenta sin teclear ──────────────────────────────────────────────

class DictadoVenta(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


@router.post("/interpretar")
def interpretar_dictado(body: DictadoVenta, db: Session = Depends(get_db)):
    """«Una consulta general y dos bravecto, paga con Yape» → líneas para revisar. No guarda nada."""
    if not body.texto.strip():
        raise HTTPException(status_code=400, detail="Escribe o dicta qué se va a cobrar.")
    productos = db.query(Producto).filter(Producto.activo.is_(True)).all()
    servicios = db.query(Servicio).filter(Servicio.activo.is_(True)).all()

    def palabras(*textos):
        return set(re.findall(r"[a-z]+", _quitar_tildes(" ".join(t or "" for t in textos))))

    personas = [
        {"palabras": palabras(c.nombre, c.apellido), "cliente_id": c.id, "nombre": c.nombre, "dni": c.dni,
         "paciente_id": None, "mascota": None}
        for c in db.query(Cliente.id, Cliente.nombre, Cliente.apellido, Cliente.dni)
    ] + [
        {"palabras": palabras(m.mascota), "cliente_id": m.id, "nombre": m.nombre, "dni": m.dni,
         "paciente_id": m.paciente_id, "mascota": m.mascota}
        for m in db.query(Paciente.id.label("paciente_id"), Paciente.nombre.label("mascota"),
                          Cliente.id, Cliente.nombre, Cliente.dni).join(Cliente, Paciente.cliente_id == Cliente.id)
    ]
    r = interpretar_venta(body.texto, productos, servicios, personas)
    r["titulares"] = [{k: v for k, v in p.items() if k != "palabras"} for p in r["titulares"][:8]]
    return r


# Qué servicio se cobra según el tipo de consulta, si la clínica lo tiene en su lista.
_SERVICIO_DE = {"urgencia": "consulta de urgencia", "vacunacion": "vacunacion"}


@router.get("/desde-consulta/{historia_id}")
def cuenta_de_consulta(historia_id: int, db: Session = Depends(get_db)):
    """Propone qué cobrar por una consulta: el servicio y lo que salió del inventario."""
    h = db.get(HistoriaClinica, historia_id)
    if not h:
        raise HTTPException(status_code=404, detail="Consulta no encontrada")
    servicios = db.query(Servicio).filter(Servicio.activo.is_(True)).all()
    lineas, avisos = [], []
    for nombre in (_SERVICIO_DE.get(h.tipo_consulta or ""), "consulta general"):
        s = buscar(nombre, servicios) if nombre else []
        if s:
            lineas.append({"tipo": "servicio", "id": s[0].id, "nombre": s[0].nombre, "cantidad": 1})
            break
    cantidades: dict[int, int] = {}
    for i in (h.productos_aplicados or []):
        if isinstance(i, dict) and str(i.get("producto_id") or "").isdigit():
            pid = int(i["producto_id"])
            try:
                cuantos = max(1, round(float(i.get("cantidad") or 1)))
            except (TypeError, ValueError):
                cuantos = 1
            cantidades[pid] = cantidades.get(pid, 0) + cuantos
    for i in (h.tratamiento_items or []):
        if isinstance(i, dict) and str(i.get("producto_id") or "").isdigit():
            cantidades.setdefault(int(i["producto_id"]), 1)
    for pid, n in cantidades.items():
        p = db.get(Producto, pid)
        if not p or not p.activo:
            continue
        if (p.stock or 0) < n:
            avisos.append(f"{p.nombre}: no alcanza el stock (quedan {p.stock or 0}).")
            if not p.stock:
                continue
            n = p.stock
        lineas.append({"tipo": "producto", "id": p.id, "nombre": p.nombre, "cantidad": n})
    pac = h.paciente
    return {"cliente_id": pac.cliente_id if pac else None, "paciente_id": h.paciente_id,
            "mascota": pac.nombre if pac else None, "lineas": lineas, "avisos": avisos}


# ── Crear venta (transaccional) ───────────────────────────────────────────────

@router.post("/", response_model=VentaOut, status_code=status.HTTP_201_CREATED)
def crear_venta(payload: VentaCreate, db: Session = Depends(get_db)):
    # Verificar cliente (sin cliente es una venta anónima)
    if payload.cliente_id and not db.get(Cliente, payload.cliente_id):
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    # La mascota, si se indicó, tiene que ser de ese dueño: si no, la entrega
    # quedaría atada al animal equivocado, que es peor que no atarla a ninguno.
    for pid in {payload.paciente_id, *(i.paciente_id for i in payload.items)} - {None}:
        pac = db.get(Paciente, pid)
        if not payload.cliente_id or not pac or pac.cliente_id != payload.cliente_id:
            raise HTTPException(
                status_code=422,
                detail="La mascota indicada no pertenece a ese cliente.",
            )

    # ── FASE 1: validar TODAS las líneas antes de tocar nada ─────────────────
    lineas: list[dict] = []                       # líneas resueltas
    productos: dict[int, Producto] = {}           # productos involucrados
    qty_por_producto: dict[int, int] = defaultdict(int)

    for item in payload.items:
        # ── Línea de PRODUCTO ────────────────────────────────────────────────
        if item.producto_id:
            p = db.get(Producto, item.producto_id)
            if not p:
                raise HTTPException(status_code=404, detail=f"Producto id={item.producto_id} no existe")
            if not p.activo:
                raise HTTPException(status_code=422, detail=f"Producto '{p.nombre}' no está activo y no puede venderse")
            productos[p.id] = p
            qty_por_producto[p.id] += item.cantidad
            lineas.append({
                "producto_id": p.id, "servicio_id": None,
                "descripcion": p.nombre, "cantidad": item.cantidad,
                "precio_unitario": float(p.precio),
                "descuento_pct": item.descuento_pct, "paciente_id": item.paciente_id,
            })
        # ── Línea de SERVICIO ────────────────────────────────────────────────
        else:
            s = db.get(Servicio, item.servicio_id)
            if not s:
                raise HTTPException(status_code=404, detail=f"Servicio id={item.servicio_id} no existe")
            if not s.activo:
                raise HTTPException(status_code=422, detail=f"Servicio '{s.nombre}' no está activo")
            if s.precio_variable:
                if not item.precio or item.precio <= 0:
                    raise HTTPException(status_code=422, detail=f"El servicio '{s.nombre}' requiere un monto.")
                precio = float(item.precio)
            else:
                precio = float(s.precio)
            lineas.append({
                "producto_id": None, "servicio_id": s.id,
                "descripcion": s.nombre, "cantidad": item.cantidad,
                "precio_unitario": precio,
                "descuento_pct": item.descuento_pct, "paciente_id": item.paciente_id,
            })

    # Validar stock por producto (sumando cantidades repetidas)
    errores_stock = [
        f"'{productos[pid].nombre}' — solicitado: {qty}, disponible: {productos[pid].stock}"
        for pid, qty in qty_por_producto.items()
        if productos[pid].stock < qty
    ]
    if errores_stock:
        raise HTTPException(status_code=422, detail="Stock insuficiente — " + "; ".join(errores_stock))

    # Vencidos: entregar un medicamento caducado es un problema sanitario, no
    # de inventario. Se bloquea la venta y se dice qué hacer si la fecha está
    # mal cargada, para que nadie quede trabado sin salida.
    hoy = hoy_peru()
    vencidos = [
        f"'{p.nombre}' venció el {p.fecha_vencimiento.strftime('%d/%m/%Y')}"
        for p in productos.values()
        if p.fecha_vencimiento and p.fecha_vencimiento < hoy
    ]
    if vencidos:
        raise HTTPException(
            status_code=422,
            detail=("No se puede vender producto vencido — " + "; ".join(vencidos) +
                    ". Si la fecha está equivocada, corrígela en Inventario."),
        )

    # ── Guarda contra el doble cobro ─────────────────────────────────────────
    #
    # El botón de cobrar se deshabilita mientras se envía, así que el doble
    # clic no es el problema. El caso real es peor: la red se corta DESPUÉS de
    # que el servidor grabó la venta. La recepcionista ve un error, vuelve a
    # cobrar, y queda la venta duplicada — con el stock descontado dos veces y
    # el cliente pagando dos veces. Con datos móviles en una clínica eso pasa.
    #
    # Si el mismo cliente tiene una venta idéntica de hace segundos, se
    # devuelve ESA en vez de crear otra. Las recetas ya lo hacían; las ventas,
    # que mueven plata y stock, no.
    firma_actual = sorted(
        (l["producto_id"] or 0, l["servicio_id"] or 0, l["cantidad"], l["precio_unitario"],
         float(l["descuento_pct"]), l["paciente_id"] or 0)
        for l in lineas
    )
    desde = datetime.now(timezone.utc) - VENTANA_ANTIDUPLICADO
    for candidata in (
        _loader(db.query(Venta))
        .filter(
            Venta.cliente_id == payload.cliente_id,
            Venta.fecha >= desde,
            Venta.anulada.is_(False),
        )
        .order_by(Venta.fecha.desc())
        .limit(5)
        .all()
    ):
        firma_previa = sorted(
            (i.producto_id or 0, i.servicio_id or 0, i.cantidad, float(i.precio_unitario),
             float(i.descuento_pct or 0), i.paciente_id or 0)
            for i in candidata.items
        )
        if firma_previa == firma_actual and candidata.metodo_pago == payload.metodo_pago:
            return candidata

    # ── FASE 2: crear venta + items + descontar stock, todo o nada ───────────
    try:
        subtotal = sum(
            round(l["precio_unitario"] * l["cantidad"] * (1 - l["descuento_pct"] / 100), 2)
            for l in lineas
        )
        pct = max(0.0, min(100.0, float(payload.descuento_pct or 0)))
        total = round(subtotal * (1 - pct / 100), 2)

        pago = None
        if payload.monto_pagado is not None and round(payload.monto_pagado, 2) < total:
            if not payload.cliente_id:
                raise HTTPException(status_code=422,
                                    detail="Una venta anónima no puede quedar debiendo: asocia un cliente.")
            pago = round(payload.monto_pagado, 2)

        # Si todas las líneas son de la misma mascota, la venta queda a su nombre
        mascotas = {l["paciente_id"] for l in lineas}
        venta = Venta(
            cliente_id=payload.cliente_id,
            paciente_id=payload.paciente_id or (mascotas.pop() if len(mascotas) == 1 else None),
            pago_inicial=pago,
            total=total,
            descuento_pct=pct,
            metodo_pago=payload.metodo_pago,
        )
        db.add(venta)
        db.flush()  # obtiene venta.id sin commitear aún

        for l in lineas:
            db.add(VentaItem(venta_id=venta.id, **l))

        referencia = f"Venta B-{venta.id:06d}"
        for pid, qty in qty_por_producto.items():
            p = productos[pid]
            p.stock -= qty                        # descontar stock
            db.add(MovimientoInventario(          # kardex: salida por venta
                producto_id=pid,
                tipo="salida",
                cantidad=-qty,
                stock_resultante=p.stock,
                motivo="Venta de producto",
                referencia=referencia,
            ))

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Recargar con relaciones completas para la respuesta
    return _cargar_venta(db, venta.id)


# ── Anular una venta ─────────────────────────────────────────────────────────

@router.post("/{venta_id}/anular", response_model=VentaOut)
def anular_venta(
    venta_id: int,
    payload: VentaAnular,
    request: Request,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    """Anula una venta mal hecha y devuelve el stock al inventario.

    NO borra la venta: el comprobante ya se entregó y su número tiene que
    seguir existiendo. Queda marcada como anulada, fuera de los totales de
    caja, y con constancia de quién la anuló y por qué.

    Devolver el stock es la mitad del asunto: al vender se descontó, así que
    sin esta reversión un error de cobro se convertiría además en un error de
    inventario.
    """
    # Anular mueve dinero e inventario: queda reservado a la administradora,
    # igual que el cierre de caja.
    solo_admin(request)

    venta = _cargar_venta(db, venta_id)
    if not venta:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    if venta.anulada:
        raise HTTPException(status_code=409, detail="Esta venta ya estaba anulada.")

    motivo = (payload.motivo or "").strip()
    if len(motivo) < 3:
        raise HTTPException(
            status_code=422,
            detail="Indica el motivo de la anulación (queda como constancia).",
        )

    # Si el día ya fue cerrado, anular cambiaría un arqueo firmado: se bloquea
    # para que el cierre siga siendo una constancia y no algo que se mueve solo.
    # El arqueo y los totales del panel agrupan por día LOCAL de la clínica, no
    # por día UTC. Con la hora de Lima (UTC-5) toda venta posterior a las 19:00
    # cae en el día UTC siguiente: comparar en UTC dejaba anular ventas de un
    # día ya cerrado justamente en el horario de cierre.
    tz_local = PERU_TZ
    dia_venta = venta.fecha.astimezone(tz_local).date() if venta.fecha else None
    if dia_venta and db.query(CierreCaja).filter(CierreCaja.fecha == dia_venta).first():
        raise HTTPException(
            status_code=409,
            detail=f"La caja del {dia_venta.isoformat()} ya fue cerrada; esa venta no se puede anular.",
        )

    # Tampoco se toca un día cerrado en el que se cobró un abono de esta venta
    for pago in venta.pagos:
        dia_pago = pago.fecha.astimezone(tz_local).date()
        if db.query(CierreCaja).filter(CierreCaja.fecha == dia_pago).first():
            raise HTTPException(
                status_code=409,
                detail=f"La caja del {dia_pago.isoformat()} ya se cerró con un abono de esta venta.",
            )

    try:
        ahora = datetime.now(timezone.utc)
        venta.anulada = True
        venta.anulada_en = ahora
        venta.anulada_por = usuario.usuario if usuario else None
        venta.motivo_anulacion = motivo[:200]

        # Devolver al inventario lo que se había descontado
        referencia = f"Anulación B-{venta.id:06d}"
        devueltos: dict[int, int] = defaultdict(int)
        for item in venta.items:
            if item.producto_id:
                devueltos[item.producto_id] += item.cantidad

        for pid, qty in devueltos.items():
            p = db.get(Producto, pid)
            if not p:
                continue          # el producto fue eliminado: no hay stock que devolver
            p.stock += qty
            db.add(MovimientoInventario(
                producto_id=pid,
                tipo="entrada",
                cantidad=qty,
                stock_resultante=p.stock,
                motivo=f"Devolución por anulación: {motivo[:120]}",
                referencia=referencia,
            ))

        request.state.actividad_detalle = f"Venta B-{venta.id:06d} — {motivo[:80]}"
        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise

    return _cargar_venta(db, venta_id)


# ── Consultas ─────────────────────────────────────────────────────────────────

@router.get("/", response_model=list[VentaOut])
def listar_ventas(
    cliente_id: Optional[int]  = Query(None, description="Filtrar por cliente"),
    desde:      Optional[date] = Query(None, description="Fecha inicial (inclusive)"),
    hasta:      Optional[date] = Query(None, description="Fecha final (inclusive)"),
    skip:       int            = Query(0,    ge=0),
    limit:      int            = Query(50,   ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = _loader(db.query(Venta)).order_by(Venta.fecha.desc())
    if cliente_id is not None:
        q = q.filter(Venta.cliente_id == cliente_id)
    tz = PERU_TZ
    if desde is not None:
        q = q.filter(Venta.fecha >= datetime.combine(desde, time.min).replace(tzinfo=tz))
    if hasta is not None:
        fin = datetime.combine(hasta, time.min).replace(tzinfo=tz) + timedelta(days=1)
        q = q.filter(Venta.fecha < fin)
    return q.offset(skip).limit(limit).all()


@router.get("/cliente/{cliente_id}", response_model=list[VentaOut])
def ventas_de_cliente(
    cliente_id: int,
    db: Session = Depends(get_db),
):
    """Historial completo de compras de un cliente."""
    if not db.get(Cliente, cliente_id):
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return (
        _loader(db.query(Venta))
        .filter(Venta.cliente_id == cliente_id)
        .order_by(Venta.fecha.desc())
        .all()
    )


# ── Ventas borrador ──────────────────────────────────────────────────────────

@router.get("/borradores", response_model=list[VentaBorradorOut])
def listar_borradores(db: Session = Depends(get_db)):
    return (
        db.query(VentaBorrador)
        .options(joinedload(VentaBorrador.cliente))
        .order_by(VentaBorrador.actualizado_en.desc())
        .limit(200)
        .all()
    )


def _guardar_borrador(db: Session, b: VentaBorrador, payload: VentaBorradorIn) -> VentaBorrador:
    if payload.cliente_id and not db.get(Cliente, payload.cliente_id):
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    b.cliente_id, b.total, b.datos = payload.cliente_id, payload.total, payload.datos
    b.actualizado_en = datetime.now(timezone.utc)
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


@router.post("/borradores", response_model=VentaBorradorOut, status_code=status.HTTP_201_CREATED)
def crear_borrador(
    payload: VentaBorradorIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    return _guardar_borrador(db, VentaBorrador(creado_por=usuario.usuario if usuario else None), payload)


@router.put("/borradores/{borrador_id}", response_model=VentaBorradorOut)
def actualizar_borrador(borrador_id: int, payload: VentaBorradorIn, db: Session = Depends(get_db)):
    b = db.get(VentaBorrador, borrador_id)
    if not b:
        raise HTTPException(status_code=404, detail="Borrador no encontrado")
    return _guardar_borrador(db, b, payload)


@router.delete("/borradores/{borrador_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_borrador(borrador_id: int, db: Session = Depends(get_db)):
    b = db.get(VentaBorrador, borrador_id)
    if b:
        db.delete(b)
        db.commit()


# ── Abonos de ventas con deuda ───────────────────────────────────────────────

@router.post("/{venta_id}/pagos", response_model=VentaOut, status_code=status.HTTP_201_CREATED)
def registrar_pago(
    venta_id: int,
    payload: PagoVentaIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    # Bloquea la venta para que dos cobros a la vez no paguen de más
    if not db.query(Venta.id).filter(Venta.id == venta_id).with_for_update().first():
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    venta = _cargar_venta(db, venta_id)
    if venta.anulada:
        raise HTTPException(status_code=409, detail="La venta está anulada.")
    if round(payload.monto, 2) > venta.monto_adeudado:
        raise HTTPException(status_code=422, detail=f"Solo se debe S/ {venta.monto_adeudado:.2f}.")
    if db.query(CierreCaja).filter(CierreCaja.fecha == hoy_peru()).first():
        raise HTTPException(status_code=409, detail="La caja de hoy ya fue cerrada.")
    venta.pagos.append(PagoVenta(
        monto=round(payload.monto, 2), metodo_pago=payload.metodo_pago,
        registrado_por=usuario.usuario if usuario else None,
    ))
    db.commit()
    return _cargar_venta(db, venta_id)


@router.get("/{venta_id}", response_model=VentaOut)
def obtener_venta(venta_id: int, db: Session = Depends(get_db)):
    venta = _cargar_venta(db, venta_id)
    if not venta:
        raise HTTPException(status_code=404, detail="Venta no encontrada")
    return venta
