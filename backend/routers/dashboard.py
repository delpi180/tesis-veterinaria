from datetime import datetime, date, time, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models import (
    Asistencia, CierreCaja, Cita, Cliente, HistoriaClinica, Paciente, Producto,
    RegistroClinico, PagoVenta, Venta, VentaItem, Usuario, VacunaAvisada,
)
from core.deps import usuario_actual, solo_admin
from core.vacunas import normalizar as normalizar_vacuna
from core.tiempo import PERU_TZ, hoy_peru
from services.vacunas_aplicadas import con_vacunas_de_ficha

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _avisos_existentes(db: Session) -> set[tuple[int, str, str, str]]:
    """Claves (paciente_id, nombre en minúscula, próxima fecha, tipo) ya avisadas."""
    return {
        (a.paciente_id, a.vacuna.lower(), a.proxima_dosis, a.tipo or "vacuna")
        for a in db.query(VacunaAvisada).all()
    }

METODOS_PAGO = ["efectivo", "tarjeta", "yape", "plin"]

DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def _antiparasitarios_pendientes(db: Session) -> list[dict]:
    """Última desparasitación de cada mascota que tenga próxima fecha anotada.

    Devuelve la misma forma que un pendiente de vacuna (`vacuna`, `fecha`,
    `proxima_dosis`…) para que recepción trabaje una sola lista y el frontend
    no tenga que llevar dos modelos casi iguales.
    """
    filas = (
        db.query(RegistroClinico)
        .options(joinedload(RegistroClinico.paciente).joinedload(Paciente.cliente))
        .filter(
            RegistroClinico.tipo == "antiparasitario",
            RegistroClinico.proxima_fecha.isnot(None),
        )
        .order_by(RegistroClinico.fecha.desc(), RegistroClinico.id.desc())
        .all()
    )
    out: list[dict] = []
    vistos: set[int] = set()
    for r in filas:
        if r.paciente_id in vistos:
            continue
        vistos.add(r.paciente_id)
        pac = r.paciente
        out.append({
            "paciente_id": r.paciente_id,
            "paciente": pac.nombre if pac else None,
            "especie": pac.especie if pac else None,
            "cliente_id": pac.cliente_id if pac else None,
            "propietario": pac.cliente.nombre if pac and pac.cliente else None,
            "telefono": pac.cliente.numero_whatsapp if pac and pac.cliente else None,
            "vacuna": r.producto or "Desparasitación",
            "tipo": "antiparasitario",
            "fecha_aplicada": r.fecha.isoformat() if r.fecha else None,
            "proxima_dosis": r.proxima_fecha.isoformat(),
            "fecha": r.proxima_fecha.isoformat(),
        })
    return out


def _parse_fecha_libre(s: str | None) -> date | None:
    """Intenta interpretar la 'próxima dosis' como fecha (es texto libre en el form)."""
    if not s:
        return None
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _rango_local(d: date) -> tuple[datetime, datetime]:
    """Inicio/fin de un día calendario local, como datetimes con tz (para comparar con la BD)."""
    tz = PERU_TZ
    inicio = datetime.combine(d, time.min).replace(tzinfo=tz)
    return inicio, inicio + timedelta(days=1)


