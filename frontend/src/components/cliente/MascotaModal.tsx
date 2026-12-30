/**
 * Alta y edición de una mascota, con los mismos campos que Volki
 * (docs/VOLKI_CAMPOS.md). Sirve desde la ficha del dueño y desde la ficha del
 * paciente («Editar ficha»).
 *
 * Alergias y condiciones crónicas ya no se piden aquí (Volki no las tiene); lo
 * que estaba anotado se conserva porque no se envía al guardar.
 */
import CampoFecha from '../CampoFecha'
import { useEffect, useState } from 'react'
import { Alert, Checkbox, Col, Form, Input, Modal, Radio, Row, Select } from 'antd'
import { api } from '../../services/api'
import { hoyISOPeru } from '@src/utils/historiaClinica'

export interface Mascota {
  id: number
  nombre: string
  especie: string
  raza?: string | null
  edad?: number | null
  sexo?: 'macho' | 'hembra' | null
  esterilizado?: boolean | null
  fecha_nacimiento?: string | null
  microchip?: string | null
  color?: string | null
  alergias?: string | null
  condiciones_cronicas?: string | null
  estado?: 'activo' | 'inactivo' | 'fallecido'
  activo?: boolean
  numero_ficha?: string | null
  tamano?: string | null
  pelaje?: string | null
  grupo_sanguineo?: string | null
  caracter?: string | null
  observaciones?: string | null
  cliente_id?: number
}

interface FormMascota {
  estado: 'activo' | 'inactivo' | 'fallecido'
  numero_ficha: string
  nombre: string
  especie: string
  raza: string
  tamano?: string
  pelaje?: string
  color: string
  sexo?: string
  esterilizado: boolean
  fecha_nacimiento: string
  microchip: string
  grupo_sanguineo: string
  caracter: string
  observaciones: string
}

const ESPECIES = ['Canino', 'Felino', 'Otro']
const TAMANOS = ['Miniatura', 'Pequeño', 'Mediano', 'Grande', 'Gigante']
const PELAJES = ['Corto', 'Medio', 'Largo']

const VACIO: FormMascota = {
  estado: 'activo', numero_ficha: '', nombre: '', especie: '', raza: '', color: '',
  esterilizado: false, fecha_nacimiento: '', microchip: '', grupo_sanguineo: '', caracter: '', observaciones: '',
}

const aFormulario = (m: Mascota): FormMascota => ({
  estado: m.estado ?? (m.activo === false ? 'inactivo' : 'activo'),
  numero_ficha: m.numero_ficha ?? '',
  nombre: m.nombre,
  especie: m.especie,
  raza: m.raza ?? '',
  tamano: m.tamano ?? undefined,
  pelaje: m.pelaje ?? undefined,
  color: m.color ?? '',
  sexo: m.sexo ?? undefined,
  esterilizado: !!m.esterilizado,
  fecha_nacimiento: m.fecha_nacimiento ?? '',
  microchip: m.microchip ?? '',
  grupo_sanguineo: m.grupo_sanguineo ?? '',
  caracter: m.caracter ?? '',
  observaciones: m.observaciones ?? '',
})

/** Años cumplidos, para las listas y recetas que muestran la edad. */
function edadEnAnios(nacimiento: string): number | null {
  if (!nacimiento) return null
  const hoy = hoyISOPeru()
  const anios = Number(hoy.slice(0, 4)) - Number(nacimiento.slice(0, 4)) - (hoy.slice(5) < nacimiento.slice(5) ? 1 : 0)
  return anios >= 0 ? anios : null
}

// Convierte el formulario a un payload limpio (campos vacíos → null)
function aPayload(f: FormMascota) {
  const limpio = (v?: string) => (v ?? '').trim() || null
  return {
    estado: f.estado,
    numero_ficha: limpio(f.numero_ficha),
    nombre: (f.nombre ?? '').trim(),
    especie: f.especie,
    raza: limpio(f.raza),
    tamano: f.tamano || null,
    pelaje: f.pelaje || null,
    color: limpio(f.color),
    sexo: f.sexo || null,
    esterilizado: !!f.esterilizado,
    fecha_nacimiento: f.fecha_nacimiento || null,
    edad: edadEnAnios(f.fecha_nacimiento),
    microchip: limpio(f.microchip),
    grupo_sanguineo: limpio(f.grupo_sanguineo),
    caracter: limpio(f.caracter),
    observaciones: limpio(f.observaciones),
  }
}

/** Opciones de un desplegable, sin perder un valor antiguo que no esté en la lista. */
const opciones = (lista: string[], actual?: string | null) =>
  (actual && !lista.includes(actual) ? [actual, ...lista] : lista).map(v => ({ value: v, label: v }))

