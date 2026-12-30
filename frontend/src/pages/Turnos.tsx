import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Alert, Button, Card, Col, Flex, Grid, Row, Segmented, Space, Spin, Tag, Typography } from 'antd'
import { LeftOutlined, PlusOutlined, PrinterOutlined, RightOutlined } from '@ant-design/icons'
import { jsPDF } from 'jspdf'
import autoTable from 'jspdf-autotable'
import { api, getToken } from '../services/api'
import { useConfirmar } from '../components/Confirmar'
import { useToast } from '../components/Toast'
import Calendario, { type Cita, type MandoCalendario, type Vista } from '../components/turnos/Calendario'
import DetalleTurno from '../components/turnos/DetalleTurno'
import AsistenteTurno, { COLORES_TURNO, type Doctor } from '../components/turnos/AsistenteTurno'
import { estadoLabel } from '../utils/citas'
import { clinicaActual } from '../services/clinica'
import { BRAND, PDF_MARCA } from '@src/core/color'
import { MEDIDAS } from '@src/core/medidas'

const { Title, Text } = Typography
const API_BASE_URL = import.meta.env.VITE_API_URL ?? ''
// Sin el rojo: en una agenda se lee como problema
const COLORES_DOCTOR = COLORES_TURNO.filter(c => c !== '#f5222d' && c !== '#8c8c8c').reverse()
const CLAVE_VISTA = 'turnos_vista'
const VISTAS: { value: Vista; label: string }[] = [
  { value: 'timeGridDay', label: 'Día' }, { value: 'timeGridWeek', label: 'Semana' },
  { value: 'dayGridMonth', label: 'Mes' }, { value: 'listWeek', label: 'Lista' },
]

