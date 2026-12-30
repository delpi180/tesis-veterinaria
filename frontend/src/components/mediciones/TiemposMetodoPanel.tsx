import { useCallback, useEffect, useMemo, useState } from 'react'
import { Alert, Button, Card, Col, Collapse, Empty, Flex, Row, Select, Skeleton, Switch, Table, Tag, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import { DownloadOutlined, FilePdfOutlined, ReloadOutlined } from '@ant-design/icons'
import { api } from '../../services/api'
import { exportarPDF, exportarXLSX } from '../../utils/exportUtils'
import { CASOS_MEDICION } from '@src/data/casosMedicion'
import MoverConsulta from './MoverConsulta'
import { mensajeDe, Seccion } from './comun'

const { Text } = Typography

type Metodo = 'ia' | 'manual'

interface Fila {
  id: number; caso: string | null; fecha: string | null; paciente: string; paciente_id: number; veterinario: string | null
  total_s: number | null; grabacion_s: number | null; transcripcion_s: number | null; extraccion_s: number | null
  revision_s: number | null; guardado_s: number | null; latencia_ia_s: number | null
}
interface Resumen { n: number; media: number | null; mediana: number | null; sd: number | null; p95: number | null }
interface Datos { filas: Fila[]; resumen: Record<string, Resumen>; casos: string[] }

const mmss = (s?: number | null) => (s == null ? '—' : `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`)
const s1 = (s?: number | null) => (s == null ? '—' : `${s.toFixed(1)} s`)
const n1 = (s?: number | null) => (s == null ? '' : Number(s.toFixed(2)))
const fechaCorta = (f?: string | null) =>
  f ? new Date(f).toLocaleString('es-PE', { day: '2-digit', month: 'short', hourCycle: 'h23', hour: '2-digit', minute: '2-digit' }) : '—'

const TITULO: Record<Metodo, string> = {
  ia: 'Registro con IA (por voz)',
  manual: 'Registro manual (escribiendo)',
}

/**
 * Las mediciones de UN método, una fila por historia y con el código de su caso.
 * Lo que se exporta de aquí (PDF para anotar, Excel para calcular) es la base de las
 * comparaciones de la tesis.
 */
export default function TiemposMetodoPanel({ metodo }: { metodo: Metodo }) {
  const [d, setD] = useState<Datos | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [conSinCaso, setConSinCaso] = useState(false)
  const [moviendo, setMoviendo] = useState<Fila | null>(null)
  const esIA = metodo === 'ia'

  const cargar = useCallback(() => {
    setCargando(true); setError(null)
    api.get(`/api/mediciones/tiempos?metodo=${metodo}&solo_con_caso=${!conSinCaso}`)
      .then((r: Datos) => setD(r))
      .catch((e: unknown) => setError(mensajeDe(e)))
      .finally(() => setCargando(false))
  }, [metodo, conSinCaso])
  useEffect(() => { cargar() }, [cargar])

  const asignarCaso = async (id: number, codigo: string | null) => {
    try {
      await api.put(`/api/mediciones/historias/${id}/caso`, { caso_codigo: codigo })
      cargar()
    } catch (e) { setError(mensajeDe(e)) }
  }

  const faltan = useMemo(() => {
    const medidos = new Set(d?.casos ?? [])
    return CASOS_MEDICION.filter(c => !medidos.has(c.id))
  }, [d])

  // ── Exportación: las mismas columnas en PDF y Excel ─────────────────────────
  const columnasExport = esIA
    ? ['Caso', 'Fecha', 'Veterinario', 'Dictado (s)', 'Voz a texto (s)', 'Texto a historia (s)', 'Latencia IA (s)',
       'Revision (s)', 'Total hasta guardar (m:ss)', 'Guardado (s)']
    : ['Caso', 'Fecha', 'Veterinario', 'Total hasta guardar (m:ss)', 'Guardado (s)']
  const filaExport = (f: Fila, paraPDF: boolean): (string | number)[] => {
    const num = (v: number | null) => (paraPDF ? (v == null ? '-' : v.toFixed(1)) : n1(v))
    const total = paraPDF ? mmss(f.total_s) : (f.total_s ?? '')
    const base = [f.caso ?? '', f.fecha ? new Date(f.fecha).toLocaleString('es-PE') : '', f.veterinario ?? '']
    return esIA
      ? [...base, num(f.grabacion_s), num(f.transcripcion_s), num(f.extraccion_s), num(f.latencia_ia_s), num(f.revision_s), total, num(f.guardado_s)]
      : [...base, total, num(f.guardado_s)]
  }

  const exportarEnPDF = () => {
    if (!d?.filas.length) return
    const r = d.resumen
    const lineas = [
      `Método: ${TITULO[metodo]}  ·  ${d.filas.length} mediciones  ·  ${d.casos.length} casos distintos`,
      `Total hasta guardar: mediana ${mmss(r.total_s?.mediana)}, media ${mmss(r.total_s?.media)}, p95 ${mmss(r.total_s?.p95)}` +
        (esIA ? `  ·  Latencia IA: mediana ${s1(r.latencia_ia_s?.mediana)}` : ''),
    ]
    // La última columna queda libre y alta: es para anotar a mano.
    exportarPDF(
      `Mediciones - ${TITULO[metodo]}`,
      [...columnasExport, 'Anotaciones'],
      d.filas.map(f => [...filaExport(f, true), '']),
      'landscape',
      { lineas, altoFila: 13, columnStyles: { [columnasExport.length]: { minCellWidth: esIA ? 40 : 90 } } },
    )
  }
  const exportarEnExcel = () => {
    if (!d?.filas.length) return
    void exportarXLSX(`Mediciones - ${TITULO[metodo]}`, columnasExport, d.filas.map(f => filaExport(f, false)))
  }

  const opcionesCaso = CASOS_MEDICION.map(c => ({ value: c.id, label: `${c.id} · ${c.tipo}` }))
  const numCol = (titulo: string, k: keyof Fila): TableColumnsType<Fila>[number] => ({
    title: titulo, dataIndex: k, align: 'right', render: (v: number | null) => s1(v),
  })
  const columnas: TableColumnsType<Fila> = [
    {
      title: 'Caso', dataIndex: 'caso', width: 150, fixed: 'left',
      render: (c: string | null, f) => (
        <Select
          size="small" showSearch allowClear placeholder="Sin caso" style={{ width: 130 }}
          value={c ?? undefined} options={opcionesCaso} optionFilterProp="label"
          status={c ? undefined : 'warning'} onChange={(v?: string) => { void asignarCaso(f.id, v ?? null) }}
        />
      ),
    },
    {
      title: 'Mascota', dataIndex: 'paciente',
      render: (nombre: string, f) => (
        <Flex align="center" gap={6}>
          <span>{nombre}</span>
          <Button type="link" size="small" onClick={() => setMoviendo(f)}>Mover</Button>
        </Flex>
      ),
    },
    { title: 'Fecha', dataIndex: 'fecha', render: (f: string | null) => fechaCorta(f) },
    { title: 'Veterinario', dataIndex: 'veterinario', render: (v: string | null) => v ?? '—' },
    ...(esIA ? [
      numCol('Dictado', 'grabacion_s'), numCol('Voz a texto', 'transcripcion_s'), numCol('Texto a historia', 'extraccion_s'),
      { title: 'Latencia IA', dataIndex: 'latencia_ia_s', align: 'right' as const, render: (v: number | null) => <Text strong>{s1(v)}</Text> },
      numCol('Revisión', 'revision_s'),
    ] : []),
    { title: 'Total hasta guardar', dataIndex: 'total_s', align: 'right', render: (v: number | null) => <Text strong>{mmss(v)}</Text> },
    numCol('Guardado', 'guardado_s'),
  ]

  const kpi = (t: string, valor: string, nota: string) => (
    <Col xs={12} md={6} key={t}>
      <Card size="small" className="tarjeta-viva">
        <Text type="secondary" style={{ fontSize: 12 }}>{t}</Text>
        <div style={{ fontSize: 24, fontWeight: 600, lineHeight: '32px' }}>{valor}</div>
        <Text type="secondary" style={{ fontSize: 12 }}>{nota}</Text>
      </Card>
    </Col>
  )

  if (cargando && !d) return <Card><Skeleton active paragraph={{ rows: 5 }} /></Card>

  const r = d?.resumen
  return (
    <Flex vertical gap={16}>
      {error && <Alert type="error" showIcon title={error} closable onClose={() => setError(null)} />}

      {moviendo && (
        <MoverConsulta consulta={moviendo} onCerrar={() => setMoviendo(null)}
          onMovida={() => { setMoviendo(null); cargar() }} />
      )}

      <Row gutter={[12, 12]}>
        {kpi('Mediciones', String(d?.filas.length ?? 0), `${d?.casos.length ?? 0} de ${CASOS_MEDICION.length} casos`)}
        {kpi('Total hasta guardar', mmss(r?.total_s?.mediana), `mediana · media ${mmss(r?.total_s?.media)} · p95 ${mmss(r?.total_s?.p95)}`)}
        {esIA
          ? kpi('Latencia del sistema', s1(r?.latencia_ia_s?.mediana), `mediana · voz a texto + texto a historia`)
          : kpi('Desviación', mmss(r?.total_s?.sd), 'del tiempo total')}
        {kpi('Guardado', s1(r?.guardado_s?.mediana), 'mediana · lo que tarda el sistema en guardar')}
      </Row>

      <Seccion
        titulo={TITULO[metodo]}
        nota={esIA
          ? 'Una fila por historia dictada. Dictado = cuánto hablas; latencia IA = lo que esperas por el sistema; revisión = desde que la IA responde hasta Guardar.'
          : 'Una fila por historia escrita a mano. El tiempo cuenta desde que eliges «Escribir» hasta que pulsas Guardar.'}
        extra={
          <Flex gap={8} wrap align="center">
            <Text type="secondary" style={{ fontSize: 12 }}>Incluir sin caso</Text>
            <Switch size="small" checked={conSinCaso} onChange={setConSinCaso} />
            <Button icon={<ReloadOutlined />} onClick={cargar} loading={cargando}>Actualizar</Button>
            <Button type="primary" icon={<FilePdfOutlined />} disabled={!d?.filas.length} onClick={exportarEnPDF}>PDF para anotar</Button>
            <Button icon={<DownloadOutlined />} disabled={!d?.filas.length} onClick={exportarEnExcel}>Excel</Button>
          </Flex>
        }
      >
        {!d?.filas.length ? (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={<>
            <Text strong>Aún no hay mediciones {esIA ? 'con voz' : 'manuales'}</Text><br />
            <Text type="secondary">
              En <strong>Consultas</strong> elige el caso, luego <strong>{esIA ? 'Dictar' : 'Escribir'}</strong>, llena la historia y guarda.
            </Text>
          </>} />
        ) : (
          <Table<Fila> rowKey="id" size="small" columns={columnas} dataSource={d.filas} scroll={{ x: 'max-content' }}
            pagination={{ pageSize: 20, hideOnSinglePage: true, showSizeChanger: false }} />
        )}
      </Seccion>

      <Collapse
        items={[{
          key: 'faltan',
          label: <>Casos sin medir con este método <Tag style={{ marginLeft: 6 }}>{faltan.length}</Tag></>,
          children: faltan.length === 0
            ? <Text type="success">Están los {CASOS_MEDICION.length} casos.</Text>
            : <Flex gap={6} wrap>{faltan.map(c => <Tag key={c.id} title={`${c.tipo} · ${c.paciente}`}>{c.id}</Tag>)}</Flex>,
        }]}
      />
    </Flex>
  )
}
