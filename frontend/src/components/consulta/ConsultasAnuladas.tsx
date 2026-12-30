import { useEffect, useState } from 'react'
import { Collapse, Flex, Typography } from 'antd'
import { api } from '../../services/api'
import { fechaHoraPeru, fechaPeru } from '@src/utils/historiaClinica'
import type { Historia } from '@src/utils/historiaClinica'

type Anulada = Historia & { anulada_en: string; anulada_por: string | null; anulada_motivo: string | null }

/** Las consultas anuladas del paciente, plegadas al final. Si no hay ninguna, no ocupa sitio. */
export default function ConsultasAnuladas({ pacienteId, refresco }: { pacienteId: string | number; refresco: number }) {
  const [lista, setLista] = useState<Anulada[]>([])
  useEffect(() => {
    let vigente = true
    api.get(`/api/pacientes/${pacienteId}/historias-anuladas`)
      .then(r => { if (vigente) setLista(Array.isArray(r) ? r : []) })
      .catch(() => { if (vigente) setLista([]) })
    return () => { vigente = false }
  }, [pacienteId, refresco])
  if (!lista.length) return null

  return (
    <Collapse items={[{
      key: 'anuladas', label: `Consultas anuladas (${lista.length})`,
      children: (
        <Flex vertical gap={16}>
          {lista.map(h => (
            <div key={h.id}>
              <Typography.Text strong delete>{fechaPeru((h.fecha || h.creado_en) as string)} · {h.motivo_consulta || '(sin motivo)'}</Typography.Text>
              {h.diagnostico_presuntivo && <div>Diagnóstico: {h.diagnostico_presuntivo}</div>}
              <div>Motivo de la anulación: {h.anulada_motivo}</div>
              <Typography.Text type="secondary">La anuló {h.anulada_por ?? 'un veterinario'} el {fechaHoraPeru(h.anulada_en)}</Typography.Text>
            </div>
          ))}
        </Flex>
      ),
    }]} />
  )
}
