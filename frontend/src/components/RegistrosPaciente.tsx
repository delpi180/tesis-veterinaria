/**
 * Pestañas de la ficha (Vacunas, Antiparasitarios, Estética, M. Complementarios
 * y Peso) con las mismas columnas y los mismos campos que Volki
 * (docs/VOLKI_CAMPOS.md): tabla + «Nuevo» que abre el formulario.
 */
import CampoFecha from './CampoFecha'
import ElegirArchivo from './ElegirArchivo'
import { useCallback, useEffect, useState } from 'react'
import { Alert, AutoComplete, Button, Col, Empty, Flex, Input, InputNumber, Modal, Row, Skeleton, Table, Tooltip, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import { DeleteOutlined, PaperClipOutlined, PlusOutlined } from '@ant-design/icons'
import { api, authHeaders } from '../services/api'
import { useToast } from './Toast'
import { useConfirmar } from './Confirmar'
import TablaProductos from './consulta/TablaProductos'
import type { ProductoInventario } from './consulta/TablaProductos'
import { hoyISOPeru } from '@src/utils/historiaClinica'
import type { ItemProductoAplicado } from '@src/utils/historiaClinica'
import { ESTADO } from '@src/core/color'

const { Text } = Typography
const BASE_URL = import.meta.env.VITE_API_URL ?? ''

export type TipoRegistro = 'vacuna' | 'antiparasitario' | 'estetica' | 'complementario' | 'peso'

interface Documento { id: number; nombre: string }
export interface Registro {
  id: number; tipo: TipoRegistro; fecha: string
  producto?: string | null; notas?: string | null; proxima_fecha?: string | null
  cantidad?: number | null; lote?: string | null; validez_dias?: number | null; peso_kg?: number | null
  documentos?: Documento[]
  laboratorio?: string | null
}

/** Fila que viene de una consulta (vacuna o peso anotados allí): se ve, pero se corrige en la consulta. */
export interface FilaDeConsulta {
  fecha: string
  producto?: string | null
  proxima_fecha?: string | null
  peso_kg?: number | null
}

type Fila = Partial<Registro> & { clave: string; fecha: string; deConsulta?: boolean }

interface FormRegistro {
  fecha: string; producto: string; cantidad: number | null; lote: string
  validez_dias: number | null; peso_kg: number | null; notas: string; laboratorio: string
}

const CONFIG: Record<TipoRegistro, {
  titulo: string; etiqueta: string; catalogo?: string
  conCantidad?: boolean; conLote?: boolean; conValidez?: boolean; conProductos?: boolean; conArchivo?: boolean
}> = {
  vacuna: { titulo: 'Detalle de vacunación', etiqueta: 'Vacuna', catalogo: 'vacunas', conCantidad: true, conLote: true, conValidez: true, conProductos: true },
  antiparasitario: { titulo: 'Detalle de desparasitación', etiqueta: 'Antiparasitario', catalogo: 'antiparasitarios', conCantidad: true, conValidez: true, conProductos: true },
  estetica: { titulo: 'Detalle de atención', etiqueta: 'Servicio', conValidez: true, conProductos: true },
  complementario: { titulo: 'Detalle de método complementario', etiqueta: 'Método', conArchivo: true, conProductos: true },
  peso: { titulo: 'Nuevo peso', etiqueta: 'Peso' },
}

const mensajeDe = (e: unknown) => (e instanceof Error ? e.message : 'Ocurrió un error.')
const fmtFecha = (iso: string) => new Date(iso + (iso.length === 10 ? 'T00:00:00' : '')).toLocaleDateString('es-PE', {
  day: '2-digit', month: 'short', year: 'numeric', timeZone: iso.length === 10 ? undefined : 'America/Lima',
})
const vacio = (): FormRegistro => ({
  fecha: hoyISOPeru(), producto: '', cantidad: null, lote: '', validez_dias: null, peso_kg: null, notas: '', laboratorio: '',
})

interface EntradaCatalogo { nombre: string; intervalo_dias?: number | null; tipo?: string; laboratorio?: string | null }

export default function RegistrosPaciente({ pacienteId, tipo, deConsultas = [], onCambio }: {
  pacienteId: number | string
  tipo: TipoRegistro
  deConsultas?: FilaDeConsulta[]
  /** Avisa a la ficha para que actualice la línea de tiempo. */
  onCambio?: () => void
}) {
  const cfg = CONFIG[tipo]
  const confirmar = useConfirmar()
  const toast = useToast()

  const [items, setItems] = useState<Registro[]>([])
  const [cargando, setCargando] = useState(true)
  const [abierto, setAbierto] = useState(false)
  const [form, setForm] = useState<FormRegistro>(vacio)
  const [aplicados, setAplicados] = useState<ItemProductoAplicado[]>([])
  const [archivo, setArchivo] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)
  const [catalogo, setCatalogo] = useState<EntradaCatalogo[]>([])
  const [productos, setProductos] = useState<ProductoInventario[]>([])

  const cargar = useCallback(async () => {
    setCargando(true)
    try {
      setItems(await api.get(`/api/pacientes/${pacienteId}/registros/?tipo=${tipo}`))
    } catch (e) {
      toast.error(mensajeDe(e))
    } finally {
      setCargando(false)
    }
  }, [pacienteId, tipo, toast])
  useEffect(() => { if (pacienteId) cargar() }, [pacienteId, cargar])

  // Catálogo e inventario se piden recién al abrir el formulario
  useEffect(() => {
    if (!abierto) return
    if (cfg.catalogo) {
      api.get(`/api/catalogos/${cfg.catalogo}`)
        .then((c: EntradaCatalogo[]) => setCatalogo(Array.isArray(c) ? c : []))
        .catch(() => setCatalogo([]))
    }
    // Los métodos son los que se cargaron en Productos → M. Complementarios
    if (tipo === 'complementario') {
      api.get('/api/servicios/')
        .then((s: EntradaCatalogo[]) => setCatalogo(Array.isArray(s) ? s.filter(x => x.tipo === 'complementario') : []))
        .catch(() => setCatalogo([]))
    }
    if (cfg.conProductos) {
      api.get('/api/productos/?limit=2000')
        .then((p: ProductoInventario[]) => setProductos(Array.isArray(p) ? p : []))
        .catch(() => setProductos([]))
    }
  }, [abierto, cfg, tipo])

  const cambiar = (cambios: Partial<FormRegistro>) => setForm(f => ({ ...f, ...cambios }))
  const abrir = () => { setForm(vacio()); setAplicados([]); setArchivo(null); setError(null); setAbierto(true) }

  // Al elegir del catálogo se propone la validez habitual; se puede corregir
  const elegir = (nombre: string) => {
    const entrada = catalogo.find(c => c.nombre === nombre)
    cambiar({
      producto: nombre,
      ...(entrada?.intervalo_dias ? { validez_dias: entrada.intervalo_dias } : {}),
      ...(entrada?.laboratorio ? { laboratorio: entrada.laboratorio } : {}),
    })
  }

  const falta = (): string | null => {
    if (!form.fecha) return 'Pon la fecha.'
    if (tipo === 'peso') return form.peso_kg ? null : 'Pon el peso.'
    if (!form.producto.trim()) return `Completa el campo «${cfg.etiqueta}».`
    if (cfg.conCantidad && !form.cantidad) return 'Pon la cantidad aplicada.'
    return null
  }

  const guardar = async () => {
    const aviso = falta()
    if (aviso) { setError(aviso); return }
    setGuardando(true); setError(null)
    try {
      const nuevo: Registro = await api.post(`/api/pacientes/${pacienteId}/registros/`, {
        tipo, fecha: form.fecha,
        producto: form.producto.trim() || null,
        notas: form.notas.trim() || null,
        cantidad: form.cantidad,
        lote: form.lote.trim() || null,
        validez_dias: form.validez_dias,
        peso_kg: form.peso_kg,
        productos_aplicados: aplicados.length ? aplicados : null,
        laboratorio: form.laboratorio.trim() || null,
      })
      if (cfg.conArchivo && archivo) {
        const fd = new FormData()
        fd.append('archivo', archivo)
        const res = await fetch(`${BASE_URL}/api/pacientes/${pacienteId}/registros/${nuevo.id}/documento`, {
          method: 'POST', body: fd, headers: authHeaders(),
        })
        if (!res.ok) {
          const b = await res.json().catch(() => ({}))
          toast.error(b?.detail ?? 'El registro se guardó, pero el archivo no se pudo adjuntar.')
        }
      }
      setAbierto(false)
      toast.success('Registro agregado.')
      await cargar()
      onCambio?.()
    } catch (e) {
      setError(mensajeDe(e))
    } finally {
      setGuardando(false)
    }
  }

  const abrirDocumento = async (doc: Documento) => {
    try {
      const res = await fetch(`${BASE_URL}/api/pacientes/${pacienteId}/documentos/${doc.id}/descargar`, { headers: authHeaders() })
      if (!res.ok) throw new Error(`No se pudo abrir (HTTP ${res.status})`)
      const url = URL.createObjectURL(await res.blob())
      window.open(url, '_blank', 'noopener')
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (e) {
      toast.error(mensajeDe(e))
    }
  }

  const eliminar = async (fila: Fila) => {
    if (!await confirmar({
      titulo: 'Eliminar registro',
      mensaje: 'Se borrará este registro clínico y los archivos que tenga adjuntos.',
      detalle: 'No se puede deshacer.',
      confirmarTexto: 'Eliminar',
    })) return
    try {
      await api.del(`/api/pacientes/${pacienteId}/registros/${fila.id}`)
      toast.success('Registro eliminado.')
      await cargar()
      onCambio?.()
    } catch (e) {
      toast.error(mensajeDe(e))
    }
  }

  const filas: Fila[] = [
    ...items.map(r => ({ ...r, clave: `r${r.id}` })),
    ...deConsultas.map((c, i) => ({ ...c, clave: `c${i}`, deConsulta: true })),
  ].sort((a, b) => b.fecha.slice(0, 10).localeCompare(a.fecha.slice(0, 10)))

  const colFecha = { title: 'Fecha', key: 'fecha', render: (_: unknown, f: Fila) => <Text style={{ whiteSpace: 'nowrap' }}>{fmtFecha(f.fecha)}</Text> }
  const colProducto = (title: string) => ({
    title, key: 'producto', render: (_: unknown, f: Fila) => <Text strong>{f.producto || '—'}</Text>,
  })
  const colValido = (title: string) => ({
    title, key: 'valido', render: (_: unknown, f: Fila) => {
      if (!f.proxima_fecha) return <Text type="secondary">—</Text>
      const vencida = f.proxima_fecha < hoyISOPeru()
      return <Text style={{ whiteSpace: 'nowrap', color: vencida ? ESTADO.peligro : undefined }}>{fmtFecha(f.proxima_fecha)}</Text>
    },
  })
  const colRecordatorio = {
    title: 'Recordatorio', key: 'recordatorio',
    render: (_: unknown, f: Fila) => <Text type="secondary">{f.proxima_fecha ? 'Sí' : '—'}</Text>,
  }
  const colAcciones = {
    title: '', key: 'acc', align: 'right' as const,
    render: (_: unknown, f: Fila) => (
      <Flex justify="flex-end" align="center" gap={4}>
        {(f.documentos || []).map(doc => (
          <Tooltip key={doc.id} title={doc.nombre}>
            <Button type="text" icon={<PaperClipOutlined />} aria-label={`Ver ${doc.nombre}`} onClick={() => abrirDocumento(doc)} />
          </Tooltip>
        ))}
        {f.deConsulta
          ? <Text type="secondary" style={{ fontSize: 12 }}>De consulta</Text>
          : <Tooltip title="Eliminar"><Button type="text" danger icon={<DeleteOutlined />} aria-label="Eliminar registro" onClick={() => eliminar(f)} /></Tooltip>}
      </Flex>
    ),
  }

  const columnas: TableColumnsType<Fila> =
    tipo === 'peso' ? [
      colFecha,
      { title: 'Peso', key: 'peso', render: (_: unknown, f: Fila) => <Text strong>{f.peso_kg != null ? `${Number(f.peso_kg)} kg` : '—'}</Text> },
      { title: 'Observación', key: 'obs', render: (_: unknown, f: Fila) => <Text type="secondary">{f.notas || '—'}</Text> },
      colAcciones,
    ] : tipo === 'complementario' ? [
      colFecha,
      {
        title: 'Tipo', key: 'producto', render: (_: unknown, f: Fila) => (
          <Flex vertical>
            <Text strong>{f.producto || '—'}</Text>
            {f.notas && <Text type="secondary" style={{ fontSize: 12 }}>{f.notas}</Text>}
          </Flex>
        ),
      },
      { title: 'Laboratorio', key: 'laboratorio', render: (_: unknown, f: Fila) => f.laboratorio || '—' },
      colAcciones,
    ] : [
      colFecha,
      colProducto(tipo === 'estetica' ? 'Servicio' : 'Producto'),
      colValido(tipo === 'vacuna' ? 'Válida hasta' : 'Válido hasta'),
      colRecordatorio,
      colAcciones,
    ]

  return (
    <Flex vertical gap={12}>
      <Flex justify="flex-end">
        <Button type="link" icon={<PlusOutlined />} iconPlacement="end" onClick={abrir}>Nuevo</Button>
      </Flex>

      {cargando ? <Skeleton active paragraph={{ rows: 3 }} /> : (
        <Table<Fila> rowKey="clave" size="middle" columns={columnas} dataSource={filas} pagination={false} scroll={{ x: 'max-content' }}
          locale={{ emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="No hay elementos para mostrar" /> }} />
      )}

      <Modal
        open={abierto} onCancel={() => setAbierto(false)} destroyOnHidden width={tipo === 'peso' ? 460 : 720}
        title={cfg.titulo} okText="Guardar" cancelText="Cancelar" onOk={guardar} confirmLoading={guardando}
      >
        <Row gutter={[12, 12]}>
          <Col xs={24} sm={tipo === 'peso' ? 12 : 8}>
            <CampoModal etiqueta="Fecha *">
              <CampoFecha value={form.fecha} max={hoyISOPeru()} allowClear={false} onChange={fecha => cambiar({ fecha })} aria-label="Fecha" />
            </CampoModal>
          </Col>
          {tipo === 'peso' ? (
            <Col xs={24} sm={12}>
              <CampoModal etiqueta="Peso *">
                <InputNumber min={0.01} max={999.99} value={form.peso_kg} onChange={v => cambiar({ peso_kg: v })} suffix="kg" style={{ width: '100%' }} aria-label="Peso" />
              </CampoModal>
            </Col>
          ) : (
            <Col xs={24} sm={16}>
              <CampoModal etiqueta={`${cfg.etiqueta} *`}>
                <AutoComplete
                  value={form.producto} style={{ width: '100%' }} aria-label={cfg.etiqueta}
                  onChange={(v: string) => cambiar({ producto: v ?? '' })} onSelect={elegir}
                  options={catalogo.map(c => ({ value: c.nombre }))}
                  filterOption={(entrada, op) => (op?.value ?? '').toLowerCase().includes(entrada.toLowerCase())}
                />
              </CampoModal>
            </Col>
          )}
          {tipo === 'complementario' && (
            <Col span={24}>
              <CampoModal etiqueta="Laboratorio">
                <Input maxLength={120} value={form.laboratorio} onChange={e => cambiar({ laboratorio: e.target.value })} aria-label="Laboratorio" />
              </CampoModal>
            </Col>
          )}
          {cfg.conCantidad && (
            <Col xs={24} sm={8}>
              <CampoModal etiqueta="Cantidad aplicada *">
                <InputNumber min={0.01} value={form.cantidad} onChange={v => cambiar({ cantidad: v })} style={{ width: '100%' }} aria-label="Cantidad aplicada" />
              </CampoModal>
            </Col>
          )}
          {cfg.conLote && (
            <Col xs={24} sm={8}>
              <CampoModal etiqueta="Lote">
                <Input maxLength={60} value={form.lote} onChange={e => cambiar({ lote: e.target.value })} aria-label="Lote" />
              </CampoModal>
            </Col>
          )}
          {cfg.conValidez && (
            <Col xs={24} sm={8}>
              <CampoModal etiqueta="Validez">
                <InputNumber min={1} max={3650} precision={0} value={form.validez_dias} onChange={v => cambiar({ validez_dias: v })} suffix="días" style={{ width: '100%' }} aria-label="Validez en días" />
              </CampoModal>
            </Col>
          )}
          <Col span={24}>
            <CampoModal etiqueta={tipo === 'peso' ? 'Observación' : tipo === 'complementario' ? 'Notas' : 'Observaciones'}>
              <Input.TextArea rows={3} value={form.notas} onChange={e => cambiar({ notas: e.target.value })} aria-label="Observaciones" />
            </CampoModal>
          </Col>
          {cfg.conArchivo && (
            <Col span={24}>
              <CampoModal etiqueta="Archivos adjuntos">
                <ElegirArchivo archivo={archivo} onElegir={setArchivo} />
              </CampoModal>
            </Col>
          )}
          {cfg.conProductos && (
            <Col span={24}>
              <Text strong>Productos aplicados</Text>
              <TablaProductos items={aplicados} onChange={setAplicados} productos={productos} />
            </Col>
          )}
          {error && <Col span={24}><Alert type="error" showIcon title={error} /></Col>}
        </Row>
      </Modal>
    </Flex>
  )
}

function CampoModal({ etiqueta, children }: { etiqueta: string; children: React.ReactNode }) {
  return (
    <Flex vertical gap={4}>
      <Text type="secondary" style={{ fontSize: 12 }}>{etiqueta}</Text>
      {children}
    </Flex>
  )
}
