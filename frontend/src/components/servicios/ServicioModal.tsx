import { useState } from 'react'
import { Alert, Checkbox, Col, Divider, Flex, Input, InputNumber, Modal, Row, Select, Typography } from 'antd'
import { api } from '../../services/api'
import { fmtMoneda, mensajeDe, precioFinal, precioNeto } from '../inventario/tipos'

const { Text } = Typography

export type TipoServicio = 'varios' | 'estetica' | 'procedimiento' | 'complementario'

export const TIPO_SERVICIO: Record<TipoServicio, string> = {
  varios: 'Servicios varios',
  estetica: 'Servicios de estética',
  procedimiento: 'Procedimientos',
  complementario: 'M. Complementarios',
}

export interface Servicio {
  id: number
  nombre: string
  descripcion?: string | null
  precio?: number | string | null
  precio_variable: boolean
  activo: boolean
  tipo?: TipoServicio
  codigo?: string | null
  etiquetas?: string[] | null
  iva_pct?: number
  instrucciones?: string | null
  tipo_complementario?: string | null
  laboratorio?: string | null
  tipo_muestra?: string | null
  metodo_analisis?: string | null
  costo?: number | null
}

interface Form {
  nombre: string; descripcion: string; precio: number | null; precio_variable: boolean; activo: boolean
  tipo: TipoServicio; codigo: string; etiquetas: string[]; iva_pct: number | null; instrucciones: string
  tipo_complementario: string; laboratorio: string; tipo_muestra: string; metodo_analisis: string; costo: number | null
}

const desde = (s: Partial<Servicio>): Form => ({
  nombre: s.nombre ?? '', descripcion: s.descripcion ?? '',
  precio: s.precio != null ? precioNeto(Number(s.precio), s.iva_pct ?? 0) : null,
  precio_variable: s.precio_variable ?? false, activo: s.activo ?? true, tipo: s.tipo ?? 'varios',
  codigo: s.codigo ?? '', etiquetas: s.etiquetas ?? [], iva_pct: s.iva_pct ?? 0, instrucciones: s.instrucciones ?? '',
  tipo_complementario: s.tipo_complementario ?? '', laboratorio: s.laboratorio ?? '',
  tipo_muestra: s.tipo_muestra ?? '', metodo_analisis: s.metodo_analisis ?? '', costo: s.costo ?? null,
})

