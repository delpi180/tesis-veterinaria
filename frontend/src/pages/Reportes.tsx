import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import { Alert, Button, Card, Col, DatePicker, Empty, Flex, Progress, Row, Segmented, Skeleton, Space, Table, Tag, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import {
  ArrowDownOutlined, ArrowUpOutlined, BarChartOutlined, CreditCardOutlined, DownloadOutlined, RiseOutlined,
  ShoppingOutlined, TeamOutlined,
} from '@ant-design/icons'
import { api } from '../services/api'
import { Panel } from '../components/PanelLista'
import { BRAND } from '@src/core/color'
import { MEDIDAS } from '@src/core/medidas'

const { Title, Text } = Typography

const GraficoIngresos = lazy(() => import('../components/GraficoIngresos'))

interface Cifras { ingreso: number; ventas: number; ticket: number; consultas: number; mascotas_nuevas: number }
interface ItemTop { nombre: string; cantidad: number; monto: number }
interface AtencionDoctor { doctor: string; atenciones: number }
interface DatosReporte {
  desde: string
  hasta: string
  dias: number
  actual: Cifras
  anterior: Cifras
  ingresos_por_dia: { fecha: string; total: number; ventas: number }[]
  metodos_pago: { metodo: string; cantidad: number; total: number }[]
  ingreso_total: number
  total_ventas: number
  top_productos: ItemTop[]
  top_servicios: ItemTop[]
  atenciones_por_doctor: AtencionDoctor[]
}

const fmtMoneda = (n: number | string) =>
  `S/ ${Number(n).toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
const mensajeDe = (e: unknown) => (e instanceof Error ? e.message : 'Ocurrió un error.')

type Periodo = [Dayjs, Dayjs]
const PERIODOS: Record<string, () => Periodo> = {
  '7 días': () => [dayjs().subtract(6, 'day'), dayjs()],
  '30 días': () => [dayjs().subtract(29, 'day'), dayjs()],
  'Este mes': () => [dayjs().startOf('month'), dayjs()],
  '90 días': () => [dayjs().subtract(89, 'day'), dayjs()],
}
const INICIAL = '30 días'

/** Cuánto cambió frente al periodo anterior. Sin base de comparación no se inventa un porcentaje. */
function Cambio({ actual, anterior }: { actual: number; anterior: number }) {
  if (!anterior) return <Text type="secondary" style={{ fontSize: 13 }}>Sin datos previos</Text>
  const pct = Math.round(((actual - anterior) / anterior) * 100)
  if (pct === 0) return <Text type="secondary" style={{ fontSize: 13 }}>Igual que el periodo anterior</Text>
  return (
    <Tag color={pct > 0 ? 'green' : 'red'} icon={pct > 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />} style={{ marginInlineEnd: 0 }}>
      {Math.abs(pct)} % vs. anterior
    </Tag>
  )
}

const columnasTop = (primera: string): TableColumnsType<ItemTop> => [
  { title: primera, dataIndex: 'nombre', render: (n: string) => <Text strong>{n}</Text> },
  { title: 'Cant.', dataIndex: 'cantidad', align: 'center' },
  { title: 'Monto', dataIndex: 'monto', align: 'right', render: (m: number) => <Text strong>{fmtMoneda(m)}</Text> },
]

const SinDatos = <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin datos en el periodo." />

export default function Reportes() {
  const [data, setData] = useState<DatosReporte | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [periodo, setPeriodo] = useState<Periodo>(PERIODOS[INICIAL])
  const [atajo, setAtajo] = useState<string>(INICIAL)

  const cargar = useCallback(async ([desde, hasta]: Periodo) => {
    setCargando(true)
    try {
      setData(await api.get(`/api/dashboard/reportes?desde=${desde.format('YYYY-MM-DD')}&hasta=${hasta.format('YYYY-MM-DD')}`))
      setError(null)
    } catch (e) {
      setError(mensajeDe(e))
    } finally {
      setCargando(false)
    }
  }, [])

  useEffect(() => { cargar(periodo) }, [periodo, cargar])

  const exportarCSV = () => {
    if (!data) return
    const lineas = ['Tipo,Nombre,Cantidad,Monto']
    data.ingresos_por_dia.forEach(r => lineas.push(`Ingreso diario,${r.fecha},${r.ventas},${r.total}`))
    data.metodos_pago.forEach(r => lineas.push(`Método de pago,${r.metodo},${r.cantidad},${r.total}`))
    data.top_productos.forEach(r => lineas.push(`Producto,"${r.nombre}",${r.cantidad},${r.monto}`))
    data.top_servicios.forEach(r => lineas.push(`Servicio,"${r.nombre}",${r.cantidad},${r.monto}`))
    data.atenciones_por_doctor.forEach(r => lineas.push(`Atencion,"${r.doctor}",${r.atenciones},`))
    const csv = '﻿' + lineas.join('\r\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }))
    const a = document.createElement('a')
    a.href = url; a.download = `reporte_${data.desde}_a_${data.hasta}.csv`; a.click()
    URL.revokeObjectURL(url)
  }

  const tarjetas = data ? [
    { titulo: 'Ingresos', valor: fmtMoneda(data.actual.ingreso), a: data.actual.ingreso, b: data.anterior.ingreso },
    { titulo: 'Ventas', valor: data.actual.ventas, a: data.actual.ventas, b: data.anterior.ventas },
    { titulo: 'Ticket promedio', valor: fmtMoneda(data.actual.ticket), a: data.actual.ticket, b: data.anterior.ticket },
    { titulo: 'Consultas', valor: data.actual.consultas, a: data.actual.consultas, b: data.anterior.consultas },
  ] : []
  const maxAtenciones = Math.max(1, ...(data?.atenciones_por_doctor ?? []).map(d => d.atenciones))

  return (
    <div className="animar" style={{ flex: 1, minWidth: 0, padding: '16px 32px 32px', width: '100%' }}>
      <Row justify="space-between" align="bottom" gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col flex="auto">
          <Text type="secondary">Cómo va la clínica y qué cambió frente al periodo anterior</Text>
          <Title level={2} style={{ margin: '4px 0 0', fontSize: MEDIDAS.tituloSeccion, fontWeight: 500, lineHeight: '32px' }}>
            Reportes
          </Title>
        </Col>
        <Col>
          <Button icon={<DownloadOutlined />} disabled={!data} onClick={exportarCSV}>Exportar</Button>
        </Col>
      </Row>

      <Space orientation="vertical" size={16} style={{ width: '100%' }}>
        <Card className="tarjeta-viva animar" styles={{ body: { padding: '12px 20px' } }}>
          <Flex gap={12} wrap align="center">
            <Segmented value={atajo} options={Object.keys(PERIODOS)}
              onChange={v => { setAtajo(v); setPeriodo(PERIODOS[v]()) }} />
            <DatePicker.RangePicker value={periodo} format="DD/MM/YYYY" allowClear={false} aria-label="Periodo"
              disabledDate={d => d.isAfter(dayjs(), 'day')}
              onChange={v => { if (v?.[0] && v[1]) { setAtajo(''); setPeriodo([v[0], v[1]]) } }} />
          </Flex>
        </Card>

        {error && <Alert type="error" showIcon title={error} action={<Button size="small" onClick={() => cargar(periodo)}>Reintentar</Button>} />}

        {cargando && !data ? <Card><Skeleton active paragraph={{ rows: 6 }} /></Card> : data && !error && (
          <>
            <Row gutter={[16, 16]}>
              {tarjetas.map((t, i) => (
                <Col key={t.titulo} xs={12} lg={6}>
                  <Card className="tarjeta-viva animar" style={{ animationDelay: `${i * 60}ms`, height: '100%' }}
                    styles={{ body: { padding: '18px clamp(14px, 4vw, 24px)' } }}>
                    <Text type="secondary">{t.titulo}</Text>
                    <div style={{ fontSize: 'clamp(19px, 5vw, 28px)', fontWeight: 700, lineHeight: '40px', whiteSpace: 'nowrap' }}>{t.valor}</div>
                    <Cambio actual={t.a} anterior={t.b} />
                  </Card>
                </Col>
              ))}
            </Row>

            <Row gutter={[16, 16]}>
              <Col xs={24} lg={16}>
                <Panel titulo="Ingresos por día" icono={<RiseOutlined />}
                  accion={<Text type="secondary">{data.dias} día{data.dias === 1 ? '' : 's'}</Text>}>
                  <div style={{ padding: '8px 12px 12px 4px' }}>
                    <Suspense fallback={<Skeleton.Node active style={{ width: '100%', height: 260 }}>{' '}</Skeleton.Node>}>
                      <GraficoIngresos datos={data.ingresos_por_dia} />
                    </Suspense>
                  </div>
                </Panel>
              </Col>
              <Col xs={24} lg={8}>
                <Panel titulo="Cómo pagan" icono={<CreditCardOutlined />}>
                  <div style={{ padding: '12px 20px' }}>
                    {data.metodos_pago.length === 0 ? SinDatos : data.metodos_pago.map(m => (
                      <div key={m.metodo} style={{ marginBottom: 12 }}>
                        <Flex justify="space-between">
                          <Text strong style={{ textTransform: 'capitalize' }}>{m.metodo}</Text>
                          <Text>{fmtMoneda(m.total)}</Text>
                        </Flex>
                        <Progress percent={Math.round((m.total / (data.actual.ingreso || 1)) * 100)} strokeColor={BRAND.primary} size="small" />
                      </div>
                    ))}
                  </div>
                </Panel>
              </Col>
            </Row>

            <Row gutter={[16, 16]}>
              <Col xs={24} lg={12}>
                <Panel titulo="Productos más vendidos" icono={<ShoppingOutlined />}>
                  <Table<ItemTop> rowKey="nombre" size="middle" pagination={false} columns={columnasTop('Producto')}
                    dataSource={data.top_productos} locale={{ emptyText: SinDatos }} scroll={{ x: 'max-content' }} />
                </Panel>
              </Col>
              <Col xs={24} lg={12}>
                <Panel titulo="Servicios más vendidos" icono={<BarChartOutlined />}>
                  <Table<ItemTop> rowKey="nombre" size="middle" pagination={false} columns={columnasTop('Servicio')}
                    dataSource={data.top_servicios} locale={{ emptyText: SinDatos }} scroll={{ x: 'max-content' }} />
                </Panel>
              </Col>
            </Row>

            <Panel titulo="Atenciones por doctor" icono={<TeamOutlined />}>
              <div style={{ padding: '12px 20px' }}>
                {data.atenciones_por_doctor.length === 0 ? SinDatos : data.atenciones_por_doctor.map(d => (
                  <div key={d.doctor} style={{ marginBottom: 12 }}>
                    <Text strong>{d.doctor}</Text>
                    <Progress percent={(d.atenciones / maxAtenciones) * 100} strokeColor={BRAND.primary}
                      format={() => <Text>{d.atenciones}</Text>} />
                  </div>
                ))}
              </div>
            </Panel>
          </>
        )}
      </Space>
    </div>
  )
}
