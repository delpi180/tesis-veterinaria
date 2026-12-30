/** Todo lo que se puede hacer con un turno, a un toque. */
import { Button, Drawer, Flex, Grid, Segmented, Tag, Typography } from 'antd'
import {
  CalendarOutlined, DeleteOutlined, EditOutlined, MedicineBoxOutlined, PhoneOutlined, UserOutlined, WhatsAppOutlined,
} from '@ant-design/icons'
import { estadoLabel, ESTADOS_CITA, waRecordatorio } from '../../utils/citas'
import { finDe, type Cita } from './Calendario'

const { Text, Title } = Typography
const hora = (d: Date) => d.toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

export default function DetalleTurno({ cita, onCerrar, onAtender, onEditar, onEliminar, onEstado, onFicha }: {
  cita: Cita | null
  onCerrar: () => void
  onAtender: (c: Cita) => void
  onEditar: (c: Cita) => void
  onEliminar: (c: Cita) => void
  onEstado: (c: Cita, estado: string) => void
  onFicha: (c: Cita) => void
}) {
  const movil = !Grid.useBreakpoint().md
  const c = cita
  const inicio = c ? new Date(c.fecha_hora) : null
  const porAtender = c?.estado === 'pendiente' || c?.estado === 'confirmada'
  const dato = (icono: React.ReactNode, texto: React.ReactNode) => <Flex gap={10} align="baseline">{icono}<span>{texto}</span></Flex>
  return (
    <Drawer open={!!c} onClose={onCerrar} placement={movil ? 'bottom' : 'right'} size={movil ? '78vh' : 400} title="Turno">
      {c && inicio && (
        <Flex vertical gap={18}>
          <div>
            <Title level={4} style={{ margin: 0 }}>{c.paciente_nombre ?? '(sin nombre)'}</Title>
            <Text type="secondary">{[c.paciente_especie, c.motivo].filter(Boolean).join(' · ')}</Text>
          </div>
          <Flex vertical gap={8}>
            {dato(<CalendarOutlined />, <>
              {inicio.toLocaleDateString('es-PE', { weekday: 'long', day: 'numeric', month: 'long' })}, {hora(inicio)} – {hora(finDe(c))}</>)}
            {dato(<MedicineBoxOutlined />, c.veterinario_nombre ?? <Tag color="warning">Sin doctor asignado</Tag>)}
            {c.propietario && dato(<UserOutlined />, c.propietario)}
            {c.telefono && dato(<PhoneOutlined />, <a href={`tel:${c.telefono}`}>{c.telefono}</a>)}
          </Flex>
          {c.notas && <Text type="secondary">{c.notas}</Text>}
          <Flex vertical gap={6}>
            <Text strong>Estado</Text>
            <Segmented block size="small" value={c.estado} onChange={v => onEstado(c, String(v))}
              options={ESTADOS_CITA.map(e => ({ value: e, label: estadoLabel(e) }))} />
          </Flex>
          <Flex vertical gap={8}>
            {porAtender && <Button type="primary" size="large" icon={<MedicineBoxOutlined />} onClick={() => onAtender(c)}>Atender ahora</Button>}
            {porAtender && c.telefono && (
              <Button icon={<WhatsAppOutlined />} target="_blank" rel="noopener noreferrer"
                href={waRecordatorio(c.telefono, c.propietario, c.paciente_nombre, c)}>Recordar por WhatsApp</Button>
            )}
            <Button icon={<EditOutlined />} onClick={() => onEditar(c)}>Editar turno</Button>
            <Button icon={<UserOutlined />} onClick={() => onFicha(c)}>Ver ficha e historial</Button>
            <Button type="text" danger icon={<DeleteOutlined />} onClick={() => onEliminar(c)}>Eliminar turno</Button>
          </Flex>
          {c.creado_por && <Text type="secondary" style={{ fontSize: 12 }}>
            Agendado por {c.creado_por}{c.actualizado_por && c.actualizado_por !== c.creado_por ? ` · última edición: ${c.actualizado_por}` : ''}</Text>}
        </Flex>
      )}
    </Drawer>
  )
}