@router.get("/resumen")
def resumen_dashboard(db: Session = Depends(get_db)):
    hoy = hoy_peru()
    hoy_ini, hoy_fin = _rango_local(hoy)
    mes_ini, _ = _rango_local(hoy.replace(day=1))

    # ── Citas de hoy (con paciente y propietario) ─────────────────────────────
    citas_hoy = (
        db.query(Cita)
        .options(
            joinedload(Cita.paciente).joinedload(Paciente.cliente),
            joinedload(Cita.veterinario),
        )
        .filter(Cita.fecha_hora >= hoy_ini, Cita.fecha_hora < hoy_fin)
        .order_by(Cita.fecha_hora)
        .all()
    )
    citas_hoy_out = [
        {
            "id": c.id,
            "fecha_hora": c.fecha_hora.isoformat(),
            "motivo": c.motivo,
            "estado": c.estado,
            "paciente_id": c.paciente_id,
            "paciente": c.paciente.nombre if c.paciente else None,
            "especie": c.paciente.especie if c.paciente else None,
            "cliente_id": c.paciente.cliente_id if c.paciente else None,
            "propietario": c.paciente.cliente.nombre if c.paciente and c.paciente.cliente else None,
            "telefono": c.paciente.cliente.numero_whatsapp if c.paciente and c.paciente.cliente else None,
            "veterinario": c.veterinario.nombre if c.veterinario else None,
        }
        for c in citas_hoy
    ]

    # ── Asistencias de hoy ────────────────────────────────────────────────────
    # Quien está en turno ahora es un subconjunto de los que marcaron hoy: se
    # traen una sola vez y se separan acá. Con la base en la nube cada consulta
    # cuesta un viaje completo, y esta pantalla es la primera que todos abren.
    asistencias_hoy_rows = (
        db.query(Asistencia)
        .options(joinedload(Asistencia.usuario))
        .filter(Asistencia.fecha == hoy)
        .order_by(Asistencia.hora_ingreso)
        .all()
    )
    presentes = [
        {
            "usuario_id": a.usuario_id,
            "nombre": a.usuario.nombre if a.usuario else None,
            "hora_ingreso": a.hora_ingreso.isoformat() if a.hora_ingreso else None,
        }
        for a in asistencias_hoy_rows
        if a.hora_salida is None
    ]

    asistencias_hoy = [
        {
            "id": a.id,
            "usuario_id": a.usuario_id,
            "nombre": a.usuario.nombre if a.usuario else None,
            "hora_ingreso": a.hora_ingreso.isoformat() if a.hora_ingreso else None,
            "hora_salida": a.hora_salida.isoformat() if a.hora_salida else None,
            "tardanza_min": a.tardanza_min,
        }
        for a in asistencias_hoy_rows
    ]

    # ── Consultas por día de la semana actual ─────────────────────────────────
    lunes = hoy - timedelta(days=hoy.weekday())
    sem_ini, _ = _rango_local(lunes)
    _, sem_fin = _rango_local(lunes + timedelta(days=6))
    historias_semana = (
        db.query(HistoriaClinica.fecha)
        .filter(HistoriaClinica.fecha >= sem_ini, HistoriaClinica.fecha < sem_fin)
        .all()
    )
    conteo = [0] * 7
    for (f,) in historias_semana:
        if f is not None:
            conteo[f.astimezone(PERU_TZ).weekday()] += 1
    consultas_semana = [{"dia": DIAS[i], "consultas": conteo[i]} for i in range(7)]
    consultas_hoy = conteo[hoy.weekday()]

    # ── Cifras sueltas: ventas del día, del mes y totales generales ───────────
    # Son cinco números independientes. Pedirlos por separado son cinco viajes
    # a la base para traer cinco enteros; van en una sola consulta.
    # Las anuladas quedan fuera de TODOS los totales: si siguieran sumando,
    # anularlas no serviría de nada y la caja nunca cuadraría.
    def _suma_ventas(*condiciones):
        return (
            select(func.coalesce(func.sum(Venta.total), 0))
            .where(Venta.anulada.is_(False), *condiciones)
            .scalar_subquery()
        )

    ingresos_dia, ingresos_mes, ventas_mes, total_clientes, total_pacientes = db.execute(
        select(
            _suma_ventas(Venta.fecha >= hoy_ini, Venta.fecha < hoy_fin),
            _suma_ventas(Venta.fecha >= mes_ini),
            select(func.count(Venta.id))
            .where(Venta.anulada.is_(False), Venta.fecha >= mes_ini)
            .scalar_subquery(),
            select(func.count(Cliente.id)).scalar_subquery(),
            select(func.count(Paciente.id)).scalar_subquery(),
        )
    ).one()

    # ── Inventario: stock bajo, vencidos y por vencer ─────────────────────────
    # Las dos alertas salen de la misma tabla, así que se piden juntas y se
    # separan acá. Un producto puede estar en las dos listas a la vez.
    # Para vencimientos, 30 días alcanza para devolver al proveedor o rematar
    # antes de perderlo. Sin stock no hay nada que retirar, así que no se avisa.
    limite_venc = hoy + timedelta(days=30)
    con_alerta = (
        db.query(Producto)
        .filter(
            Producto.activo.is_(True),
            or_(
                Producto.stock <= Producto.stock_minimo,
                (Producto.fecha_vencimiento.isnot(None))
                & (Producto.fecha_vencimiento <= limite_venc)
                & (Producto.stock > 0),
            ),
        )
        .all()
    )

    stock_bajo = sorted(
        (p for p in con_alerta if p.stock <= p.stock_minimo),
        key=lambda p: p.stock,
    )
    stock_bajo_out = [
        {"id": p.id, "codigo": p.codigo, "nombre": p.nombre, "stock": p.stock, "stock_minimo": p.stock_minimo}
        for p in stock_bajo
    ]

    por_vencer = sorted(
        (
            p for p in con_alerta
            if p.fecha_vencimiento is not None
            and p.fecha_vencimiento <= limite_venc
            and p.stock > 0
        ),
        key=lambda p: p.fecha_vencimiento,
    )
    por_vencer_out = [
        {
            "id": p.id, "codigo": p.codigo, "nombre": p.nombre, "stock": p.stock,
            "lote": p.lote,
            "fecha_vencimiento": p.fecha_vencimiento.isoformat(),
            "dias": (p.fecha_vencimiento - hoy).days,
            "vencido": p.fecha_vencimiento < hoy,
        }
        for p in por_vencer
    ]

    # ── Distribución por especie ──────────────────────────────────────────────
    especies_rows = (
        db.query(Paciente.especie, func.count(Paciente.id))
        .group_by(Paciente.especie)
        .all()
    )
    especies_distribucion = [
        {"especie": especie or "Sin especificar", "cantidad": int(cant)}
        for especie, cant in especies_rows
    ]

    # ── Ingresos de la semana (últimos 7 días, por día) ───────────────────────
    # Antes esto hacía una consulta por cada día: siete viajes a la base solo
    # para dibujar el gráfico de la portada. Ahora se traen las ventas de la
    # semana de una vez y se reparten por día acá. Se agrupa en Python (y no con
    # un GROUP BY por fecha) para no tener que convertir zonas horarias en SQL:
    # el corte de día tiene que ser el mismo que usa el resto del panel.
    ingresos_semana_data: dict[int, float] = {i: 0.0 for i in range(7)}
    sem_fin = _rango_local(lunes + timedelta(days=6))[1]
    ventas_semana = (
        db.query(Venta.fecha, Venta.total)
        .filter(Venta.fecha >= sem_ini, Venta.fecha < sem_fin, Venta.anulada.is_(False))
        .all()
    )
    limites = [_rango_local(lunes + timedelta(days=i)) for i in range(7)]
    for fecha_venta, total in ventas_semana:
        for i, (ini, fin) in enumerate(limites):
            if ini <= fecha_venta < fin:
                ingresos_semana_data[i] += float(total or 0)
                break
    ingresos_semana = [
        {"dia": DIAS[i], "total": ingresos_semana_data[i]} for i in range(7)
    ]

    # ── Métodos de pago del mes ───────────────────────────────────────────────
    metodos_rows = (
        db.query(Venta.metodo_pago, func.count(Venta.id), func.coalesce(func.sum(Venta.total), 0))
        .filter(Venta.fecha >= mes_ini, Venta.anulada.is_(False))
        .group_by(Venta.metodo_pago)
        .all()
    )
    metodos_pago = [
        {"metodo": metodo or "efectivo", "cantidad": int(cant), "total": float(total)}
        for metodo, cant, total in metodos_rows
    ]

    # ── Vacunas con próxima dosis (recordatorios) ─────────────────────────────
    historias_vacunas = (
        db.query(HistoriaClinica)
        .options(joinedload(HistoriaClinica.paciente).joinedload(Paciente.cliente))
        .filter(HistoriaClinica.vacunas_items.isnot(None))
        .order_by(HistoriaClinica.fecha.desc())
        .all()
    )
    avisadas = _avisos_existentes(db)
    vacunas: list[dict] = []
    vistos: set[tuple[int, str]] = set()  # (paciente_id, vacuna) — solo el registro más reciente
    for h in con_vacunas_de_ficha(db, historias_vacunas):
        for item in (h.vacunas_items or []):
            # Nombre canónico: "triple", "Triple felina" y "trivalente" son la
            # misma vacuna, y contarlas aparte hacía que una mascota vacunada
            # apareciera como pendiente para siempre.
            nombre_vac = normalizar_vacuna((item.get("vacuna") or "").strip())
            prox = item.get("proxima_dosis")
            if not nombre_vac or not prox:
                continue
            clave = (h.paciente_id, nombre_vac.lower())
            if clave in vistos:
                continue
            vistos.add(clave)
            # Este es el panel de "por hacer" de la recepción: una vez avisado
            # el dueño, desaparece de aquí (Vacunación conserva el historial
            # completo, avisadas incluidas).
            if (h.paciente_id, nombre_vac.lower(), prox, "vacuna") in avisadas:
                continue
            fecha = _parse_fecha_libre(prox)
            pac = h.paciente
            vacunas.append({
                "paciente_id": h.paciente_id,
                "paciente": pac.nombre if pac else None,
                "especie": pac.especie if pac else None,
                "cliente_id": pac.cliente_id if pac else None,
                "propietario": pac.cliente.nombre if pac and pac.cliente else None,
                "telefono": pac.cliente.numero_whatsapp if pac and pac.cliente else None,
                "vacuna": nombre_vac,
                "tipo": "vacuna",
                "proxima_dosis": prox,
                "fecha": fecha.isoformat() if fecha else None,
                "vencida": bool(fecha and fecha < hoy),
            })

    # ── Desparasitaciones con próxima fecha ───────────────────────────────────
    # Misma bandeja: para recepción "a quién hay que llamar" es una sola lista,
    # no una por módulo.
    for reg in _antiparasitarios_pendientes(db):
        if (reg["paciente_id"], reg["vacuna"].lower(), reg["proxima_dosis"], "antiparasitario") in avisadas:
            continue
        vacunas.append(reg | {"vencida": bool(reg["fecha"] and reg["fecha"] < hoy.isoformat())})

    # Primero las que tienen fecha (más urgentes), luego las de texto libre
    vacunas.sort(key=lambda v: (v["fecha"] is None, v["fecha"] or ""))

    return {
        "citas_hoy": citas_hoy_out,
        "presentes": presentes,
        "consultas_semana": consultas_semana,
        "consultas_hoy": consultas_hoy,
        "ingresos_dia": float(ingresos_dia),
        "ingresos_mes": float(ingresos_mes),
        "ventas_mes": int(ventas_mes),
        "stock_bajo": stock_bajo_out,
        "por_vencer": por_vencer_out,
        "total_clientes": int(total_clientes),
        "total_pacientes": int(total_pacientes),
        "vacunas_proximas": vacunas,
        "especies_distribucion": especies_distribucion,
        "ingresos_semana": ingresos_semana,
        "metodos_pago": metodos_pago,
        "asistencias_hoy": asistencias_hoy,
    }


