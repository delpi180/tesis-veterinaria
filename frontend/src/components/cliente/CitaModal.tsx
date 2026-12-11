/** Agendar un turno desde la ficha: es el mismo formulario de la pantalla de Turnos. */
import { useEffect, useState } from 'react'
import { api } from '../../services/api'
import { hoyISOPeru } from '@src/utils/historiaClinica'
import AsistenteTurno, { type Doctor } from '../turnos/AsistenteTurno'

interface Props {
  abierto: boolean
  paciente: { id: number; nombre: string } | null
  onCerrar: () => void
  onCreada: () => void
}

export default function CitaModal({ abierto, paciente, onCerrar, onCreada }: Props) {
  const [doctores, setDoctores] = useState<Doctor[]>([])

  useEffect(() => {
    if (!abierto) return
    api.get('/api/usuarios/doctores').then(setDoctores).catch(err => console.error('Error al obtener doctores:', err))
  }, [abierto])

  if (!abierto || !paciente) return null
  return (
    <AsistenteTurno editCita={null} paciente={paciente} fechaInicial={hoyISOPeru()} doctores={doctores}
      onCerrar={onCerrar} onGuardado={onCreada} />
  )
}
