/**
 * Catálogo con las pestañas de Volki: productos (varios, alimentos,
 * medicamentos) y servicios (varios, estética, procedimientos, complementarios).
 * Columnas: Código, Nombre, Precio unitario, IVA, Precio final, Etiquetas.
 */
import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Alert, Button, Flex, Input, Select, Space, Table, Tabs, Tag, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import {
  ArrowRightOutlined, CloseOutlined, DownloadOutlined, PlusOutlined, SearchOutlined, ThunderboltOutlined,
} from '@ant-design/icons'
import { api } from '../services/api'
import { useToast } from '../components/Toast'
import { useConfirmar } from '../components/Confirmar'
import { exportarCSV, exportarXLSX } from '../utils/exportUtils'
import Disposicion from '../components/consulta/Disposicion'
import ProductoModal from '../components/inventario/ProductoModal'
import EntradaIAModal from '../components/inventario/EntradaIAModal'
import ServicioModal, { type Servicio, type TipoServicio } from '../components/servicios/ServicioModal'
import ServiciosIAModal from '../components/servicios/ServiciosIAModal'
import { fmtMoneda, mensajeDe, precioNeto, type Producto } from '../components/inventario/tipos'

const { Text } = Typography

const PESTANAS = [
  { key: 'varios', label: 'Productos varios', categoria: 'accesorio' },
  { key: 'alimentos', label: 'Alimentos', categoria: 'comida' },
  { key: 'medicamentos', label: 'Medicamentos', categoria: 'medicamento' },
  { key: 'servicios', label: 'Servicios varios', servicio: 'varios' as TipoServicio },
  { key: 'estetica', label: 'Servicios de estética', servicio: 'estetica' as TipoServicio },
  { key: 'procedimientos', label: 'Procedimientos', servicio: 'procedimiento' as TipoServicio },
  { key: 'complementarios', label: 'M. Complementarios', servicio: 'complementario' as TipoServicio },
]

interface Fila {
  id: number
  codigo: string
  nombre: string
  /** Precio que se cobra (con IVA incluido). null = monto variable. */
  precio: number | null
  iva: number
  etiquetas: string[]
  tipo: string
  activo: boolean
}