/** Crear o editar un servicio. El padre lo monta al abrir, así que arranca siempre limpio. */
export default function ServicioModal({ servicio, tipo, onCerrar, onGuardado }: {
  servicio: Servicio | null
  tipo?: TipoServicio
  onCerrar: () => void
  onGuardado: () => Promise<void>
}) {
  const [form, setForm] = useState<Form>(desde(servicio ?? { tipo }))
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const campo = <K extends keyof Form>(k: K, v: Form[K]) => setForm(f => ({ ...f, [k]: v }))
  const complementario = form.tipo === 'complementario'

  const guardar = async () => {
    if (!form.nombre.trim()) { setError('El nombre es obligatorio.'); return }
    if (complementario && !form.tipo_complementario.trim()) { setError('El tipo es obligatorio.'); return }
    if (!form.precio_variable && !((form.precio ?? 0) > 0)) {
      setError('Un servicio de precio fijo requiere un precio mayor a 0.'); return
    }
    const iva = form.iva_pct ?? 0
    const neto = form.precio ?? 0
    const antes = servicio?.iva_pct ?? 0
    const sinCambios = servicio?.precio != null && neto === precioNeto(Number(servicio.precio), antes) && iva === antes
    const texto = (v: string) => v.trim() || null
    const payload = {
      nombre: form.nombre.trim(),
      descripcion: texto(form.descripcion),
      precio: form.precio_variable ? null : sinCambios ? Number(servicio!.precio) : precioFinal(neto, iva),
      precio_variable: form.precio_variable,
      activo: form.activo,
      tipo: form.tipo,
      codigo: texto(form.codigo),
      etiquetas: form.etiquetas,
      iva_pct: iva,
      instrucciones: texto(form.instrucciones),
      tipo_complementario: texto(form.tipo_complementario),
      laboratorio: texto(form.laboratorio),
      tipo_muestra: texto(form.tipo_muestra),
      metodo_analisis: texto(form.metodo_analisis),
      costo: form.costo,
    }
    setGuardando(true); setError(null)
    try {
      if (servicio) await api.put(`/api/servicios/${servicio.id}`, payload)
      else await api.post('/api/servicios/', payload)
      await onGuardado()
    } catch (e) {
      setError(mensajeDe(e))
      setGuardando(false)
    }
  }

  const texto = (id: string, etiqueta: string, k: 'codigo' | 'tipo_complementario' | 'laboratorio' | 'tipo_muestra' | 'metodo_analisis') => (
    <Col xs={24} sm={12}>
      <Flex vertical gap={6}>
        <label htmlFor={id}><Text strong>{etiqueta}</Text></label>
        <Input id={id} value={form[k]} onChange={e => campo(k, e.target.value)} />
      </Flex>
    </Col>
  )
  const numero = (id: string, etiqueta: string, k: 'precio' | 'costo' | 'iva_pct', max?: number) => (
    <Col xs={24} sm={12}>
      <Flex vertical gap={6}>
        <label htmlFor={id}><Text strong>{etiqueta}</Text></label>
        <InputNumber id={id} min={0} max={max} precision={2} step={0.01} style={{ width: '100%' }}
          disabled={k === 'precio' && form.precio_variable} value={form[k]} onChange={v => campo(k, v)} />
      </Flex>
    </Col>
  )

  return (
    <Modal open onCancel={onCerrar} destroyOnHidden mask={{ closable: false }} width={600}
      title={`${servicio ? 'Editar' : 'Nuevo'} · ${TIPO_SERVICIO[form.tipo]}`}
      okText="Guardar" cancelText="Cancelar" onOk={guardar} confirmLoading={guardando}>
      <Flex vertical gap={14} style={{ paddingTop: 8 }}>
        <Flex vertical gap={6}>
          <label htmlFor="sv-nombre"><Text strong>Nombre *</Text></label>
          <Input id="sv-nombre" size="large" autoFocus value={form.nombre} onChange={e => campo('nombre', e.target.value)} />
        </Flex>
        <Flex vertical gap={6}>
          <label htmlFor="sv-etq"><Text strong>Etiquetas</Text></label>
          <Select id="sv-etq" mode="tags" value={form.etiquetas} open={false} suffixIcon={null}
            placeholder="Escribe y presiona Enter" onChange={(v: string[]) => campo('etiquetas', v)} />
        </Flex>
        <Row gutter={[12, 12]}>
          {texto('sv-cod', 'Código interno', 'codigo')}
          {complementario && (
            <>
              {texto('sv-tipo-c', 'Tipo *', 'tipo_complementario')}
              {texto('sv-lab', 'Laboratorio', 'laboratorio')}
              {texto('sv-muestra', 'Tipo de muestra', 'tipo_muestra')}
              {texto('sv-metodo', 'Método de análisis', 'metodo_analisis')}
              {numero('sv-costo', 'Costo de compra', 'costo')}
            </>
          )}
          {numero('sv-precio', 'Precio unitario', 'precio')}
          {numero('sv-iva', 'Porcentaje IVA', 'iva_pct', 100)}
        </Row>
        {!form.precio_variable && (form.iva_pct ?? 0) > 0 && (
          <Text type="secondary">Precio final: {fmtMoneda(precioFinal(form.precio ?? 0, form.iva_pct ?? 0))}</Text>
        )}
        {(form.tipo === 'procedimiento' || complementario) && (
          <Flex vertical gap={6}>
            <label htmlFor="sv-instr"><Text strong>Instrucciones</Text></label>
            <Input.TextArea id="sv-instr" rows={3} value={form.instrucciones} onChange={e => campo('instrucciones', e.target.value)} />
          </Flex>
        )}

        <Divider style={{ margin: 0 }}>Más datos</Divider>
        <Flex vertical gap={6}>
          <label htmlFor="sv-desc"><Text strong>Descripción</Text></label>
          <Input.TextArea id="sv-desc" rows={2} value={form.descripcion} onChange={e => campo('descripcion', e.target.value)} />
        </Flex>
        <Checkbox checked={form.precio_variable} onChange={e => campo('precio_variable', e.target.checked)}>
          Monto variable (se ingresa al momento de la venta)
        </Checkbox>
        <Checkbox checked={form.activo} onChange={e => campo('activo', e.target.checked)}>Servicio activo</Checkbox>
        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}
