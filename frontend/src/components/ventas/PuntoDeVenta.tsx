/**
 * Editor de venta con la distribución de Volki: «Venta anónima | Asociar
 * cliente», buscador de producto o servicio con cantidad y descuento, tabla
 * Paciente · Ítem · Cantidad · Precio unitario · Descuento (%) · Total,
 * descuento general, «Discriminar IVA», y «Guardar borrador» / «Finalizar venta».
 */
import { useEffect, useState } from 'react'
import {
  Alert, Button, Empty, Flex, Grid, InputNumber, Modal, Segmented, Select, Switch, Table, Typography,
} from 'antd'
import type { TableColumnsType } from 'antd'
import { CloseOutlined, FileTextOutlined, PlusOutlined, SaveOutlined, SearchOutlined } from '@ant-design/icons'
import { api } from '../../services/api'
import { aCentimos, calcularTotales } from '../../utils/dinero'
import {
  METODOS_PAGO, fmtMoneda, mensajeDe, type Borrador, type ClienteInfo, type LineaVenta, type Venta,
} from './tipos'

const { Text } = Typography

export interface ProductoVenta { id: number; nombre: string; codigo?: string | null; codigo_barras?: string | null; precio: number | string; stock: number; iva_pct?: number }
export interface ServicioVenta { id: number; nombre: string; codigo?: string | null; precio: number | string | null; precio_variable: boolean; iva_pct?: number }
interface Mascota { id: number; nombre: string }
interface ClienteBusqueda { id: number; nombre: string; dni?: string | null; telefono?: string | null }

const etiquetaCliente = (c: { nombre: string; dni?: string | null }) => `${c.nombre}${c.dni ? ` (${c.dni})` : ''}`
const totalLinea = (l: LineaVenta) => calcularTotales([l]).total

