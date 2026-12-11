/** Frecuencia, duración y «Tratamiento crónico» de una línea del Rp., como en Volki. */
import { Checkbox, InputNumber, Select, Space } from 'antd'
import { UNIDADES_DURACION, UNIDADES_FRECUENCIA, conDuracion, conFrecuencia } from '@src/utils/historiaClinica'
import type { ItemTratamiento } from '@src/utils/historiaClinica'

interface Props {
  item: ItemTratamiento
  fila: string
  onChange: (cambios: Partial<ItemTratamiento>) => void
}

const unidades = (lista: string[]) => lista.map(v => ({ value: v, label: v }))

export function CampoFrecuencia({ item, fila, onChange }: Props) {
  const valor = item.frecuencia_valor ? Number(item.frecuencia_valor) : null
  const unidad = item.frecuencia_unidad || 'horas'
  return (
    <Space.Compact block>
      <InputNumber
        min={1} max={999} precision={0} value={valor} style={{ width: '100%' }} placeholder="12"
        aria-label={`Frecuencia, ${fila}`} onChange={v => onChange(conFrecuencia(v ? String(v) : '', unidad))}
      />
      <Select
        value={unidad} style={{ width: 120 }} options={unidades(UNIDADES_FRECUENCIA)}
        aria-label={`Unidad de frecuencia, ${fila}`} onChange={(u: string) => onChange(conFrecuencia(valor ? String(valor) : '', u))}
      />
    </Space.Compact>
  )
}

export function CampoDuracion({ item, fila, onChange }: Props) {
  // Lo guardado antes solo tenía días
  const crudo = item.duracion_valor || item.duracion_dias
  const valor = crudo ? Number(crudo) : null
  const unidad = item.duracion_valor ? (item.duracion_unidad || 'días') : 'días'
  return (
    <Space.Compact block>
      <InputNumber
        min={1} max={365} precision={0} value={item.cronico ? null : valor} disabled={item.cronico} style={{ width: '100%' }}
        placeholder="5" aria-label={`Duración del tratamiento, ${fila}`}
        onChange={v => onChange(conDuracion(v ? String(v) : '', unidad))}
      />
      <Select
        value={unidad} disabled={item.cronico} style={{ width: 120 }} options={unidades(UNIDADES_DURACION)}
        aria-label={`Unidad de duración, ${fila}`} onChange={(u: string) => onChange(conDuracion(valor ? String(valor) : '', u))}
      />
    </Space.Compact>
  )
}

export function CampoCronico({ item, fila, onChange }: Props) {
  return (
    <Checkbox
      checked={!!item.cronico} aria-label={`Tratamiento crónico, ${fila}`}
      onChange={e => onChange(e.target.checked ? { cronico: true, duracion_valor: '', duracion_dias: '' } : { cronico: false })}
    >
      Crónico
    </Checkbox>
  )
}
