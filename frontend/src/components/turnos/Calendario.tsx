/**
 * Calendario de turnos: mes, semana, día y lista. Se arrastra un turno para
 * moverlo, se estira para alargarlo y se toca un hueco para agendar.
 */
import { useEffect, useImperativeHandle, useMemo, useRef } from 'react'
import type { CSSProperties, Ref } from 'react'
import FullCalendar from '@fullcalendar/react'
import dayGrid from '@fullcalendar/daygrid'
import timeGrid from '@fullcalendar/timegrid'
import list from '@fullcalendar/list'
import interaction from '@fullcalendar/interaction'
import es from '@fullcalendar/core/locales/es'
import type { EventContentArg, EventInput } from '@fullcalendar/core'
import type { CitaTurno } from './AsistenteTurno'

export type Vista = 'dayGridMonth' | 'timeGridWeek' | 'timeGridDay' | 'listWeek'
export interface Cita extends CitaTurno {
  paciente_especie?: string | null
  cliente_id?: number | null
  telefono?: string | null
  veterinario_nombre?: string | null
}
export interface MandoCalendario { ir: (a: 'prev' | 'next' | 'today') => void; ver: (v: Vista, fecha?: Date) => void }

const MEDIA_HORA = 30 * 60_000
export const finDe = (c: Cita) => (c.fecha_fin ? new Date(c.fecha_fin) : new Date(+new Date(c.fecha_hora) + MEDIA_HORA))
const hhmm = (d: Date) => d.toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

function Turno({ arg }: { arg: EventContentArg }) {
  const c = arg.event.extendedProps.cita as Cita | undefined
  if (!c) return <div className="turno" style={{ '--turno': '#2e6d5a' } as CSSProperties}>{arg.timeText}</div>
  const color = arg.event.extendedProps.color as string
  const corto = arg.view.type === 'dayGridMonth'
  return (
    <div className={`turno ${c.estado}`} style={{ '--turno': color } as CSSProperties}
      title={`${hhmm(new Date(c.fecha_hora))} · ${c.paciente_nombre ?? ''} · ${c.motivo ?? ''} · ${c.veterinario_nombre ?? 'Sin doctor'}`}>
      <div>{!arg.view.type.startsWith('list') && <span className="hora">{hhmm(new Date(c.fecha_hora))} </span>}<b>{c.paciente_nombre ?? '(sin nombre)'}</b>
        {!corto && c.motivo ? ` · ${c.motivo}` : ''}</div>
      {!corto && <div>{[c.propietario, c.veterinario_nombre ?? 'Sin doctor'].filter(Boolean).join(' · ')}</div>}
    </div>
  )
}

export default function Calendario({ ref, citas, vista, colorDe, onRango, onVista, onAbrir, onHueco, onMover }: {
  ref?: Ref<MandoCalendario>
  citas: Cita[]
  vista: Vista
  colorDe: (c: Cita) => string
  onRango: (r: { desde: Date; hasta: Date; titulo: string; fecha: Date }) => void
  onVista: (v: Vista) => void
  onAbrir: (c: Cita) => void
  onHueco: (inicio: Date, fin: Date | null, conHora: boolean) => void
  /** Devuelve false si no se pudo mover: el turno vuelve a su sitio. */
  onMover: (c: Cita, inicio: Date, fin: Date) => Promise<boolean>
}) {
  const fc = useRef<FullCalendar>(null)
  useImperativeHandle(ref, () => ({
    ir: a => fc.current?.getApi()[a](),
    ver: (v, fecha) => { if (fecha) fc.current?.getApi().changeView(v, fecha); else fc.current?.getApi().changeView(v) },
  }), [])

  const eventos = useMemo<EventInput[]>(() => citas.map(c => ({
    id: String(c.id), title: c.paciente_nombre ?? '', start: c.fecha_hora, end: finDe(c).toISOString(),
    // Lo ya atendido o cancelado es historia: no se arrastra por error
    editable: c.estado === 'pendiente' || c.estado === 'confirmada',
    extendedProps: { cita: c, color: colorDe(c) },
  })), [citas, colorDe])

  // La agenda enseña de 8 a 20 h, pero se estira si hay un turno fuera de esas horas
  const [desde, hasta] = useMemo(() => {
    const ini = citas.map(c => new Date(c.fecha_hora).getHours())
    const fin = citas.map(c => finDe(c).getHours() + 1)
    return [Math.min(8, ...ini), Math.min(24, Math.max(20, ...fin))]
  }, [citas])

  // Al cambiar el ancho del menú o abrir en segundo plano, el calendario recalcula su tamaño
  const caja = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!caja.current || typeof ResizeObserver === 'undefined') return
    const o = new ResizeObserver(() => fc.current?.getApi().updateSize())
    o.observe(caja.current)
    return () => o.disconnect()
  }, [])

  const mover = async (info: { event: { start: Date | null; end: Date | null; extendedProps: Record<string, unknown> }; revert: () => void }) => {
    const c = info.event.extendedProps.cita as Cita
    const inicio = info.event.start
    if (!inicio) { info.revert(); return }
    const fin = info.event.end ?? new Date(+inicio + (+finDe(c) - +new Date(c.fecha_hora)))
    if (!await onMover(c, inicio, fin)) info.revert()
  }

  return (
    <div ref={caja}>
      <FullCalendar
        ref={fc} plugins={[dayGrid, timeGrid, list, interaction]} locale={es} initialView={vista} headerToolbar={false}
        events={eventos} eventContent={arg => <Turno arg={arg} />} height="auto" stickyHeaderDates={false}
        firstDay={1} allDaySlot={false} nowIndicator slotDuration="00:30:00"
        slotMinTime={`${desde}:00:00`} slotMaxTime={`${hasta}:00:00`}
        slotLabelFormat={{ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }}
        eventTimeFormat={{ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }}
        businessHours={{ daysOfWeek: [1, 2, 3, 4, 5, 6], startTime: '08:00', endTime: '20:00' }}
        dayMaxEvents={4} moreLinkContent={n => `+${n.num} más`} noEventsContent="No hay turnos en estas fechas"
        views={{ timeGridWeek: { dayHeaderFormat: { weekday: 'short', day: 'numeric' } } }}
        navLinks navLinkDayClick={d => { fc.current?.getApi().changeView('timeGridDay', d) }}
        eventStartEditable eventDurationEditable longPressDelay={350} selectable selectMirror selectLongPressDelay={350}
        datesSet={a => {
          onVista(a.view.type as Vista)
          onRango({ desde: a.start, hasta: a.end, titulo: a.view.title, fecha: a.view.calendar.getDate() })
        }}
        eventClick={i => { i.jsEvent.preventDefault(); onAbrir(i.event.extendedProps.cita as Cita) }}
        dateClick={i => onHueco(i.date, null, !i.allDay)}
        // Un toque ya lo atiende dateClick; aquí solo llega quien arrastra para marcar la duración
        select={i => { if (!i.allDay && +i.end - +i.start > MEDIA_HORA) onHueco(i.start, i.end, true) }}
        eventDrop={mover} eventResize={mover}
      />
    </div>
  )
}
