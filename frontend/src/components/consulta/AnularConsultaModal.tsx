import { useState } from 'react'
import { Alert, Flex, Input, Modal, Typography } from 'antd'
import { api } from '../../services/api'
import { useToast } from '../Toast'
import { fechaPeru } from '@src/utils/historiaClinica'
import type { Historia } from '@src/utils/historiaClinica'

const { Text } = Typography

/** Anular una consulta. No se borra: sale del historial y queda guardada con quién, cuándo y por qué. */
export default function AnularConsultaModal({ historia, pacienteId, onCerrar, onAnulada }: {
  historia: Historia
  pacienteId: string | number
  onCerrar: () => void
  onAnulada: (h: Historia) => void
}) {
  const toast = useToast()
  const [motivo, setMotivo] = useState('')
  const [guardando, setGuardando] = useState(false)

  const anular = async () => {
    if (guardando) return
    if (motivo.trim().length < 5) { toast.error('Escribe por qué se anula la consulta.'); return }
    setGuardando(true)
    try {
      await api.post(`/api/pacientes/${pacienteId}/historias/${historia.id}/anular`, { motivo: motivo.trim() })
      toast.success('Consulta anulada. Quedó guardada con su motivo.')
      onAnulada(historia)
    } catch (e) {
      toast.error((e as Error).message)
      setGuardando(false)
    }
  }

  return (
    <Modal open onCancel={onCerrar} destroyOnHidden mask={{ closable: false }}
      title={`Anular la consulta del ${fechaPeru((historia.fecha || historia.creado_en) as string)}`}
      okText="Anular consulta" okButtonProps={{ danger: true }} cancelText="Cancelar"
      onOk={anular} confirmLoading={guardando}>
      <Flex vertical gap={14} style={{ paddingTop: 8 }}>
        <Alert type="warning" showIcon
          title="La consulta no se borra: deja de contar en el historial y se puede revisar en «Consultas anuladas». Los medicamentos en curso se suspenden; la receta y los documentos se conservan." />
        <Flex vertical gap={6}>
          <label htmlFor="anular-consulta-motivo"><Text strong>Motivo *</Text></label>
          <Input id="anular-consulta-motivo" size="large" autoFocus maxLength={300}
            placeholder="Ej. se registró en el paciente equivocado"
            value={motivo} onChange={e => setMotivo(e.target.value)} onPressEnter={anular} />
        </Flex>
      </Flex>
    </Modal>
  )
}