def _abonos(db: Session, ini, fin) -> list[PagoVenta]:
    """Abonos de deudas cobrados en el rango, de ventas que siguen vigentes."""
    return (
        db.query(PagoVenta)
        .join(Venta, PagoVenta.venta_id == Venta.id)
        .filter(PagoVenta.fecha >= ini, PagoVenta.fecha < fin, Venta.anulada.is_(False))
        .all()
    )


@router.get("/cierre-caja")
def cierre_caja(
    fecha: Optional[date] = Query(None, description="Día a cerrar (por defecto hoy)"),
    db: Session = Depends(get_db),
):
    """Arqueo del día: lo cobrado por método de pago y el estado del cierre.

    Las anuladas no suman a los totales, pero se listan igual: si desaparecieran
    de la vista, quien revisa la caja no entendería por qué falta un número de
    comprobante.
    """
    dia = fecha or hoy_peru()
    ini, fin = _rango_local(dia)

    todas = (
        db.query(Venta)
        .options(joinedload(Venta.cliente))
        .filter(Venta.fecha >= ini, Venta.fecha < fin)
        .order_by(Venta.fecha)
        .all()
    )
    ventas = [v for v in todas if not v.anulada]

    por_metodo = {m: {"total": 0.0, "cantidad": 0} for m in METODOS_PAGO}
    total = 0.0
    for v in ventas:
        m = v.metodo_pago if v.metodo_pago in por_metodo else "efectivo"
        por_metodo[m]["total"] += v.cobrado_al_vender
        por_metodo[m]["cantidad"] += 1
        total += v.cobrado_al_vender
    for abono in _abonos(db, ini, fin):
        m = abono.metodo_pago if abono.metodo_pago in por_metodo else "efectivo"
        por_metodo[m]["total"] += float(abono.monto)
        total += float(abono.monto)

    # Solo el efectivo se cuenta a mano: lo cobrado por tarjeta/Yape/Plin no
    # pasa por el cajón.
    efectivo_esperado = round(por_metodo["efectivo"]["total"], 2)

    cierre = db.query(CierreCaja).filter(CierreCaja.fecha == dia).first()

    return {
        "fecha": dia.isoformat(),
        "total": round(total, 2),
        "num_ventas": len(ventas),
        "efectivo_esperado": efectivo_esperado,
        "num_anuladas": len(todas) - len(ventas),
        "por_metodo": [
            {"metodo": m, "total": round(por_metodo[m]["total"], 2), "cantidad": por_metodo[m]["cantidad"]}
            for m in METODOS_PAGO
        ],
        "ventas": [
            {
                "id": v.id,
                "hora": v.fecha.isoformat(),
                "cliente": v.cliente.nombre if v.cliente else "Venta anónima",
                "metodo_pago": v.metodo_pago,
                "total": float(v.total),
                "anulada": bool(v.anulada),
                "motivo_anulacion": v.motivo_anulacion,
            }
            for v in todas
        ],
        "cierre": None if not cierre else {
            "efectivo_contado": float(cierre.efectivo_contado),
            "efectivo_esperado": float(cierre.efectivo_esperado),
            "diferencia": float(cierre.diferencia),
            "notas": cierre.notas,
            "cerrado_por": cierre.cerrado_por,
            "cerrado_en": cierre.cerrado_en,
        },
    }