const mensajeDe = (e: unknown) => (e instanceof Error ? e.message : 'Ocurrió un error.')
const pad = (n: number) => String(n).padStart(2, '0')
const aFecha = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const aHora = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}`
const mayus = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

const vistaInicial = (): Vista => {
  const guardada = localStorage.getItem(CLAVE_VISTA) as Vista | null
  if (guardada && VISTAS.some(v => v.value === guardada)) return guardada
  return window.innerWidth < 768 ? 'timeGridDay' : 'timeGridWeek'   // siete columnas no caben en un celular
}

interface Nuevo { fecha: string; hora?: string; horaFin?: string }
interface Movido { cita: Cita; texto: string }

export default function Turnos() {
  const confirmar = useConfirmar()
  const toast = useToast()
  const navigate = useNavigate()
  const movil = !Grid.useBreakpoint().md
  const mando = useRef<MandoCalendario>(null)

  const [vista, setVista] = useState<Vista>(vistaInicial)
  const [rango, setRango] = useState<{ desde: Date; hasta: Date; titulo: string; fecha: Date } | null>(null)
  const [citas, setCitas] = useState<Cita[]>([])
  const [doctores, setDoctores] = useState<Doctor[]>([])
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filtro, setFiltro] = useState<number | null>(null)
  const [abierta, setAbierta] = useState<number | null>(null)
  const [nuevo, setNuevo] = useState<Nuevo | null>(null)
  const [editando, setEditando] = useState<Cita | null>(null)
  const [movido, setMovido] = useState<Movido | null>(null)

  useEffect(() => { api.get('/api/usuarios/doctores').then(setDoctores).catch(() => setDoctores([])) }, [])

  // Solo lo que se ve. Un contador descarta la respuesta de una semana que ya se dejó atrás.
  const pedido = useRef(0)
  const desde = rango ? aFecha(rango.desde) : ''
  const hasta = rango ? aFecha(rango.hasta) : ''
  const cargar = useCallback(async () => {
    if (!desde) return
    const n = ++pedido.current
    try {
      const datos = await api.get(`/api/citas/?desde=${desde}&hasta=${hasta}`)
      if (n === pedido.current) { setCitas(datos); setError(null) }
    } catch (e) {
      if (n === pedido.current) setError(mensajeDe(e))
    } finally {
      if (n === pedido.current) setCargando(false)
    }
  }, [desde, hasta])
  useEffect(() => { setCargando(true); cargar() }, [cargar])

  // En vivo: si otra persona agenda o mueve algo, aparece solo
  const ocupado = !!nuevo || !!editando
  useEffect(() => {
    const es = new EventSource(`${API_BASE_URL}/api/citas/stream?token=${encodeURIComponent(getToken() || '')}`)
    es.onmessage = e => { if (e.data === 'citas_updated' && !ocupado) cargar() }
    return () => es.close()
  }, [ocupado, cargar])

  const colores = useMemo(() => new Map(doctores.map((d, i) => [d.id, COLORES_DOCTOR[i % COLORES_DOCTOR.length]])), [doctores])
  const colorDe = useCallback((c: Cita) => c.color || (c.veterinario_id && colores.get(c.veterinario_id)) || '#8c8c8c', [colores])
  const visibles = useMemo(() => (filtro ? citas.filter(c => c.veterinario_id === filtro) : citas), [citas, filtro])

  const enRango = rango ? visibles.filter(c => new Date(c.fecha_hora) >= rango.desde && new Date(c.fecha_hora) < rango.hasta) : []
  const porConfirmar = enRango.filter(c => c.estado === 'pendiente' && new Date(c.fecha_hora) > new Date()).length
  const activas = enRango.filter(c => c.estado !== 'cancelada').length
  const cita = citas.find(c => c.id === abierta) ?? null

  const reemplazar = (c: Cita) => setCitas(prev => prev.map(x => (x.id === c.id ? c : x)))

  const guardarHorario = async (c: Cita, inicio: Date, fin: Date) => {
    const r: Cita = await api.put(`/api/citas/${c.id}`, { fecha_hora: inicio.toISOString(), fecha_fin: fin.toISOString() })
    reemplazar(r)
  }
  const mover = async (c: Cita, inicio: Date, fin: Date) => {
    try {
      await guardarHorario(c, inicio, fin)
      const cuando = inicio.toLocaleDateString('es-PE', { weekday: 'long', day: 'numeric', month: 'long' })
      setMovido({ cita: c, texto: `${c.paciente_nombre ?? 'El turno'}: ahora el ${cuando}, de ${aHora(inicio)} a ${aHora(fin)}.` })
      return true
    } catch (e) { toast.error(mensajeDe(e)); return false }
  }
  const deshacer = async () => {
    if (!movido) return
    const c = movido.cita
    const inicio = new Date(c.fecha_hora)
    try {
      await guardarHorario(c, inicio, c.fecha_fin ? new Date(c.fecha_fin) : new Date(+inicio + 30 * 60_000))
      setMovido(null)
    } catch (e) { toast.error(mensajeDe(e)) }
  }

  const cambiarEstado = async (c: Cita, estado: string) => {
    if (estado === c.estado) return
    try { reemplazar(await api.put(`/api/citas/${c.id}`, { estado })) } catch (e) { toast.error(mensajeDe(e)) }
  }
  const eliminar = async (c: Cita) => {
    if (!await confirmar({
      titulo: 'Eliminar turno',
      mensaje: 'El turno desaparece de la agenda y no se puede recuperar.',
      detalle: 'Si el turno ya se atendió o el cliente no vino, es mejor cambiarle el estado a "Atendida" o "Cancelada": así queda el registro de lo que pasó.',
      confirmarTexto: 'Eliminar turno',
    })) return
    try {
      await api.del(`/api/citas/${c.id}`)
      setAbierta(null)
      setCitas(prev => prev.filter(x => x.id !== c.id))
      toast.success('Turno eliminado')
    } catch (e) { toast.error(mensajeDe(e)) }
  }

  const abrirHueco = (inicio: Date, fin: Date | null, conHora: boolean) =>
    setNuevo({ fecha: aFecha(inicio), hora: conHora ? aHora(inicio) : undefined, horaFin: fin ? aHora(fin) : undefined })
  // El botón propone el día que se está mirando, o hoy si está a la vista
  const diaPropuesto = () => {
    const hoy = new Date()
    return rango && (hoy < rango.desde || hoy >= rango.hasta) ? aFecha(rango.desde) : aFecha(hoy)
  }

  // Agenda de un día en PDF, para el mostrador
  const imprimir = () => {
    const dia = vista === 'timeGridDay' && rango ? rango.fecha : new Date()
    const lista = visibles.filter(c => aFecha(new Date(c.fecha_hora)) === aFecha(dia))
    const texto = mayus(dia.toLocaleDateString('es-PE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))
    const doc = new jsPDF({ unit: 'mm', format: 'a4' })
    doc.setFillColor(...PDF_MARCA); doc.rect(0, 0, 210, 20, 'F')
    doc.setTextColor(255, 255, 255); doc.setFontSize(14); doc.setFont('helvetica', 'bold')
    doc.text(`${clinicaActual().nombre} — Agenda del día`, 14, 9)
    doc.setFontSize(10); doc.setFont('helvetica', 'normal'); doc.text(texto, 14, 16)
    if (!lista.length) { doc.setTextColor(80); doc.text('Sin turnos para este día.', 14, 30) } else {
      autoTable(doc, {
        startY: 26,
        head: [['Hora', 'Paciente', 'Especie', 'Dueño', 'Teléfono', 'Motivo', 'Doctor', 'Estado']],
        body: lista.map(c => [aHora(new Date(c.fecha_hora)), c.paciente_nombre ?? '—', c.paciente_especie ?? '—', c.propietario ?? '—',
          c.telefono ?? '—', c.motivo ?? '—', c.veterinario_nombre ?? 'Sin asignar', estadoLabel(c.estado)]),
        styles: { fontSize: 9, cellPadding: 2 }, headStyles: { fillColor: PDF_MARCA }, margin: { left: 14, right: 14 },
      })
    }
    doc.save(`Agenda_${aFecha(dia)}.pdf`)
  }

  const cerrarAsistente = () => { setNuevo(null); setEditando(null) }

  return (
    <div className="animar" style={{ flex: 1, minWidth: 0, padding: '16px 32px 32px', width: '100%' }}>
      <Row justify="space-between" align="bottom" gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col flex="auto">
          <Text type="secondary">
            {activas} turno{activas === 1 ? '' : 's'} a la vista{porConfirmar > 0 && ` · ${porConfirmar} por confirmar`}
          </Text>
          <Title level={2} style={{ margin: '4px 0 0', fontSize: MEDIDAS.tituloSeccion, fontWeight: 500, lineHeight: '32px' }}>Turnos y agenda</Title>
        </Col>
        <Col>
          <Space wrap>
            <Button icon={<PrinterOutlined />} onClick={imprimir}>{vista === 'timeGridDay' ? 'Imprimir día' : 'Imprimir hoy'}</Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setNuevo({ fecha: diaPropuesto() })}>Nuevo turno</Button>
          </Space>
        </Col>
      </Row>

      {error && <Alert type="error" showIcon title={error} style={{ marginBottom: 16 }} action={<Button size="small" onClick={cargar}>Reintentar</Button>} />}
      {movido && (
        <Alert type="success" showIcon closable onClose={() => setMovido(null)} title={movido.texto} style={{ marginBottom: 16 }}
          action={<Button size="small" onClick={deshacer}>Deshacer</Button>} />
      )}

      <Card className="tarjeta-viva tarjeta-calendario" styles={{ body: { padding: 0 } }}>
        <Flex justify="space-between" align="center" gap={12} wrap style={{ padding: '12px 16px', background: BRAND.panel }}>
          <Flex align="center" gap={4}>
            <Button type="text" icon={<LeftOutlined />} aria-label="Anterior" onClick={() => mando.current?.ir('prev')} />
            <Button onClick={() => mando.current?.ir('today')}>Hoy</Button>
            <Button type="text" icon={<RightOutlined />} aria-label="Siguiente" onClick={() => mando.current?.ir('next')} />
            <Text strong style={{ fontSize: 16, marginLeft: 8 }}>{mayus(rango?.titulo ?? '')}</Text>
            {cargando && <Spin size="small" style={{ marginLeft: 8 }} />}
          </Flex>
          <Segmented<Vista> block={movil} size={movil ? 'small' : 'middle'} style={movil ? { width: '100%' } : undefined} options={VISTAS} value={vista} onChange={v => mando.current?.ver(v)} />
        </Flex>
        <Flex gap={6} wrap align="center" style={{ padding: '8px 16px', borderBottom: `1px solid ${BRAND.border}` }}>
          <Tag.CheckableTag checked={filtro === null} onChange={() => setFiltro(null)}>Todos</Tag.CheckableTag>
          {doctores.map(d => (
            <Tag.CheckableTag key={d.id} checked={filtro === d.id} onChange={si => setFiltro(si ? d.id : null)}>
              <span aria-hidden style={{ display: 'inline-block', width: 9, height: 9, borderRadius: '50%', marginRight: 6, background: colores.get(d.id), outline: '1px solid #fff' }} />
              {d.nombre}
            </Tag.CheckableTag>
          ))}
          {!movil && <Text type="secondary" style={{ fontSize: 12, marginLeft: 'auto' }}>Toca un hueco para agendar · arrastra un turno para moverlo</Text>}
        </Flex>
        <Calendario ref={mando} citas={visibles} vista={vista} colorDe={colorDe}
          onVista={v => { setVista(v); localStorage.setItem(CLAVE_VISTA, v) }} onRango={setRango}
          onAbrir={c => setAbierta(c.id)} onHueco={abrirHueco} onMover={mover} />
      </Card>

      <DetalleTurno cita={cita} onCerrar={() => setAbierta(null)} onEstado={cambiarEstado} onEliminar={eliminar}
        onEditar={c => { setAbierta(null); setEditando(c) }}
        onAtender={c => navigate(`/consultas/${c.paciente_id}`, { state: { citaId: c.id } })}
        onFicha={c => navigate(`/pacientes/${c.paciente_id}/historial`)} />

      {(nuevo || editando) && (
        <AsistenteTurno
          key={editando?.id ?? 'nuevo'} editCita={editando} doctores={doctores}
          fechaInicial={nuevo?.fecha ?? ''} horaInicial={nuevo?.hora} horaFinInicial={nuevo?.horaFin} doctorInicial={filtro}
          onCerrar={cerrarAsistente} onIrAClientes={() => navigate('/clientes')}
          onGuardado={async () => { await cargar(); cerrarAsistente(); toast.success(editando ? 'Turno actualizado' : 'Turno agendado') }}
        />
      )}
    </div>
  )
}
