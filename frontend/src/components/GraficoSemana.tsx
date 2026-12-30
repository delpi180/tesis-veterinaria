import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BRAND } from '@src/core/color'

export interface DiaConsultas {
  dia: string
  consultas: number
  /** true para el día de hoy: se pinta con el acento cálido. */
  hoy: boolean
}

/**
 * Consultas por día de la semana. Usa recharts, la misma librería que el resto de
 * los gráficos: con `@ant-design/plots` la portada descargaba más de 800 KB extra
 * para dibujar siete barras. Sigue en su archivo para cargarse aparte.
 */
export default function GraficoSemana({ datos, alto = 220 }: { datos: DiaConsultas[]; alto?: number }) {
  return (
    <ResponsiveContainer width="100%" height={alto}>
      <BarChart data={datos} margin={{ top: 12, right: 0, left: -28, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke={BRAND.border} />
        <XAxis dataKey="dia" tickLine={false} axisLine={false} tick={{ fontSize: 13, fill: BRAND.textSecondary }} />
        <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: BRAND.textSecondary }} />
        <Tooltip cursor={{ fill: BRAND.panel }} formatter={v => [v as number, 'Consultas']} />
        <Bar dataKey="consultas" radius={[6, 6, 0, 0]} maxBarSize={36} isAnimationActive={false}>
          {datos.map(d => <Cell key={d.dia} fill={d.hoy ? BRAND.accent : '#b3d6c9'} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