export default function Productos() {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [params, setParams] = useSearchParams()
  const pestana = PESTANAS.find(p => p.key === params.get('tipo')) ?? PESTANAS[0]

  const [productos, setProductos] = useState<Producto[]>([])
  const [servicios, setServicios] = useState<Servicio[]>([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busqueda, setBusqueda] = useState('')
  const [etiquetas, setEtiquetas] = useState<string[]>([])

  // `null` = cerrado; `{}` = alta
  const [producto, setProducto] = useState<{ p: Producto | null } | null>(null)
  const [servicio, setServicio] = useState<{ s: Servicio | null } | null>(null)
  const [voz, setVoz] = useState(false)

  const cargar = useCallback(async () => {
    setError(null)
    try {
      const [p, s] = await Promise.all([
        api.get('/api/productos/?solo_activos=false'),
        api.get('/api/servicios/?solo_activos=false'),
      ])
      setProductos(Array.isArray(p) ? p : [])
      setServicios(Array.isArray(s) ? s : [])
    } catch (e) {
      setError(mensajeDe(e))
    } finally {
      setCargando(false)
    }
  }, [])
  useEffect(() => { cargar() }, [cargar])

  const esServicio = !!pestana.servicio
  const todas: Fila[] = esServicio
    ? servicios.filter(s => (s.tipo ?? 'varios') === pestana.servicio).map(s => ({
      id: s.id, codigo: s.codigo ?? '', nombre: s.nombre,
      precio: s.precio_variable || s.precio == null ? null : Number(s.precio),
      iva: s.iva_pct ?? 0, etiquetas: s.etiquetas ?? [], tipo: s.tipo_complementario ?? '', activo: s.activo,
    }))
    // Lo que no es comida ni medicamento (incluido lo que no tiene categoría) va a «Productos varios»
    : productos.filter(p => (pestana.key === 'varios'
      ? p.categoria !== 'comida' && p.categoria !== 'medicamento'
      : p.categoria === pestana.categoria)).map(p => ({
      id: p.id, codigo: p.codigo ?? '', nombre: p.nombre, precio: Number(p.precio),
      iva: p.iva_pct ?? 0, etiquetas: p.etiquetas ?? [], tipo: p.unidad ?? '', activo: p.activo,
    }))

  const term = busqueda.trim().toLowerCase()
  const filas = todas.filter(f =>
    (!term || f.nombre.toLowerCase().includes(term) || f.codigo.toLowerCase().includes(term)) &&
    (!etiquetas.length || etiquetas.some(e => f.etiquetas.includes(e))))
  const todasLasEtiquetas = [...new Set(todas.flatMap(f => f.etiquetas))].sort()

  const abrir = (id: number | null) => {
    if (esServicio) setServicio({ s: servicios.find(s => s.id === id) ?? null })
    else setProducto({ p: productos.find(p => p.id === id) ?? null })
  }

  const eliminar = async (f: Fila) => {
    if (!await confirmar({
      titulo: `Eliminar «${f.nombre}»`,
      mensaje: 'Se quitará del catálogo.',
      detalle: 'Si ya tiene ventas, el sistema no lo borra: desactívalo para dejar de ofrecerlo.',
      confirmarTexto: 'Eliminar',
    })) return
    try {
      await api.del(`/api/${esServicio ? 'servicios' : 'productos'}/${f.id}`)
      await cargar()
    } catch (e) {
      toast.error(mensajeDe(e))
    }
  }

  const unitario = (f: Fila) => (f.precio == null ? null : precioNeto(f.precio, f.iva))
  const conTipo = pestana.key === 'medicamentos' || pestana.key === 'complementarios'

  const columnas: TableColumnsType<Fila> = [
    { title: 'Código', dataIndex: 'codigo', render: (v: string) => v || '—' },
    {
      title: 'Nombre', dataIndex: 'nombre',
      render: (v: string, f) => <Space><Text strong>{v}</Text>{!f.activo && <Tag>Inactivo</Tag>}</Space>,
    },
    ...(conTipo ? [{ title: 'Tipo', dataIndex: 'tipo', render: (v: string) => v || '—' }] : []),
    { title: 'Precio unitario', key: 'unit', align: 'right', render: (_: unknown, f: Fila) => (f.precio == null ? 'Variable' : fmtMoneda(unitario(f)!)) },
    { title: 'IVA', dataIndex: 'iva', align: 'right', render: (v: number) => `${v}%` },
    { title: 'Precio final', dataIndex: 'precio', align: 'right', render: (v: number | null) => (v == null ? 'Variable' : <Text strong>{fmtMoneda(v)}</Text>) },
    { title: 'Etiquetas', dataIndex: 'etiquetas', render: (v: string[]) => v.map(e => <Tag key={e}>{e}</Tag>) },
    {
      title: '', key: 'acciones', align: 'right', width: 100,
      render: (_: unknown, f: Fila) => (
        <Flex justify="flex-end" onClick={e => e.stopPropagation()}>
          <Button type="text" icon={<ArrowRightOutlined />} aria-label={`Abrir ${f.nombre}`} onClick={() => abrir(f.id)} />
          <Button type="text" danger icon={<CloseOutlined />} aria-label={`Eliminar ${f.nombre}`} onClick={() => eliminar(f)} />
        </Flex>
      ),
    },
  ]

  const exportar = (formato: 'csv' | 'xlsx') => {
    if (!filas.length) { toast.error('No hay nada para exportar.'); return }
    const salir = formato === 'csv' ? exportarCSV : exportarXLSX
    salir(
      pestana.label,
      ['Código', 'Nombre', 'Precio unitario', 'IVA %', 'Precio final', 'Etiquetas'],
      filas.map(f => [f.codigo, f.nombre, unitario(f) ?? 'Variable', f.iva, f.precio ?? 'Variable', f.etiquetas.join(', ')]),
    )
  }

  // La entrada por voz crea servicios varios o productos del inventario
  const conVoz = !esServicio || pestana.servicio === 'varios'

  return (
    <Disposicion>
      <Tabs
        activeKey={pestana.key}
        onChange={k => { setParams({ tipo: k }, { replace: true }); setEtiquetas([]) }}
        items={PESTANAS.map(p => ({ key: p.key, label: p.label }))}
      />
      <Flex vertical gap={16}>
        <Flex justify="space-between" gap={12} wrap>
          <Flex gap={10} wrap>
            <Input allowClear value={busqueda} onChange={e => setBusqueda(e.target.value)} placeholder="Buscar…"
              suffix={<SearchOutlined />} style={{ width: 248 }} aria-label="Buscar en el catálogo" />
            <Select mode="multiple" allowClear placeholder="Etiquetas" aria-label="Filtrar por etiquetas" maxTagCount="responsive"
              style={{ width: 222 }} value={etiquetas} onChange={setEtiquetas}
              options={todasLasEtiquetas.map(e => ({ value: e, label: e }))} />
          </Flex>
          <Space wrap>
            {conVoz && <Button icon={<ThunderboltOutlined />} onClick={() => setVoz(true)}>Por voz o texto</Button>}
            <Button type="link" icon={<PlusOutlined />} iconPlacement="end" onClick={() => abrir(null)}>Nuevo</Button>
          </Space>
        </Flex>
        {error && <Alert type="error" showIcon title={error} action={<Button size="small" onClick={cargar}>Reintentar</Button>} />}
        <Table
          rowKey="id" size="middle" columns={columnas} dataSource={filas} loading={cargando} scroll={{ x: 'max-content' }}
          rowClassName="fila-clic" onRow={f => ({ onClick: () => abrir(f.id) })}
          pagination={{ pageSize: 20, hideOnSinglePage: true, showSizeChanger: false, align: 'end' }}
          locale={{ emptyText: term || etiquetas.length ? 'Sin resultados.' : 'Aún no hay nada en esta lista. Usa «Nuevo».' }}
        />
        <Flex gap={8} wrap>
          <Button icon={<DownloadOutlined />} onClick={() => exportar('csv')}>Exportar .csv</Button>
          <Button icon={<DownloadOutlined />} onClick={() => exportar('xlsx')}>Exportar .xlsx</Button>
        </Flex>
      </Flex>

      {producto && (
        <ProductoModal producto={producto.p} categoria={pestana.categoria} onCerrar={() => setProducto(null)}
          onGuardado={async () => { await cargar(); setProducto(null) }} />
      )}
      {servicio && (
        <ServicioModal servicio={servicio.s} tipo={pestana.servicio} onCerrar={() => setServicio(null)}
          onGuardado={async () => { await cargar(); setServicio(null) }} />
      )}
      {voz && (esServicio
        ? <ServiciosIAModal onCerrar={() => setVoz(false)} onAplicado={() => { setVoz(false); cargar() }} />
        : <EntradaIAModal onCerrar={() => setVoz(false)} onAplicado={() => { setVoz(false); cargar() }} />)}
    </Disposicion>
  )
}
