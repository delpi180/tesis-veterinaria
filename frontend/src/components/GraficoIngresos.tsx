import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import dayjs from 'dayjs'
import { BRAND } from '@src/core/color'

export interface DiaIngreso { fecha: string; total: number; ventas: number }

const soles = (n: number) => `S/ ${n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

/** Ingresos día por día del periodo elegido en Reportes. */
export default function GraficoIngresos({ datos }: { datos: DiaIngreso[] }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <AreaChart data={datos} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid vertical={false} stroke={BRAND.border} />
        <XAxis dataKey="fecha" tickLine={false} axisLine={false} minTickGap={28}
          tickFormatter={f => dayjs(f).format('D MMM')} tick={{ fontSize: 12, fill: BRAND.textSecondary }} />
        <YAxis width={56} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: BRAND.textSecondary }}
          tickFormatter={n => Number(n).toLocaleString('es-PE')} />
        <Tooltip labelFormatter={f => dayjs(f as string).format('dddd D [de] MMMM')}
          formatter={(v, _n, p) => [`${soles(Number(v))} · ${p.payload.ventas} venta${p.payload.ventas === 1 ? '' : 's'}`, 'Ingresos']} />
        <Area type="linear" animationDuration={400} dataKey="total" stroke={BRAND.primary} strokeWidth={2} fill={BRAND.primary} fillOpacity={0.12}
          activeDot={{ r: 5 }} />
      </AreaChart>
    </ResponsiveContainer>
  )
}
