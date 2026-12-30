import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Col, Empty, Flex, Row, Select, Statistic, Typography } from 'antd'
import { DownloadOutlined, ReloadOutlined, SaveOutlined } from '@ant-design/icons'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../../services/api'
import { exportarXLSX } from '../../utils/exportUtils'
import { BRAND, ESTADO } from '@src/core/color'
import { mensajeDe, Seccion } from './comun'

const { Text } = Typography

interface Ruta { ruta: string; n: number; errores_5xx: number; p50_ms?: number | null; p95_ms?: number | null; max_ms?: number | null }
interface Ventana {
  ventana_seg: number; peticiones: number; rps: number
  errores_5xx: number; errores_4xx: number; tasa_error: number
  lat_p50_ms?: number | null; lat_p95_ms?: number | null; lat_p99_ms?: number | null; lat_max_ms?: number | null
  cpu_pct?: number | null; mem_mb?: number | null; mem_pct?: number | null; hilos?: number | null
  pool_en_uso?: number | null; pool_total?: number | null; en_vuelo_max: number
  rutas: Ruta[]
}
interface Muestra extends Ventana { id: number; fecha: string; build?: string | null }
interface Historial { intervalo_seg: number; muestras: Muestra[] }

const ms = (v?: number | null) => (v == null ? '—' : `${v} ms`)

/**
 * Las cuatro señales de infraestructura (latencia, tráfico, errores y saturación)
 * del servidor: la ventana en curso y el historial que se guarda cada minuto.
 * La latencia de la voz por etapa (Deepgram / OpenAI) está en «Métricas IA».
 */
