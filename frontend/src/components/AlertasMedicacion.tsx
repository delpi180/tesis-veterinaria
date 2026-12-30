import { useEffect, useState } from 'react'
import { Alert, Flex } from 'antd'
import { api } from '../services/api'

interface Alerta { nivel: 'alta' | 'media'; tipo: string; medicamento: string; mensaje: string }

/**
 * Alergias, interacciones y duplicados de lo que se está recetando, mientras se
 * escribe. Avisa pero no bloquea: la decisión es del veterinario. Las reglas viven
 * en el servidor (`services/seguridad_medicacion.py`).
 */
export default function AlertasMedicacion({ pacienteId, medicamentos }: {
  pacienteId?: number | string
  medicamentos: (string | null | undefined)[]
}) {
  const [resultado, setResultado] = useState<{ clave: string; alertas: Alerta[]; fallo: boolean } | null>(null)
  // Texto y no arreglo: el arreglo es nuevo en cada render y dispararía el efecto sin parar.
  const clave = JSON.stringify(medicamentos.map(m => (m ?? '').trim()).filter(m => m.length >= 4))
  const hay = clave !== '[]'

  useEffect(() => {
    if (!pacienteId || !hay) return
    let vigente = true   // si se sigue escribiendo, la respuesta anterior ya no vale
    const espera = setTimeout(() => {
      api.post(`/api/pacientes/${pacienteId}/revisar-medicacion`, { medicamentos: JSON.parse(clave) })
        .then((r: { alertas: Alerta[] }) => { if (vigente) setResultado({ clave, alertas: r.alertas, fallo: false }) })
        .catch(() => { if (vigente) setResultado({ clave, alertas: [], fallo: true }) })
    }, 500)
    return () => { vigente = false; clearTimeout(espera) }
  }, [pacienteId, clave, hay])

  if (!hay || !resultado) return null
  // Un silencio por falla de red parecería «todo bien»: se dice que no se revisó.
  if (resultado.fallo) return <Alert type="warning" showIcon title="No se pudo revisar alergias e interacciones. Verifícalas en la ficha." />
  if (!resultado.alertas.length) return null

  const grave = resultado.alertas.some(a => a.nivel === 'alta')
  return (
    <Alert
      role="alert" type={grave ? 'error' : 'warning'} showIcon style={{ marginBottom: 12 }}
      title={grave ? 'Revisa esta medicación antes de guardar' : 'Ten en cuenta'}
      description={
        <Flex vertical gap={4}>
          {resultado.alertas.map(a => <span key={a.mensaje}>{a.mensaje}</span>)}
          <span style={{ fontSize: 12, opacity: 0.75 }}>Aviso automático de apoyo: no reemplaza el criterio del veterinario.</span>
        </Flex>
      }
    />
  )
}