class CierreCajaRequest(BaseModel):
    fecha: Optional[date] = None
    efectivo_contado: float = Field(..., ge=0, description="Lo que había en el cajón")
    notas: Optional[str] = Field(None, max_length=300)


@router.post("/cierre-caja", status_code=201)
def registrar_cierre_caja(
    payload: CierreCajaRequest,
    request: Request,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    """Registra el arqueo del día: cuánto efectivo había realmente.

    Guardar esto es lo que convierte el reporte en un cierre: queda constancia
    de quién contó, cuándo y si cuadró. Con varias personas manejando efectivo,
    esa constancia protege tanto a la dueña como a quien cerró la caja.
    """
    solo_admin(request)
    dia = payload.fecha or hoy_peru()

    if dia > hoy_peru():
        raise HTTPException(status_code=422, detail="No se puede cerrar la caja de un día futuro.")
    if db.query(CierreCaja).filter(CierreCaja.fecha == dia).first():
        raise HTTPException(
            status_code=409,
            detail=f"La caja del {dia.isoformat()} ya fue cerrada.",
        )

    ini, fin = _rango_local(dia)
    ventas = (
        db.query(Venta)
        .filter(Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
        .all()
    )
    cobros = [(v.metodo_pago, v.cobrado_al_vender) for v in ventas]
    cobros += [(a.metodo_pago, float(a.monto)) for a in _abonos(db, ini, fin)]
    efectivo_esperado = round(sum(m for metodo, m in cobros if (metodo or "efectivo") == "efectivo"), 2)
    total_dia = round(sum(m for _, m in cobros), 2)
    contado = round(float(payload.efectivo_contado), 2)

    cierre = CierreCaja(
        fecha=dia,
        efectivo_esperado=efectivo_esperado,
        efectivo_contado=contado,
        diferencia=round(contado - efectivo_esperado, 2),   # negativo = falta plata
        total_dia=total_dia,
        num_ventas=len(ventas),
        notas=(payload.notas or "").strip() or None,
        cerrado_por=usuario.usuario if usuario else None,
    )
    db.add(cierre)
    request.state.actividad_detalle = f"{dia.isoformat()} — diferencia S/ {cierre.diferencia}"
    db.commit()
    db.refresh(cierre)

    return {
        "fecha": dia.isoformat(),
        "efectivo_esperado": float(cierre.efectivo_esperado),
        "efectivo_contado": float(cierre.efectivo_contado),
        "diferencia": float(cierre.diferencia),
        "cerrado_por": cierre.cerrado_por,
        "cerrado_en": cierre.cerrado_en,
    }


@router.get("/reportes")
def reportes(
    desde: Optional[date] = Query(None, description="Fecha inicio YYYY-MM-DD"),
    hasta: Optional[date] = Query(None, description="Fecha fin YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    """Reportes para la administradora: top productos/servicios y atenciones por doctor."""
    hoy = hoy_peru()
    d_desde = desde or hoy.replace(day=1)
    d_hasta = hasta or hoy
    if d_desde > d_hasta or d_desde.year < 2000:
        raise HTTPException(status_code=422, detail="Revisa las fechas del periodo.")
    ini, _ = _rango_local(d_desde)
    _, fin = _rango_local(d_hasta)

    def _top(filtro_col):
        rows = (
            db.query(
                VentaItem.descripcion,
                func.coalesce(func.sum(VentaItem.cantidad), 0),
                func.coalesce(func.sum(VentaItem.cantidad * VentaItem.precio_unitario
                                       * (1 - VentaItem.descuento_pct / 100)), 0),
            )
            .join(Venta, VentaItem.venta_id == Venta.id)
            .filter(
                Venta.fecha >= ini, Venta.fecha < fin, filtro_col.isnot(None),
                Venta.anulada.is_(False),   # lo anulado no cuenta como vendido
            )
            .group_by(VentaItem.descripcion)
            .order_by(func.sum(VentaItem.cantidad).desc())
            .limit(15)
            .all()
        )
        return [{"nombre": n or "—", "cantidad": int(c), "monto": float(m)} for n, c, m in rows]

    top_productos = _top(VentaItem.producto_id)
    top_servicios = _top(VentaItem.servicio_id)

    doc_rows = (
        db.query(Usuario.nombre, func.count(HistoriaClinica.id))
        .join(HistoriaClinica, HistoriaClinica.veterinario_id == Usuario.id)
        .filter(HistoriaClinica.fecha >= ini, HistoriaClinica.fecha < fin)
        .group_by(Usuario.nombre)
        .order_by(func.count(HistoriaClinica.id).desc())
        .all()
    )
    atenciones_por_doctor = [{"doctor": n, "atenciones": int(c)} for n, c in doc_rows]

    total_ventas = (
        db.query(func.count(Venta.id))
        .filter(Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
        .scalar()
    )
    ingreso_total = (
        db.query(func.coalesce(func.sum(Venta.total), 0))
        .filter(Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
        .scalar()
    )

    # ── Comparación con el periodo anterior, del mismo largo ─────────────────
    # "S/ 7,000" no dice nada solo; "12 % más que los 30 días previos" sí.
    n_dias = (d_hasta - d_desde).days + 1
    ini_prev, _ = _rango_local(d_desde - timedelta(days=n_dias))

    def _cifras(a, b):
        ventas, ingreso = db.query(
            func.count(Venta.id), func.coalesce(func.sum(Venta.total), 0),
        ).filter(Venta.fecha >= a, Venta.fecha < b, Venta.anulada.is_(False)).one()
        consultas = db.query(func.count(HistoriaClinica.id)).filter(
            HistoriaClinica.fecha >= a, HistoriaClinica.fecha < b).scalar()
        nuevas = db.query(func.count(Paciente.id)).filter(
            Paciente.creado_en >= a, Paciente.creado_en < b).scalar()
        return {"ingreso": float(ingreso), "ventas": int(ventas),
                "ticket": round(float(ingreso) / ventas, 2) if ventas else 0.0,
                "consultas": int(consultas), "mascotas_nuevas": int(nuevas)}

    # ── Ingresos día por día (con los días sin ventas en cero) ───────────────
    # El día se corta en hora de Perú, igual que el resto del panel.
    dia_local = func.date(func.timezone("America/Lima", Venta.fecha))
    por_dia = {
        str(d): (float(t), int(n)) for d, t, n in
        db.query(dia_local, func.sum(Venta.total), func.count(Venta.id))
        .filter(Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
        .group_by(dia_local).all()
    }
    # Tope: un rango absurdo (año 0001) no puede armar un millón de filas.
    serie = [
        {"fecha": f, "total": por_dia.get(f, (0.0, 0))[0], "ventas": por_dia.get(f, (0.0, 0))[1]}
        for f in ((d_desde + timedelta(days=i)).isoformat() for i in range(min(max(n_dias, 0), 732)))
    ]
    metodos_pago = [
        {"metodo": m or "efectivo", "cantidad": int(n), "total": float(t)}
        for m, n, t in db.query(Venta.metodo_pago, func.count(Venta.id), func.sum(Venta.total))
        .filter(Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
        .group_by(Venta.metodo_pago).order_by(func.sum(Venta.total).desc()).all()
    ]

    # Lo que más ingresó, productos y servicios juntos (los `top_` de abajo van por cantidad)
    monto = func.sum(VentaItem.cantidad * VentaItem.precio_unitario * (1 - VentaItem.descuento_pct / 100))
    es_producto = VentaItem.producto_id.isnot(None)
    del_periodo = (Venta.fecha >= ini, Venta.fecha < fin, Venta.anulada.is_(False))
    top_por_monto = [
        {"nombre": n or "—", "tipo": "producto" if p else "servicio", "cantidad": int(c), "monto": float(m)}
        for n, p, c, m in db.query(VentaItem.descripcion, es_producto, func.sum(VentaItem.cantidad), monto)
        .join(Venta, VentaItem.venta_id == Venta.id).filter(*del_periodo)
        .group_by(VentaItem.descripcion, es_producto).order_by(monto.desc()).limit(5).all()
    ]
    items_vendidos = (
        db.query(func.coalesce(func.sum(VentaItem.cantidad), 0))
        .join(Venta, VentaItem.venta_id == Venta.id).filter(*del_periodo).scalar()
    )

    return {
        "desde": d_desde.isoformat(),
        "hasta": d_hasta.isoformat(),
        "dias": n_dias,
        "items_vendidos": int(items_vendidos),
        "top_por_monto": top_por_monto,
        "actual": _cifras(ini, fin),
        "anterior": _cifras(ini_prev, ini),
        "ingresos_por_dia": serie,
        "metodos_pago": metodos_pago,
        "total_ventas": int(total_ventas),
        "ingreso_total": float(ingreso_total),
        "top_productos": top_productos,
        "top_servicios": top_servicios,
        "atenciones_por_doctor": atenciones_por_doctor,
    }


@router.get("/vacunas")
def vacunas(db: Session = Depends(get_db)):
    """Consolidado de vacunación por paciente: última de cada vacuna, con su
    próxima dosis y estado (vencida / próxima / programada)."""
    hoy = hoy_peru()
    pronto = hoy + timedelta(days=30)
    historias = (
        db.query(HistoriaClinica)
        .options(joinedload(HistoriaClinica.paciente).joinedload(Paciente.cliente))
        .filter(HistoriaClinica.vacunas_items.isnot(None))
        .order_by(HistoriaClinica.fecha.desc())
        .limit(5000)  # tope defensivo; ya se ordena por fecha desc (las más recientes primero)
        .all()
    )
    avisadas = _avisos_existentes(db)
    out: list[dict] = []
    vistos: set[tuple[int, str]] = set()
    for h in con_vacunas_de_ficha(db, historias):
        for item in (h.vacunas_items or []):
            # Ver core/vacunas.py: el nombre escrito era la identidad de la
            # vacuna, así que las variantes de una misma nunca se agrupaban.
            nombre = normalizar_vacuna((item.get("vacuna") or "").strip())
            if not nombre:
                continue
            clave = (h.paciente_id, nombre.lower())
            if clave in vistos:
                continue
            vistos.add(clave)
            prox = item.get("proxima_dosis")
            fprox = _parse_fecha_libre(prox)
            estado = None
            if fprox:
                if fprox < hoy:
                    estado = "vencida"
                elif fprox <= pronto:
                    estado = "proxima"
                else:
                    estado = "programada"
            pac = h.paciente
            out.append({
                "paciente_id": h.paciente_id,
                "paciente": pac.nombre if pac else None,
                "especie": pac.especie if pac else None,
                "cliente_id": pac.cliente_id if pac else None,
                "propietario": pac.cliente.nombre if pac and pac.cliente else None,
                "telefono": pac.cliente.numero_whatsapp if pac and pac.cliente else None,
                "vacuna": nombre,
                "tipo": "vacuna",
                "fecha_aplicada": h.fecha.isoformat() if h.fecha else None,
                "proxima_dosis": prox,
                "fecha_proxima": fprox.isoformat() if fprox else None,
                "estado": estado,
                "avisado": bool(prox) and (h.paciente_id, nombre.lower(), prox, "vacuna") in avisadas,
            })

    # La desparasitación se sigue igual que una vacuna y se trabaja en la misma
    # pantalla: para recepción es la misma tarea, llamar al dueño.
    for reg in _antiparasitarios_pendientes(db):
        fprox = _parse_fecha_libre(reg["proxima_dosis"])
        estado = None
        if fprox:
            estado = "vencida" if fprox < hoy else ("proxima" if fprox <= pronto else "programada")
        out.append(reg | {
            "fecha_proxima": reg["fecha"],
            "estado": estado,
            "avisado": (reg["paciente_id"], reg["vacuna"].lower(), reg["proxima_dosis"], "antiparasitario") in avisadas,
        })

    orden = {"vencida": 0, "proxima": 1, "programada": 2, None: 3}
    out.sort(key=lambda v: (orden.get(v["estado"], 3), v["fecha_proxima"] or "9999-99-99"))
    return out


class VacunaAvisoRequest(BaseModel):
    paciente_id: int
    vacuna: str
    proxima_dosis: str
    tipo: str = "vacuna"


@router.post("/vacunas/avisar", status_code=201)
def marcar_vacuna_avisada(
    payload: VacunaAvisoRequest,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_actual),
):
    """Registra que ya se contactó al dueño por esta vacuna pendiente, para que
    deje de aparecer en el panel de recordatorios de la portada."""
    if not db.get(Paciente, payload.paciente_id):
        raise HTTPException(status_code=404, detail="Paciente no encontrado")
    aviso = VacunaAvisada(
        paciente_id=payload.paciente_id,
        vacuna=payload.vacuna.strip(),
        proxima_dosis=payload.proxima_dosis,
        # 'reactivacion': se le escribió a quien dejó de venir (ver /api/pacientes/inactivos)
        tipo=payload.tipo if payload.tipo in ("vacuna", "antiparasitario", "reactivacion") else "vacuna",
        avisado_por=usuario.usuario if usuario else None,
    )
    db.add(aviso)
    try:
        db.commit()
    except IntegrityError:
        # Ya estaba marcado (doble clic, dos pestañas): no es un error real.
        db.rollback()
    return {"ok": True}


@router.delete("/vacunas/avisar", status_code=204)
def deshacer_vacuna_avisada(
    paciente_id: int = Query(...),
    vacuna: str = Query(...),
    proxima_dosis: str = Query(...),
    tipo: str = Query("vacuna"),
    db: Session = Depends(get_db),
):
    """Deshace el aviso, por si se marcó por error."""
    db.query(VacunaAvisada).filter(
        VacunaAvisada.paciente_id == paciente_id,
        VacunaAvisada.vacuna == vacuna.strip(),
        VacunaAvisada.proxima_dosis == proxima_dosis,
        VacunaAvisada.tipo == tipo,
    ).delete()
    db.commit()
