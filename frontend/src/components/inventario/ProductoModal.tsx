import CampoFecha from '../CampoFecha'
import { useState } from 'react'
import { Alert, Checkbox, Col, Divider, Flex, Input, InputNumber, Modal, Row, Select, Typography } from 'antd'
import { api } from '../../services/api'
import { OPCIONES_CATEGORIA, fmtMoneda, mensajeDe, precioFinal, precioNeto, type Producto } from './tipos'

const { Text } = Typography

interface Form {
  nombre: string; descripcion: string; categoria: string; proveedor: string; unidad: string
  precio: number | null; stock: number | null; stock_minimo: number | null; activo: boolean
  fecha_vencimiento: string; lote: string
  codigo: string; codigo_barras: string; costo: number | null; iva_pct: number | null
  etiquetas: string[]; instrucciones: string
}

const FORM_INICIAL: Form = {
  nombre: '', descripcion: '', categoria: 'comida', proveedor: '', unidad: '',
  precio: null, stock: null, stock_minimo: 5, activo: true, fecha_vencimiento: '', lote: '',
  codigo: '', codigo_barras: '', costo: null, iva_pct: 0, etiquetas: [], instrucciones: '',
}

const desde = (p: Producto): Form => ({
  nombre: p.nombre, descripcion: p.descripcion ?? '', categoria: p.categoria ?? 'comida',
  proveedor: p.proveedor ?? '', unidad: p.unidad ?? '', precio: precioNeto(Number(p.precio), p.iva_pct ?? 0),
  stock: p.stock, stock_minimo: p.stock_minimo, activo: p.activo,
  fecha_vencimiento: p.fecha_vencimiento ?? '', lote: p.lote ?? '',
  codigo: p.codigo ?? '', codigo_barras: p.codigo_barras ?? '', costo: p.costo ?? null, iva_pct: p.iva_pct ?? 0,
  etiquetas: p.etiquetas ?? [], instrucciones: p.instrucciones ?? '',
})

