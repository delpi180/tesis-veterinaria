/**
 * Agendar o editar un turno con los campos de Volki: Color, Paciente, Fecha,
 * Hora inicio, Hora fin y Motivo. Debajo van los nuestros (veterinario, estado,
 * notas, horarios libres y avisos de choque). El padre lo monta al abrir, así
 * que parte siempre de cero sin efectos de reinicio.
 */
import CampoFecha from '../CampoFecha'
import { useEffect, useState } from 'react'
import { Alert, Button, Flex, Divider, Input, Modal, Select, Tag, Typography } from 'antd'
import { CheckCircleFilled, CheckOutlined, SearchOutlined } from '@ant-design/icons'
import { api } from '../../services/api'
import { BRAND } from '@src/core/color'

export interface Doctor { id: number; nombre: string; dias_laborales?: string | null }
export interface CitaTurno {
  id: number
  paciente_id: number
  veterinario_id?: number | null
  fecha_hora: string
  fecha_fin?: string | null
  color?: string | null
  estado: string
  motivo?: string | null
  notas?: string | null
  paciente_nombre?: string | null
  propietario?: string | null
  creado_por?: string | null
  actualizado_por?: string | null
}

interface Props {
  /** Turno que se corrige; null = turno nuevo. */
  editCita: CitaTurno | null
  /** Día que se preselecciona en un turno nuevo (AAAA-MM-DD). */
  fechaInicial: string
  doctores: Doctor[]
  /** Hueco tocado en el calendario (HH:MM) y doctor que se está mirando. */
  horaInicial?: string
  horaFinInicial?: string
  doctorInicial?: number | null
  /** Mascota ya elegida (cuando se agenda desde su ficha). */
  paciente?: { id: number; nombre: string } | null
  onCerrar: () => void
  onGuardado: () => void | Promise<void>
  onIrAClientes?: () => void
}

interface OpcionPaciente { id: number; label: string }