export default function PuntoDeVenta({ productos, servicios, clienteInicialId, borrador, onCerrar, onRegistrada, onBorrador }: {
  productos: ProductoVenta[]
  servicios: ServicioVenta[]
  clienteInicialId?: string
  /** Venta a medio armar que se está retomando. */
  borrador?: Borrador | null
  onCerrar: () => void
  onRegistrada: (venta: Venta, cliente: ClienteInfo | null) => Promise<void>
  onBorrador: () => Promise<void>
}) {
  const ancho = Grid.useBreakpoint().md !== false
  const idInicial = borrador?.cliente_id ?? (clienteInicialId ? Number(clienteInicialId) : null)
  const [modo, setModo] = useState<'anonima' | 'cliente'>(borrador && !borrador.cliente_id ? 'anonima' : 'cliente')
  const [cliente, setCliente] = useState<ClienteBusqueda | null>(null)
  const [mascotas, setMascotas] = useState<Mascota[]>([])
  const [busqCli, setBusqCli] = useState('')
  const [resultados, setResultados] = useState<ClienteBusqueda[]>([])
  const [buscando, setBuscando] = useState(false)

  // Al retomar un borrador, el precio y el stock son los de HOY (es lo que cobrará el servidor)
  const [lineas, setLineas] = useState<LineaVenta[]>(() => (borrador?.datos.lineas ?? []).flatMap(l => {
    const p = l.tipo === 'producto' ? productos.find(x => x.id === l.id) : undefined
    const s = l.tipo === 'servicio' ? servicios.find(x => x.id === l.id) : undefined
    const art = p ?? s
    if (!art) return []
    return [{ ...l, precio: s?.precio_variable ? l.precio : Number(art.precio), iva: art.iva_pct ?? 0, stock: p?.stock ?? null }]
  }))
  const [elegido, setElegido] = useState<string | null>(null)
  const [cantidad, setCantidad] = useState(1)
  const [descLinea, setDescLinea] = useState(0)
  const [descuento, setDescuento] = useState<number | null>(borrador?.datos.descuento ?? null)
  const [metodoPago, setMetodoPago] = useState(borrador?.datos.metodoPago ?? 'efectivo')
  const [pagado, setPagado] = useState<number | null>(null)
  const [discriminar, setDiscriminar] = useState(false)
  const [guardando, setGuardando] = useState<'borrador' | 'venta' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const cargarMascotas = (id: number) => {
    api.get(`/api/clientes/${id}/pacientes/`)
      .then((m: unknown) => setMascotas(Array.isArray(m) ? m as Mascota[] : []))
      .catch(() => setMascotas([]))
  }

  useEffect(() => {
    if (!idInicial) return
    api.get(`/api/clientes/${idInicial}`)
      .then((c: ClienteBusqueda) => { setCliente(c); cargarMascotas(c.id) })
      .catch(() => setCliente({ id: idInicial, nombre: `Cliente #${idInicial}` }))
  }, [idInicial])

  useEffect(() => {
    const q = busqCli.trim()
    if (!q) return
    const t = setTimeout(() => {
      setBuscando(true)
      api.get(`/api/clientes/?q=${encodeURIComponent(q)}&limit=12`)
        .then((res: unknown) => setResultados(Array.isArray(res) ? res as ClienteBusqueda[] : []))
        .catch(() => setResultados([]))
        .finally(() => setBuscando(false))
    }, 350)
    return () => clearTimeout(t)
  }, [busqCli])

  const quitarCliente = () => {
    setCliente(null); setMascotas([]); setPagado(null)
    setLineas(ls => ls.map(l => ({ ...l, paciente_id: undefined })))
  }
  const elegirCliente = (id: number) => {
    const c = resultados.find(x => x.id === id)
    if (!c) return
    quitarCliente(); setCliente(c); setBusqCli(''); setResultados([]); cargarMascotas(c.id)
  }
  const cambiarModo = (m: 'anonima' | 'cliente') => { setModo(m); if (m === 'anonima') quitarCliente() }

  const enCarrito = (tipo: string, id: number) => lineas.filter(l => l.tipo === tipo && l.id === id).reduce((s, l) => s + l.cantidad, 0)
  const opciones = [
    {
      label: 'Productos',
      options: productos.map(p => ({
        value: `producto-${p.id}`, disabled: p.stock - enCarrito('producto', p.id) <= 0,
        buscar: `${p.nombre} ${p.codigo ?? ''} ${p.codigo_barras ?? ''}`.toLowerCase(),
        label: `${p.nombre} — ${fmtMoneda(p.precio)} · stock ${p.stock}`,
      })),
    },
    {
      label: 'Servicios',
      options: servicios.map(s => ({
        value: `servicio-${s.id}`, disabled: false, buscar: `${s.nombre} ${s.codigo ?? ''}`.toLowerCase(),
        label: `${s.nombre} — ${s.precio_variable ? 'monto variable' : fmtMoneda(s.precio ?? 0)}`,
      })),
    },
  ]

  const agregar = () => {
    if (!elegido) { setError('Busca un producto o servicio.'); return }
    const [tipo, idTexto] = elegido.split('-') as ['producto' | 'servicio', string]
    const id = Number(idTexto)
    const p = tipo === 'producto' ? productos.find(x => x.id === id) : undefined
    const s = tipo === 'servicio' ? servicios.find(x => x.id === id) : undefined
    const art = p ?? s
    if (!art) return
    if (p && enCarrito('producto', id) + cantidad > p.stock) { setError(`Solo hay ${p.stock} de «${p.nombre}».`); return }
    setLineas(ls => [...ls, {
      key: `${elegido}-${Date.now()}`, tipo, id, nombre: art.nombre, cantidad, descuento: descLinea,
      precio: s?.precio_variable ? '' : Number(art.precio), precio_variable: !!s?.precio_variable,
      stock: p?.stock ?? null, iva: art.iva_pct ?? 0,
      paciente_id: mascotas.length === 1 ? mascotas[0].id : undefined,
    }])
    setElegido(null); setCantidad(1); setDescLinea(0); setError(null)
  }
  const cambiar = (key: string, cambios: Partial<LineaVenta>) =>
    setLineas(ls => ls.map(l => (l.key === key ? { ...l, ...cambios } : l)))

  const { subtotal, pct, descuento: descuentoMonto, total } = calcularTotales(lineas, descuento ?? '')
  // IVA incluido en los precios: se separa línea por línea y se le aplica el descuento general
  const iva = aCentimos(lineas.reduce((s, l) => s + (totalLinea(l) * l.iva) / (100 + l.iva), 0) * (1 - pct / 100))
  const deuda = pagado != null && pagado < total ? aCentimos(total - pagado) : 0

  const guardarBorrador = async () => {
    if (!lineas.length) { setError('Agrega al menos un producto o servicio.'); return }
    setGuardando('borrador'); setError(null)
    try {
      const cuerpo = { cliente_id: cliente?.id ?? null, total, datos: { lineas, descuento, metodoPago } }
      if (borrador) await api.put(`/api/ventas/borradores/${borrador.id}`, cuerpo)
      else await api.post('/api/ventas/borradores', cuerpo)
      await onBorrador()
    } catch (e) {
      setError(mensajeDe(e)); setGuardando(null)
    }
  }

  const finalizar = async () => {
    if (modo === 'cliente' && !cliente) { setError('Selecciona un cliente o elige «Venta anónima».'); return }
    if (!lineas.length) { setError('Agrega al menos un producto o servicio.'); return }
    const sinMonto = lineas.find(l => l.precio_variable && !(Number(l.precio) > 0))
    if (sinMonto) { setError(`Ingresa el monto para «${sinMonto.nombre}».`); return }
    setGuardando('venta'); setError(null)
    try {
      const venta: Venta = await api.post('/api/ventas/', {
        cliente_id: cliente?.id ?? null,
        metodo_pago: metodoPago,
        descuento_pct: pct,
        ...(deuda > 0 ? { monto_pagado: pagado } : {}),
        items: lineas.map(l => ({
          ...(l.tipo === 'producto' ? { producto_id: l.id } : { servicio_id: l.id }),
          cantidad: l.cantidad, descuento_pct: l.descuento, paciente_id: l.paciente_id ?? null,
          ...(l.precio_variable ? { precio: Number(l.precio) } : {}),
        })),
      })
      // La venta ya quedó: si no se puede borrar el borrador, no es motivo para mostrar un error
      if (borrador) await api.del(`/api/ventas/borradores/${borrador.id}`).catch(() => {})
      await onRegistrada(venta, cliente)
    } catch (e) {
      setError(mensajeDe(e)); setGuardando(null)
    }
  }

  const numero = (valor: number | null, al: (v: number | null) => void, nombre: string, extra: object = {}) => (
    <InputNumber<number> min={0} value={valor} onChange={al} aria-label={nombre} style={{ width: 90 }} {...extra} />
  )

  const columnas: TableColumnsType<LineaVenta> = [
    {
      title: 'Paciente', key: 'paciente', width: 150,
      render: (_, l) => (
        <Select allowClear size="small" style={{ width: 140 }} placeholder="—" aria-label={`Paciente de ${l.nombre}`}
          disabled={!mascotas.length} value={l.paciente_id}
          options={mascotas.map(m => ({ value: m.id, label: m.nombre }))}
          onChange={(v?: number) => cambiar(l.key, { paciente_id: v })} />
      ),
    },
    { title: 'Ítem', dataIndex: 'nombre' },
    {
      title: 'Cantidad', key: 'cant',
      render: (_, l) => numero(l.cantidad, v => cambiar(l.key, { cantidad: v || 1 }), `Cantidad de ${l.nombre}`,
        { min: 1, precision: 0, max: l.stock ?? undefined, size: 'small' }),
    },
    {
      title: 'Precio unitario', key: 'precio', align: 'right',
      render: (_, l) => (l.precio_variable
        ? numero(l.precio === '' ? null : l.precio, v => cambiar(l.key, { precio: v ?? '' }), `Monto de ${l.nombre}`,
          { precision: 2, size: 'small', placeholder: 'Monto' })
        : fmtMoneda(l.precio)),
    },
    {
      title: 'Descuento (%)', key: 'desc',
      render: (_, l) => numero(l.descuento, v => cambiar(l.key, { descuento: v ?? 0 }), `Descuento de ${l.nombre}`,
        { max: 100, size: 'small' }),
    },
    { title: 'Total', key: 'total', align: 'right', render: (_, l) => <Text strong>{fmtMoneda(totalLinea(l))}</Text> },
    {
      title: '', key: 'quitar', width: 40,
      render: (_, l) => (
        <Button type="text" danger size="small" icon={<CloseOutlined />} aria-label={`Quitar ${l.nombre}`}
          onClick={() => setLineas(ls => ls.filter(x => x.key !== l.key))} />
      ),
    },
  ]

  const fila = (texto: React.ReactNode, valor: React.ReactNode) => (
    <Flex justify="space-between" align="center" gap={12}>{texto}{valor}</Flex>
  )

  return (
    <Modal open onCancel={onCerrar} destroyOnHidden width={ancho ? 960 : undefined} mask={{ closable: false }}
      title={borrador ? 'Venta borrador' : 'Nueva venta'}
      footer={[
        <Button key="b" icon={<SaveOutlined />} loading={guardando === 'borrador'} disabled={!!guardando} onClick={guardarBorrador}>
          Guardar borrador
        </Button>,
        <Button key="ok" type="primary" icon={<FileTextOutlined />} loading={guardando === 'venta'} disabled={!!guardando} onClick={finalizar}>
          Finalizar venta
        </Button>,
      ]}>
      <Flex vertical gap={14} style={{ paddingTop: 8 }}>
        <Flex gap={12} wrap align="center">
          <Segmented<'anonima' | 'cliente'> value={modo} onChange={cambiarModo}
            options={[{ value: 'anonima', label: 'Venta anónima' }, { value: 'cliente', label: 'Asociar cliente' }]} />
          {modo === 'cliente' && (cliente ? (
            <Flex gap={4} align="center">
              <Text strong>{etiquetaCliente(cliente)}</Text>
              <Button type="link" size="small" onClick={quitarCliente}>Cambiar</Button>
            </Flex>
          ) : (
            <Select showSearch filterOption={false} placeholder="Buscar cliente por documento o nombre…" aria-label="Cliente"
              style={{ minWidth: 300 }} loading={buscando} suffixIcon={<SearchOutlined />}
              value={null} searchValue={busqCli} onSearch={setBusqCli} onChange={elegirCliente}
              notFoundContent={busqCli.trim() ? (buscando ? 'Buscando…' : 'Sin coincidencias') : 'Escribe para buscar'}
              options={busqCli.trim() ? resultados.map(c => ({ value: c.id, label: etiquetaCliente(c) })) : []} />
          ))}
        </Flex>

        <Flex gap={8} wrap align="flex-end">
          <Select showSearch allowClear value={elegido} onChange={(v: string | undefined) => setElegido(v ?? null)}
            placeholder="Buscar producto o servicio" aria-label="Buscar producto o servicio"
            style={{ flex: 1, minWidth: 240 }} options={opciones}
            filterOption={(entrada, op) => ((op as { buscar?: string })?.buscar ?? '').includes(entrada.toLowerCase())} />
          <Flex vertical><Text type="secondary" style={{ fontSize: 12 }}>Cantidad</Text>
            {numero(cantidad, v => setCantidad(v || 1), 'Cantidad', { min: 1, precision: 0 })}
          </Flex>
          <Flex vertical><Text type="secondary" style={{ fontSize: 12 }}>Descuento (%)</Text>
            {numero(descLinea, v => setDescLinea(v ?? 0), 'Descuento del ítem', { max: 100 })}
          </Flex>
          <Button icon={<PlusOutlined />} onClick={agregar}>Agregar</Button>
        </Flex>

        <Table<LineaVenta> rowKey="key" size="small" pagination={false} columns={columnas} dataSource={lineas}
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Agrega productos o servicios" /> }} />

        <Flex justify="space-between" align="flex-start" gap={24} wrap>
          <Flex vertical gap={10} style={{ minWidth: 320 }}>
            <div>
              <Text type="secondary" style={{ fontSize: 12 }}>Método de pago</Text>
              <Segmented block value={metodoPago} onChange={v => setMetodoPago(String(v))} options={METODOS_PAGO} />
            </div>
            {cliente && fila(<Text>Paga ahora</Text>,
              numero(pagado, setPagado, 'Monto que paga ahora', { precision: 2, max: total, placeholder: 'Todo', style: { width: 120 } }))}
            {deuda > 0 && <Text type="danger">Queda debiendo {fmtMoneda(deuda)}</Text>}
          </Flex>
          <Flex vertical gap={6} style={{ minWidth: 260 }}>
            {fila(<Text>Descuento general (%)</Text>, numero(descuento, setDescuento, 'Descuento general', { max: 100, placeholder: '0' }))}
            {fila(<Text>Discriminar IVA</Text>, <Switch checked={discriminar} onChange={setDiscriminar} aria-label="Discriminar IVA" />)}
            {fila(<Text type="secondary">Subtotal</Text>, <Text type="secondary">{fmtMoneda(subtotal)}</Text>)}
            {pct > 0 && fila(<Text type="danger">Descuento ({pct}%)</Text>, <Text type="danger">− {fmtMoneda(descuentoMonto)}</Text>)}
            {discriminar && fila(<Text type="secondary">Base imponible</Text>, <Text type="secondary">{fmtMoneda(total - iva)}</Text>)}
            {discriminar && fila(<Text type="secondary">IVA</Text>, <Text type="secondary">{fmtMoneda(iva)}</Text>)}
            {fila(<Text strong>Total</Text>, <span style={{ fontSize: 22, fontWeight: 500 }}>{fmtMoneda(total)}</span>)}
          </Flex>
        </Flex>

        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}