interface Props {
  abierto: boolean
  /** Dueño al que se le agrega la mascota (solo para el alta). */
  clienteId?: number | string
  /** Si viene, se edita esa mascota; si no, se registra una nueva. */
  mascota?: Mascota | null
  onCerrar: () => void
  onGuardado: (m: Mascota) => void
}

export default function MascotaModal({ abierto, clienteId, mascota, onCerrar, onGuardado }: Props) {
  const [form] = Form.useForm<FormMascota>()
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const editando = !!mascota

  useEffect(() => {
    if (!abierto) return
    form.resetFields()
    form.setFieldsValue(mascota ? aFormulario(mascota) : VACIO)
    setError(null); setGuardando(false)
  }, [abierto, mascota, form])

  const guardar = async (valores: FormMascota) => {
    setGuardando(true); setError(null)
    try {
      const guardada = editando
        ? await api.put(`/api/pacientes/${mascota!.id}`, aPayload(valores))
        : await api.post(`/api/clientes/${clienteId}/pacientes/`, aPayload(valores))
      onGuardado(guardada)
    } catch (e) {
      setError((e as Error).message)
      setGuardando(false)
    }
  }

  const obligatorio = (mensaje: string) => [{ required: true, whitespace: true, message: mensaje }]

  return (
    <Modal
      open={abierto} onCancel={onCerrar} width={680} destroyOnHidden
      title={editando ? 'Editar paciente' : 'Nuevo paciente'}
      okText="Aceptar" cancelText="Cancelar"
      onOk={() => form.submit()} confirmLoading={guardando}
    >
      <Form form={form} layout="vertical" onFinish={guardar} initialValues={VACIO}>
        <Form.Item name="estado">
          <Radio.Group
            optionType="button" buttonStyle="solid" aria-label="Estado"
            options={[
              { value: 'activo', label: 'Activo' },
              { value: 'inactivo', label: 'Inactivo' },
              { value: 'fallecido', label: 'Fallecido' },
            ]}
          />
        </Form.Item>
        <Row gutter={12}>
          <Col xs={24} sm={8}><Form.Item name="numero_ficha" label="Número de ficha"><Input maxLength={30} /></Form.Item></Col>
          <Col xs={24} sm={16}>
            <Form.Item name="nombre" label="Nombre" rules={obligatorio('El nombre es obligatorio.')}><Input /></Form.Item>
          </Col>
          <Col xs={24} sm={12}>
            <Form.Item name="especie" label="Especie/Grupo" rules={[{ required: true, message: 'Elige la especie.' }]}>
              <Select options={opciones(ESPECIES, mascota?.especie)} />
            </Form.Item>
          </Col>
          <Col xs={24} sm={12}><Form.Item name="raza" label="Raza/Subgrupo"><Input /></Form.Item></Col>
          <Col xs={12} sm={8}>
            <Form.Item name="tamano" label="Tamaño"><Select allowClear options={opciones(TAMANOS, mascota?.tamano)} /></Form.Item>
          </Col>
          <Col xs={12} sm={8}>
            <Form.Item name="pelaje" label="Pelaje"><Select allowClear options={opciones(PELAJES, mascota?.pelaje)} /></Form.Item>
          </Col>
          <Col xs={24} sm={8}><Form.Item name="color" label="Color"><Input maxLength={60} /></Form.Item></Col>
          <Col xs={12} sm={8}>
            <Form.Item name="sexo" label="Sexo" rules={[{ required: true, message: 'Elige el sexo.' }]}>
              <Select options={[{ value: 'hembra', label: 'Hembra' }, { value: 'macho', label: 'Macho' }]} />
            </Form.Item>
          </Col>
          <Col xs={12} sm={8}>
            <Form.Item name="esterilizado" valuePropName="checked" label=" " colon={false}>
              <Checkbox>Esterilizado</Checkbox>
            </Form.Item>
          </Col>
          <Col xs={24} sm={8}>
            <Form.Item name="fecha_nacimiento" label="Fecha de nacimiento" rules={obligatorio('Pon la fecha de nacimiento (puede ser aproximada).')}>
              <CampoFecha max={hoyISOPeru()} />
            </Form.Item>
          </Col>
          <Col xs={24} sm={8}><Form.Item name="microchip" label="Número de chip"><Input maxLength={50} /></Form.Item></Col>
          <Col xs={24} sm={8}><Form.Item name="grupo_sanguineo" label="Grupo sanguíneo"><Input maxLength={30} /></Form.Item></Col>
          <Col xs={24} sm={8}><Form.Item name="caracter" label="Carácter"><Input maxLength={100} /></Form.Item></Col>
        </Row>
        <Form.Item name="observaciones" label="Observaciones"><Input.TextArea rows={3} /></Form.Item>
        {error && <Alert type="error" showIcon title={error} />}
      </Form>
    </Modal>
  )
}