export default function SistemaPanel() {
  const [actual, setActual] = useState<Ventana | null>(null)
  const [hist, setHist] = useState<Historial>({ intervalo_seg: 60, muestras: [] })
  const [horas, setHoras] = useState(24)
  const [error, setError] = useState<string | null>(null)
  const [aviso, setAviso] = useState<string | null>(null)

  const cargarActual = useCallback(() => {
    api.get('/api/mediciones/sistema/actual').then(setActual).catch((e: unknown) => setError(mensajeDe(e)))
  }, [])
  const cargarHist = useCallback(() => {
    api.get(`/api/mediciones/sistema?horas=${horas}`).then(setHist).catch((e: unknown) => setError(mensajeDe(e)))
  }, [horas])

  useEffect(() => { cargarHist() }, [cargarHist])
  useEffect(() => {
    cargarActual()
    const t = window.setInterval(cargarActual, 5000)
    return () => window.clearInterval(t)
  }, [cargarActual])

  const guardarAhora = async () => {
    setAviso(null)
    try {
      const r = await api.post('/api/mediciones/sistema/muestra', {})
      setAviso(r.guardada ? 'Muestra guardada.' : 'No hubo tráfico en la ventana: no se guardó nada.')
      cargarHist(); cargarActual()
    } catch (e) { setError(mensajeDe(e)) }
  }

  const m = hist.muestras
  const serie = [...m].reverse().map(x => ({
    hora: new Date(x.fecha).toLocaleTimeString('es-PE', { hourCycle: 'h23', hour: '2-digit', minute: '2-digit' }),
    p50: x.lat_p50_ms, p95: x.lat_p95_ms, p99: x.lat_p99_ms,
  }))

  const exportar = () => exportarXLSX(
    'Mediciones de infraestructura',
    ['Fecha', 'Ventana (s)', 'Peticiones', 'Peticiones/s', 'Errores 5xx', 'Errores 4xx', 'Tasa error 5xx',
      'Latencia p50 (ms)', 'Latencia p95 (ms)', 'Latencia p99 (ms)', 'Latencia max (ms)',
      'CPU (%)', 'Memoria (MB)', 'Memoria (%)', 'Hilos', 'Pool en uso', 'Pool total', 'Simultaneas max', 'Build'],
    m.map(x => [x.fecha, x.ventana_seg, x.peticiones, x.rps, x.errores_5xx, x.errores_4xx, x.tasa_error,
      x.lat_p50_ms, x.lat_p95_ms, x.lat_p99_ms, x.lat_max_ms, x.cpu_pct, x.mem_mb, x.mem_pct,
      x.hilos, x.pool_en_uso, x.pool_total, x.en_vuelo_max, x.build]),
  )

  // Una fila por (ventana, endpoint): sirve para ver cuál endpoint es el lento.
  const exportarRutas = () => exportarXLSX(
    'Mediciones de infraestructura por endpoint',
    ['Fecha ventana', 'Endpoint', 'Peticiones', 'p50 (ms)', 'p95 (ms)', 'max (ms)', 'Errores 5xx'],
    m.flatMap(x => (x.rutas ?? []).map(r => [x.fecha, r.ruta, r.n, r.p50_ms, r.p95_ms, r.max_ms, r.errores_5xx])),
  )

  const tarjeta = (titulo: string, filas: [string, string | number][], color?: string) => (
    <Col xs={24} sm={12} lg={6}>
      <Card size="small" title={titulo} style={color ? { borderColor: color } : undefined} styles={{ header: { background: BRAND.panel } }}>
        <Flex vertical gap={2}>
          {filas.map(([k, v]) => (
            <Flex key={k} justify="space-between"><Text type="secondary">{k}</Text><Text strong>{v}</Text></Flex>
          ))}
        </Flex>
      </Card>
    </Col>
  )

  return (
    <Flex vertical gap={16}>
      <Seccion titulo="Infraestructura del servidor"
        nota={`Ventana en curso (se refresca cada 5 s). Cada ${hist.intervalo_seg} s se guarda una muestra; los minutos sin tráfico no se guardan.`}
        extra={<Button type="primary" icon={<SaveOutlined />} onClick={guardarAhora}>Guardar muestra ahora</Button>}>
        {aviso && <Alert type="success" showIcon message={aviso} style={{ marginBottom: 12 }} closable onClose={() => setAviso(null)} />}
        {error && <Alert type="error" showIcon message={error} style={{ marginBottom: 12 }} closable onClose={() => setError(null)} />}
        {actual && (
          <Row gutter={[12, 12]}>
            {tarjeta('Latencia', [['p50', ms(actual.lat_p50_ms)], ['p95', ms(actual.lat_p95_ms)], ['p99', ms(actual.lat_p99_ms)], ['máximo', ms(actual.lat_max_ms)]])}
            {tarjeta('Tráfico', [['peticiones', actual.peticiones], ['por segundo', actual.rps], ['ventana', `${actual.ventana_seg} s`], ['simultáneas (máx)', actual.en_vuelo_max]])}
            {tarjeta('Errores', [['5xx (servidor)', actual.errores_5xx], ['tasa 5xx', `${(actual.tasa_error * 100).toFixed(2)} %`], ['4xx (cliente)', actual.errores_4xx]],
              actual.errores_5xx ? ESTADO.peligro : undefined)}
            {tarjeta('Saturación', [
              ['CPU', actual.cpu_pct != null ? `${actual.cpu_pct} %` : '—'],
              ['memoria', actual.mem_mb != null ? `${actual.mem_mb} MB` : '—'],
              ['pool de BD', actual.pool_total != null ? `${actual.pool_en_uso} / ${actual.pool_total}` : '—'],
              ['hilos', actual.hilos ?? '—'],
            ])}
          </Row>
        )}
      </Seccion>

      <Seccion titulo="Historial"
        extra={
          <Flex gap={8} wrap>
            <Select value={horas} onChange={setHoras} style={{ width: 130 }} options={[
              { value: 1, label: 'Última hora' }, { value: 6, label: '6 horas' },
              { value: 24, label: '24 horas' }, { value: 168, label: '7 días' },
            ]} />
            <Button icon={<ReloadOutlined />} onClick={cargarHist}>Actualizar</Button>
            <Button icon={<DownloadOutlined />} disabled={!m.length} onClick={() => { void exportar() }}>Excel</Button>
            <Button icon={<DownloadOutlined />} disabled={!m.length} onClick={() => { void exportarRutas() }}>Por endpoint</Button>
          </Flex>
        }>
        {m.length === 0 ? (
          <Empty description="Todavía no hay muestras guardadas. Usa el sistema un minuto o pulsa «Guardar muestra ahora»." />
        ) : (
          <>
            <Statistic title="Muestras" value={m.length} style={{ marginBottom: 8 }} />
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={serie} margin={{ top: 4, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="hora" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} unit=" ms" />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="p50" stroke={ESTADO.ok} dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="p95" stroke={BRAND.primary} dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="p99" stroke={ESTADO.peligro} dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </>
        )}
      </Seccion>
    </Flex>
  )
}
