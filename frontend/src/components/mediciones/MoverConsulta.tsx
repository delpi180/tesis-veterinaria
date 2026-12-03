/**
 * Pasa una consulta registrada en la mascota equivocada a la que corresponde.
 * Conserva fecha, veterinario, código de caso y tiempos; queda en la bitácora.
 */
import { useRef, useState } from 'react'
import { Alert, Flex, Modal, Select, Typography } from 'antd'
import { api } from '../../services/api'
import { mensajeDe } from './comun'

interface Mascota { id: number; nombre: string; especie: string | null; raza: string | null; propietario: string | null }
interface Props {
  consulta: { id: number; caso: string | null; paciente: string; paciente_id: number }
  onCerrar: () => void
  onMovida: () => void
}

export default function MoverConsulta({ consulta, onCerrar, onMovida }: Props) {
  const [mascotas, setMascotas] = useState<Mascota[]>([])
  const [destino, setDestino] = useState<number>()
  const [buscando, setBuscando] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const ultima = useRef('')

  const buscar = async (q: string) => {
    ultima.current = q
    if (!q.trim()) { setMascotas([]); return }
    setBuscando(true)
    try {
      const r: Mascota[] = await api.get(`/api/pacientes/buscar?q=${encodeURIComponent(q.trim())}`)
      // Solo vale la respuesta de lo último que se escribió.
      if (ultima.current === q) setMascotas(r.filter(m => m.id !== consulta.paciente_id))
    } catch (e) { setError(mensajeDe(e)) } finally { setBuscando(false) }
  }

  const mover = async () => {
    if (!destino) return
    setGuardando(true); setError(null)
    try {
      await api.put(`/api/mediciones/historias/${consulta.id}/paciente`, { paciente_id: destino })
      onMovida()
    } catch (e) { setError(mensajeDe(e)); setGuardando(false) }
  }

  return (
    <Modal open title="Mover consulta a otra mascota" okText="Mover" cancelText="Cancelar"
      onOk={() => { void mover() }} onCancel={onCerrar} confirmLoading={guardando} okButtonProps={{ disabled: !destino }}>
      <Flex vertical gap={12}>
        <Typography.Text>
          Consulta {consulta.caso ?? 'sin caso'}, ahora en <strong>{consulta.paciente}</strong>.
          Se conservan su fecha, su código y sus tiempos.
        </Typography.Text>
        <Select
          showSearch filterOption={false} placeholder="Escribe el nombre de la mascota correcta"
          value={destino} onChange={setDestino} onSearch={(q: string) => { void buscar(q) }} loading={buscando}
          notFoundContent={buscando ? 'Buscando…' : 'Sin resultados'}
          options={mascotas.map(m => ({
            value: m.id,
            label: [m.nombre, m.especie, m.raza, m.propietario && `de ${m.propietario}`].filter(Boolean).join(' · '),
          }))}
        />
        {error && <Alert type="error" showIcon title={error} />}
      </Flex>
    </Modal>
  )
}
