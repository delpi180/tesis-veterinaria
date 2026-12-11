/**
 * Alta y edición del cliente con los campos de Volki: Nombre*, Apellido*,
 * Número de documento, Dirección, Ciudad, Teléfono, WhatsApp, Correo
 * electrónico, Etiquetas y Observaciones.
 */
import { useEffect, useState } from 'react'
import { Alert, Col, Form, Input, Modal, Row, Select } from 'antd'
import { api } from '../../services/api'
import type { Etiqueta } from './GestorEtiquetas'

export interface ClienteDatos {
  id: number
  nombre: string
  apellido?: string | null
  dni?: string | null
  telefono?: string | null
  whatsapp?: string | null
  direccion?: string | null
  ciudad?: string | null
  email?: string | null
  observaciones?: string | null
  etiquetas?: Etiqueta[]
}

interface Campos {
  nombre: string; apellido: string; dni: string; direccion: string; ciudad: string
  telefono: string; whatsapp: string; email: string; observaciones: string; etiqueta_ids: number[]
}

/** El servidor guarda el nombre completo; aquí se separa el apellido para editarlo. */
export function soloNombre(c: { nombre: string; apellido?: string | null }) {
  const ap = c.apellido?.trim()
  if (!ap || !` ${c.nombre.toLowerCase()}`.endsWith(` ${ap.toLowerCase()}`)) return c.nombre
  return c.nombre.slice(0, c.nombre.length - ap.length).trim() || c.nombre
}

export default function ClienteModal({ abierto, cliente, etiquetas, onCerrar, onGuardado }: {
  abierto: boolean
  /** Sin cliente = alta. */
  cliente?: ClienteDatos | null
  etiquetas: Etiqueta[]
  onCerrar: () => void
  onGuardado: (c: ClienteDatos) => void
}) {
  const [form] = Form.useForm<Campos>()
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!abierto) return
    form.resetFields()
    if (cliente) {
      form.setFieldsValue({
        nombre: soloNombre(cliente), apellido: cliente.apellido ?? '', dni: cliente.dni ?? '',
        direccion: cliente.direccion ?? '', ciudad: cliente.ciudad ?? '', telefono: cliente.telefono ?? '',
        whatsapp: cliente.whatsapp ?? '', email: cliente.email ?? '', observaciones: cliente.observaciones ?? '',
        etiqueta_ids: (cliente.etiquetas ?? []).map(e => e.id),
      })
    }
    setError(null); setGuardando(false)
  }, [abierto, cliente, form])

  const guardar = async ({ etiqueta_ids = [], ...v }: Campos) => {
    const datos = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, (x ?? '').trim()])) as Record<string, string>
    const tel = datos.telefono.replace(/\D/g, '')
    if (!datos.nombre) { setError('El nombre es obligatorio.'); return }
    // A los clientes antiguos no se les exige: tienen el nombre completo en una sola casilla
    if (!cliente && !datos.apellido) { setError('El apellido es obligatorio.'); return }
    if (datos.telefono && (tel.length < 6 || tel.length > 12)) { setError('El teléfono debe tener entre 6 y 12 dígitos.'); return }
    setGuardando(true); setError(null)
    try {
      let guardado: ClienteDatos = cliente
        ? await api.put(`/api/clientes/${cliente.id}`, datos)
        : await api.post('/api/clientes/', datos)
      const antes = (cliente?.etiquetas ?? []).map(e => e.id).sort().join()
      if ([...etiqueta_ids].sort().join() !== antes) {
        guardado = await api.put(`/api/clientes/${guardado.id}/etiquetas`, { etiqueta_ids })
      }
      onGuardado(guardado)
    } catch (e) {
      setError((e as Error).message); setGuardando(false)
    }
  }

  const campo = (name: keyof Campos, label: string, extra?: React.ComponentProps<typeof Input>) => (
    <Col xs={24} md={12}>
      <Form.Item name={name} label={label}><Input autoComplete="off" {...extra} /></Form.Item>
    </Col>
  )

  return (
    <Modal
      open={abierto} onCancel={onCerrar} title={cliente ? 'Editar cliente' : 'Nuevo cliente'}
      okText="Guardar" cancelText="Cancelar" destroyOnHidden width={640}
      onOk={() => form.submit()} confirmLoading={guardando}
    >
      <Form form={form} layout="vertical" onFinish={guardar} requiredMark={false}>
        <Row gutter={12}>
          {campo('nombre', 'Nombre *')}
          {campo('apellido', cliente ? 'Apellido' : 'Apellido *')}
          {campo('dni', 'Número de documento', { maxLength: 20 })}
          {campo('direccion', 'Dirección')}
          {campo('ciudad', 'Ciudad')}
          {campo('telefono', 'Teléfono', { inputMode: 'tel' })}
          {campo('whatsapp', 'WhatsApp', { inputMode: 'tel' })}
          {campo('email', 'Correo electrónico', { inputMode: 'email' })}
          <Col span={24}>
            <Form.Item name="etiqueta_ids" label="Etiquetas">
              <Select
                mode="multiple" allowClear showSearch={{ optionFilterProp: 'label' }}
                options={etiquetas.map(e => ({ value: e.id, label: e.nombre }))}
                notFoundContent="Aún no hay etiquetas."
              />
            </Form.Item>
          </Col>
          <Col span={24}>
            <Form.Item name="observaciones" label="Observaciones"><Input.TextArea rows={3} /></Form.Item>
          </Col>
        </Row>
        {error && <Alert type="error" showIcon title={error} />}
      </Form>
    </Modal>
  )
}
