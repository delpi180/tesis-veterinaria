import { DatePicker, Grid } from 'antd'
import type { DatePickerProps } from 'antd'
import dayjs from 'dayjs'

interface Props extends Pick<DatePickerProps, 'id' | 'size' | 'style' | 'allowClear' | 'autoFocus' | 'aria-label'> {
  /** «2026-10-21», o «2026-10-21T14:30» con `conHora`. Vacío = sin fecha. */
  value?: string | null
  onChange?: (valor: string) => void
  max?: string
  conHora?: boolean
}

/**
 * Fecha siempre en día/mes/año. El campo del navegador (`type="date"`) la muestra en el
 * idioma del equipo: en uno en inglés salía 12/30/2026. Entra y sale el mismo texto que aquel.
 */
export default function CampoFecha({ value, onChange, max, conHora = false, style, ...resto }: Props) {
  const movil = !Grid.useBreakpoint().md
  const fecha = value ? dayjs(value) : null
  return (
    <DatePicker
      {...resto}
      value={fecha?.isValid() ? fecha : null}
      format={conHora ? 'DD/MM/YYYY HH:mm' : 'DD/MM/YYYY'}
      placeholder={conHora ? 'dd/mm/aaaa hh:mm' : 'dd/mm/aaaa'}
      showTime={conHora ? { format: 'HH:mm' } : false}
      needConfirm={false}
      maxDate={max ? dayjs(max) : undefined}
      inputReadOnly={movil}       // en el celular, el teclado taparía el calendario
      style={{ width: '100%', ...style }}
      onChange={d => onChange?.(d ? d.format(conHora ? 'YYYY-MM-DDTHH:mm' : 'YYYY-MM-DD') : '')}
    />
  )
}