const pad = (n: number) => String(n).padStart(2, '0')
const aFecha = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const aHora = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}`

// Horarios de atención que se ofrecen con un toque (cada 30 minutos)
const HORARIOS = Array.from({ length: 21 }, (_, i) => `${pad(8 + Math.floor(i / 2))}:${i % 2 ? '30' : '00'}`)
export const COLORES_TURNO = ['#1677ff', '#52c41a', '#faad14', '#f5222d', '#722ed1', '#13c2c2', '#eb2f96', '#8c8c8c']
const masMinutos = (hora: string, min: number) => {
  const [h, m] = hora.split(':').map(Number)
  const t = Math.min(h * 60 + m + min, 23 * 60 + 59)
  return `${pad(Math.floor(t / 60))}:${pad(t % 60)}`
}
const MOTIVOS = ['Control', 'Vacunación', 'Desparasitación', 'Consulta', 'Cirugía']
const ESTADOS = [
  { value: 'pendiente', label: 'Pendiente' }, { value: 'confirmada', label: 'Confirmada' },
  { value: 'atendida', label: 'Atendida' }, { value: 'cancelada', label: 'Cancelada' },
]

export default function AsistenteTurno({ editCita, paciente, fechaInicial, horaInicial, horaFinInicial, doctorInicial, doctores, onCerrar, onGuardado, onIrAClientes }: Props) {
  const editId = editCita?.id ?? null
  const inicio = editCita ? new Date(editCita.fecha_hora) : null

  const [color, setColor] = useState<string | null>(editCita?.color ?? null)   // null = el color del doctor
  const [pacienteId, setPacienteId] = useState(editCita ? String(editCita.paciente_id) : paciente ? String(paciente.id) : '')
  const [pacLabel, setPacLabel] = useState(
    editCita ? `${editCita.paciente_nombre ?? 'Mascota'}${editCita.propietario ? ' — ' + editCita.propietario : ''}` : paciente?.nombre ?? '')
  const [busq, setBusq] = useState('')
  const [resultados, setResultados] = useState<OpcionPaciente[]>([])
  const [buscando, setBuscando] = useState(false)
  const [motivo, setMotivo] = useState(editCita?.motivo ?? '')
  const [vetId, setVetId] = useState(editCita ? String(editCita.veterinario_id ?? '') : String(doctorInicial ?? ''))
  const [estado, setEstado] = useState(editCita?.estado ?? 'pendiente')
  const [notas, setNotas] = useState(editCita?.notas ?? '')
  const [fecha, setFecha] = useState(inicio ? aFecha(inicio) : fechaInicial)
  const [hora, setHora] = useState(inicio ? aHora(inicio) : horaInicial ?? '09:00')
  const [horaFin, setHoraFin] = useState(
    editCita?.fecha_fin ? aHora(new Date(editCita.fecha_fin))
      : horaFinInicial ?? masMinutos(inicio ? aHora(inicio) : horaInicial ?? '09:00', 30))
  const [citas, setCitas] = useState<CitaTurno[]>([])

  // Turnos de ESE día, para avisar de un choque de horario
  useEffect(() => {
    if (!fecha) return
    api.get(`/api/citas/?desde=${fecha}&hasta=${fecha}`)
      .then((c: unknown) => setCitas(Array.isArray(c) ? c as CitaTurno[] : []))
      .catch(() => setCitas([]))
  }, [fecha])

  // Al mover el inicio, el fin se mueve con él (conserva la duración)
  const cambiarHora = (nueva: string) => {
    const aMin = (h: string) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5))
    const duracion = hora && horaFin && aMin(horaFin) > aMin(hora) ? aMin(horaFin) - aMin(hora) : 30
    setHora(nueva)
    if (nueva) setHoraFin(masMinutos(nueva, duracion))
  }
  const [error, setError] = useState<string | null>(null)
  const [guardando, setGuardando] = useState(false)

  // Búsqueda de mascota por nombre, dueño o DNI, en el servidor y con espera de 350 ms
  useEffect(() => {
    const q = busq.trim()
    if (!q) return
    const t = setTimeout(() => {
      api.get(`/api/clientes/?q=${encodeURIComponent(q)}&limit=12`)
        .then((clientes: { nombre: string; dni?: string; pacientes?: { id: number; nombre: string; especie: string }[] }[]) => {
          const ops: OpcionPaciente[] = []
          ;(Array.isArray(clientes) ? clientes : []).forEach(c =>
            (c.pacientes ?? []).forEach(p =>
              ops.push({ id: p.id, label: `${p.nombre} (${p.especie}) — ${c.nombre}${c.dni ? ' · ' + c.dni : ''}` })))
          setResultados(ops)
        })
        .catch(() => setResultados([]))
        .finally(() => setBuscando(false))
    }, 350)
    return () => clearTimeout(t)
  }, [busq])

  const escribirBusqueda = (v: string) => { setBusq(v); setBuscando(!!v.trim()) }
  const elegirPaciente = (op: OpcionPaciente) => {
    setPacienteId(String(op.id)); setPacLabel(op.label); setBusq(''); setResultados([]); setError(null)
  }
  const limpiarPaciente = () => { setPacienteId(''); setPacLabel('') }

  // ── Avisos de horario ──────────────────────────────────────────────────────
  const avisoHorario = (() => {
    if (!vetId || !fecha) return null
    const doc = doctores.find(d => String(d.id) === vetId)
    if (!doc?.dias_laborales) return null
    const codigos = ['dom', 'lun', 'mar', 'mie', 'jue', 'vie', 'sab']
    const [y, m, d] = fecha.split('-').map(Number)
    return doc.dias_laborales.split(',').includes(codigos[new Date(y, m - 1, d).getDay()])
      ? null : `${doc.nombre} no tiene ese día en su horario laboral.`
  })()

  const citasDelDoctor = citas.filter(c =>
    c.id !== editId && !!vetId && String(c.veterinario_id) === vetId && aFecha(new Date(c.fecha_hora)) === fecha)
    .filter(c => c.estado !== 'cancelada')
  // Un turno ocupa todo su tramo, no solo su hora de inicio: es la misma regla del servidor
  const cruceCon = (ini: string, fin: string) => citasDelDoctor.find(c => {
    const desde = aHora(new Date(c.fecha_hora))
    return desde < fin && (c.fecha_fin ? aHora(new Date(c.fecha_fin)) : masMinutos(desde, 30)) > ini
  })
  const cruce = fecha && hora && horaFin && estado !== 'cancelada' ? cruceCon(hora, horaFin) : undefined
  const avisoChoque = cruce
    ? `Este doctor ya atiende a ${cruce.paciente_nombre ?? 'otra mascota'} a las ${aHora(new Date(cruce.fecha_hora))}.` : null
  const ocupadas = new Set(HORARIOS.filter(h => cruceCon(h, masMinutos(h, 30))))

  const guardar = async () => {
    if (!pacienteId) { setError('Elige la mascota.'); return }
    if (!fecha || !hora || !horaFin) { setError('Fecha, hora de inicio y hora de fin son obligatorias.'); return }
    if (horaFin <= hora) { setError('La hora de fin debe ser posterior a la de inicio.'); return }
    if (avisoChoque) { setError(avisoChoque); return }
    setGuardando(true); setError(null)
    const payload = {
      // Fecha y hora locales enviadas como instante UTC correcto: no se corren 5 horas (Perú UTC-5)
      fecha_hora: new Date(`${fecha}T${hora}:00`).toISOString(),
      fecha_fin: new Date(`${fecha}T${horaFin}:00`).toISOString(),
      color,
      motivo: motivo.trim() || null,
      estado,
      notas: notas.trim() || null,
      veterinario_id: vetId ? parseInt(vetId, 10) : null,
    }
    try {
      if (editId) await api.put(`/api/citas/${editId}`, payload)
      else await api.post('/api/citas/', { ...payload, paciente_id: parseInt(pacienteId, 10) })
      await onGuardado()
    } catch (e) {
      setError((e as Error).message); setGuardando(false)
    }
  }

  const trazabilidad = editCita && (editCita.creado_por || editCita.actualizado_por)
    ? `Agendado por ${editCita.creado_por ?? '—'}${editCita.actualizado_por && editCita.actualizado_por !== editCita.creado_por ? ` · última edición: ${editCita.actualizado_por}` : ''}`
    : null

  return (
    <Modal
      open onCancel={onCerrar} mask={{ closable: false }} width={560}
      title={
        <Flex vertical>
          <span>{editId ? 'Editar turno' : 'Nuevo turno'}</span>
          {trazabilidad && <Typography.Text type="secondary" style={{ fontSize: 12, fontWeight: 400 }}>{trazabilidad}</Typography.Text>}
        </Flex>
      }
      okText="Guardar turno" cancelText="Cancelar" onOk={guardar} confirmLoading={guardando}
      okButtonProps={{ disabled: !!avisoChoque }}
    >
      <Flex vertical gap={14} style={{ paddingTop: 8 }}>
        <Flex vertical gap={6}>
          <Typography.Text strong>Paciente *</Typography.Text>
            {pacienteId ? (
              <Flex align="center" gap={10} style={{ background: BRAND.panel, border: `1px solid ${BRAND.border}`, borderRadius: 8, padding: '10px 14px' }}>
                <CheckCircleFilled style={{ color: BRAND.primary }} />
                <Typography.Text ellipsis style={{ flex: 1 }}>{pacLabel}</Typography.Text>
                {!editId && !paciente && <Button type="link" size="small" onClick={limpiarPaciente}>Cambiar</Button>}
              </Flex>
            ) : (
              <>
                <Input
                  autoFocus allowClear autoComplete="off"
                  prefix={<SearchOutlined />} aria-label="Buscar mascota, dueño o DNI"
                  placeholder="Buscar por mascota, dueño o DNI…"
                  value={busq} onChange={e => escribirBusqueda(e.target.value)}
                />
                {busq.trim() && (
                  <Flex vertical style={{ border: `1px solid ${BRAND.border}`, borderRadius: 8, maxHeight: 220, overflowY: 'auto' }}>
                    {buscando ? <Typography.Text type="secondary" style={{ padding: 12 }}>Buscando…</Typography.Text>
                      : resultados.length === 0 ? (
                        <Flex vertical align="flex-start" style={{ padding: 12 }}>
                          <Typography.Text type="secondary">Sin coincidencias.</Typography.Text>
                          {onIrAClientes && <Button type="link" style={{ padding: 0 }} onClick={onIrAClientes}>¿No está registrada? Ir a Clientes →</Button>}
                        </Flex>
                      ) : resultados.map(op => (
                        <Button key={op.id} type="text" block onClick={() => elegirPaciente(op)}
                          style={{ height: 'auto', padding: '10px 14px', whiteSpace: 'normal', borderRadius: 0, justifyContent: 'flex-start', textAlign: 'left' }}>
                          {op.label}
                        </Button>
                      ))}
                  </Flex>
                )}
              </>
            )}
        </Flex>

        <Flex gap={12} wrap>
          <Flex vertical gap={6} style={{ flex: '1 1 160px' }}>
            <label htmlFor="turno-fecha"><Typography.Text strong>Fecha *</Typography.Text></label>
            <CampoFecha id="turno-fecha" value={fecha} allowClear={false} onChange={setFecha} />
          </Flex>
          <Flex vertical gap={6} style={{ flex: '1 1 120px' }}>
            <label htmlFor="turno-hora"><Typography.Text strong>Hora inicio *</Typography.Text></label>
            <Input id="turno-hora" type="time" value={hora} onChange={e => cambiarHora(e.target.value)} />
          </Flex>
          <Flex vertical gap={6} style={{ flex: '1 1 120px' }}>
            <label htmlFor="turno-fin"><Typography.Text strong>Hora fin *</Typography.Text></label>
            <Input id="turno-fin" type="time" value={horaFin} onChange={e => setHoraFin(e.target.value)} />
          </Flex>
        </Flex>

        <Flex vertical gap={6}>
          <Typography.Text type="secondary" style={{ fontSize: 13 }}>
            {vetId ? 'Toca un horario libre (los tachados ya están ocupados):' : 'Toca un horario:'}
          </Typography.Text>
          <Flex wrap gap={6}>
            {HORARIOS.map(h => (
              <Button key={h} size="small" disabled={ocupadas.has(h)}
                type={hora === h ? 'primary' : 'default'} onClick={() => cambiarHora(h)}
                style={ocupadas.has(h) ? { textDecoration: 'line-through' } : undefined}>
                {h}
              </Button>
            ))}
          </Flex>
        </Flex>

        <Flex vertical gap={6}>
          <label htmlFor="turno-motivo"><Typography.Text strong>Motivo</Typography.Text></label>
          <Input id="turno-motivo" placeholder="Ej. Control anual, vacunación…" value={motivo} onChange={e => setMotivo(e.target.value)} />
          <Flex wrap gap={6}>
            {MOTIVOS.map(m => (
              <Tag.CheckableTag key={m} checked={motivo === m} onChange={() => setMotivo(m)}>{m}</Tag.CheckableTag>
            ))}
          </Flex>
        </Flex>

        <Divider style={{ margin: 0 }}>Más datos</Divider>
        <Flex gap={12} wrap>
          <Flex vertical gap={6} style={{ flex: '1 1 200px' }}>
            <label htmlFor="turno-doctor"><Typography.Text strong>Veterinario</Typography.Text></label>
            <Select
              id="turno-doctor" allowClear placeholder="Sin asignar"
              value={vetId || undefined} onChange={(v?: string) => setVetId(v ?? '')}
              options={doctores.map(d => ({ value: String(d.id), label: d.nombre }))}
            />
          </Flex>
          {editId && (
            <Flex vertical gap={6} style={{ flex: '1 1 140px' }}>
              <label htmlFor="turno-estado"><Typography.Text strong>Estado</Typography.Text></label>
              <Select id="turno-estado" value={estado} onChange={setEstado} options={ESTADOS} />
            </Flex>
          )}
        </Flex>
        <Flex vertical gap={6}>
          <label htmlFor="turno-notas"><Typography.Text strong>Notas</Typography.Text></label>
          <Input.TextArea id="turno-notas" rows={2} placeholder="Observaciones opcionales…" value={notas} onChange={e => setNotas(e.target.value)} />
        </Flex>

        <Flex vertical gap={6}>
          <Typography.Text strong>Color</Typography.Text>
          <Flex gap={8} wrap align="center">
            <Tag.CheckableTag checked={!color} onChange={() => setColor(null)}>Del doctor</Tag.CheckableTag>
            {COLORES_TURNO.map(c => (
              <Button key={c} shape="circle" size="small" aria-label={`Color ${c}`} aria-pressed={color === c}
                icon={color === c ? <CheckOutlined /> : null} onClick={() => setColor(c)}
                style={{ background: c, borderColor: c, color: '#fff' }} />
            ))}
          </Flex>
        </Flex>

        {avisoHorario && <Alert type="warning" showIcon title={avisoHorario} />}
        {avisoChoque && <Alert type="error" showIcon title={avisoChoque} />}
        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}