/** Crear o editar un producto. El padre lo monta al abrir, así que arranca siempre limpio. */
export default function ProductoModal({ producto, categoria, onCerrar, onGuardado }: {
  producto: Producto | null
  /** Categoría con la que arranca un producto nuevo (la pestaña desde donde se abre). */
  categoria?: string
  onCerrar: () => void
  onGuardado: () => Promise<void>
}) {
  const [form, setForm] = useState<Form>(producto ? desde(producto) : { ...FORM_INICIAL, categoria: categoria ?? FORM_INICIAL.categoria })
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const campo = <K extends keyof Form>(k: K, v: Form[K]) => setForm(f => ({ ...f, [k]: v }))

  const guardar = async () => {
    if (!form.nombre.trim()) { setError('El nombre es obligatorio.'); return }
    const neto = form.precio ?? 0
    if (!(neto > 0)) { setError('El precio debe ser mayor a 0.'); return }
    const iva = form.iva_pct ?? 0
    // Si no se tocó el precio ni el IVA se conserva el que había (sin redondeos acumulados)
    const sinCambios = producto && neto === precioNeto(Number(producto.precio), producto.iva_pct ?? 0) && iva === (producto.iva_pct ?? 0)
    const precio = sinCambios ? Number(producto.precio) : precioFinal(neto, iva)
    const payload = {
      nombre: form.nombre.trim(),
      descripcion: form.descripcion.trim() || null,
      categoria: form.categoria,
      proveedor: form.proveedor.trim() || null,
      unidad: form.unidad.trim() || null,
      precio,
      stock: Math.floor(form.stock ?? 0),
      stock_minimo: Math.floor(form.stock_minimo ?? 0),
      activo: form.activo,
      fecha_vencimiento: form.fecha_vencimiento || null,
      lote: form.lote.trim() || null,
      codigo: form.codigo.trim() || null,
      codigo_barras: form.codigo_barras.trim() || null,
      costo: form.costo,
      iva_pct: iva,
      etiquetas: form.etiquetas,
      instrucciones: form.instrucciones.trim() || null,
    }
    setGuardando(true); setError(null)
    try {
      if (producto) await api.put(`/api/productos/${producto.id}`, payload)
      else await api.post('/api/productos/', payload)
      await onGuardado()
    } catch (e) {
      setError(mensajeDe(e))
      setGuardando(false)
    }
  }

  const etiqueta = (id: string, texto: string, requerido = false) => (
    <label htmlFor={id}><Text strong>{texto}{requerido && ' *'}</Text></label>
  )

  return (
    <Modal
      open onCancel={onCerrar} destroyOnHidden mask={{ closable: false }}
      title={producto ? 'Editar producto' : 'Nuevo producto'}
      okText={producto ? 'Guardar cambios' : 'Crear producto'} cancelText="Cancelar"
      onOk={guardar} confirmLoading={guardando}
    >
      <Flex vertical gap={14} style={{ paddingTop: 8 }}>
        <Flex vertical gap={6}>
          {etiqueta('pr-nombre', 'Nombre', true)}
          <Input id="pr-nombre" size="large" autoFocus value={form.nombre} onChange={e => campo('nombre', e.target.value)} />
        </Flex>
        <Flex vertical gap={6}>
          {etiqueta('pr-etq', 'Etiquetas')}
          <Select id="pr-etq" mode="tags" value={form.etiquetas} open={false} suffixIcon={null}
            placeholder="Escribe y presiona Enter" onChange={(v: string[]) => campo('etiquetas', v)} />
        </Flex>

        <Row gutter={[12, 12]}>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-cod', 'Código interno')}
              <Input id="pr-cod" maxLength={40} placeholder={producto ? undefined : 'Automático'} value={form.codigo} onChange={e => campo('codigo', e.target.value)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-barras', 'Código de barras')}
              <Input id="pr-barras" maxLength={60} value={form.codigo_barras} onChange={e => campo('codigo_barras', e.target.value)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-costo', 'Costo de compra por u.')}
              <InputNumber id="pr-costo" min={0} step={0.01} precision={2} style={{ width: '100%' }}
                value={form.costo} onChange={v => campo('costo', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-precio', 'Precio por u.', true)}
              <InputNumber id="pr-precio" min={0} step={0.01} precision={2} style={{ width: '100%' }}
                value={form.precio} onChange={v => campo('precio', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-iva', 'Porcentaje IVA')}
              <InputNumber id="pr-iva" min={0} max={100} style={{ width: '100%' }}
                value={form.iva_pct} onChange={v => campo('iva_pct', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              <Text strong>Precio final</Text>
              <Text style={{ fontSize: 16 }}>{fmtMoneda(precioFinal(form.precio ?? 0, form.iva_pct ?? 0))}</Text>
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-stock', 'Cantidad en stock')}
              <InputNumber id="pr-stock" min={0} precision={0} style={{ width: '100%' }}
                value={form.stock} onChange={v => campo('stock', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-min', 'Punto de pedido')}
              <InputNumber id="pr-min" min={0} precision={0} style={{ width: '100%' }}
                value={form.stock_minimo} onChange={v => campo('stock_minimo', v)} />
            </Flex>
          </Col>
        </Row>

        {form.categoria === 'medicamento' && (
          <Flex vertical gap={6}>
            {etiqueta('pr-instr', 'Instrucciones de uso')}
            <Input.TextArea id="pr-instr" rows={3} value={form.instrucciones} onChange={e => campo('instrucciones', e.target.value)} />
          </Flex>
        )}

        {/* Lo nuestro, aparte de los campos de Volki */}
        <Divider style={{ margin: 0 }}>Más datos</Divider>
        <Row gutter={[12, 12]}>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-cat', 'Categoría')}
              <Select id="pr-cat" value={form.categoria} options={OPCIONES_CATEGORIA} onChange={(v: string) => campo('categoria', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-uni', 'Unidad / presentación')}
              <Input id="pr-uni" placeholder="Ej. caja, frasco, pipeta" value={form.unidad} onChange={e => campo('unidad', e.target.value)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-prov', 'Proveedor')}
              <Input id="pr-prov"  value={form.proveedor} onChange={e => campo('proveedor', e.target.value)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-lote', 'Lote')}
              <Input id="pr-lote" maxLength={50} value={form.lote} onChange={e => campo('lote', e.target.value)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Flex vertical gap={6}>
              {etiqueta('pr-venc', 'Vence el')}
              <CampoFecha id="pr-venc" value={form.fecha_vencimiento} onChange={v => campo('fecha_vencimiento', v)} />
            </Flex>
          </Col>
          <Col xs={24} sm={12}>
            <Checkbox checked={form.activo} onChange={e => campo('activo', e.target.checked)}>Producto activo</Checkbox>
          </Col>
        </Row>
        <Flex vertical gap={6}>
          {etiqueta('pr-desc', 'Descripción')}
          <Input.TextArea id="pr-desc" rows={2} value={form.descripcion} onChange={e => campo('descripcion', e.target.value)} />
        </Flex>

        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}
