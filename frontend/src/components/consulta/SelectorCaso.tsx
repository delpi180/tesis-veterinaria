/**
 * Caso de prueba al que pertenece la consulta que se está midiendo.
 *
 * El código (V01, G03…) viaja con la historia y es lo que une cada medición con su
 * caso: así el tiempo se puede anotar, exportar y volver a encontrar. Al elegirlo se
 * muestra el texto del caso para leerlo o dictarlo. Solo aparece con los módulos de
 * tesis; en una consulta real se deja vacío.
 */
import { useEffect, useState } from 'react'
import { Alert, Card, Flex, Select, Tag, Typography } from 'antd'
import { ExperimentOutlined } from '@ant-design/icons'
import type { CasoMedicion } from '@src/data/casosMedicion'

interface Props {
  value: string | null
  onChange: (codigo: string | null) => void
}

export default function SelectorCaso({ value, onChange }: Props) {
  const [casos, setCasos] = useState<CasoMedicion[]>([])

  // Los 60 textos pesan ~25 KB: se bajan solo cuando esta pantalla los necesita.
  useEffect(() => {
    let vigente = true
    import('@src/data/casosMedicion').then(m => { if (vigente) setCasos(m.CASOS_MEDICION) })
    return () => { vigente = false }
  }, [])

  const caso = casos.find(c => c.id === value)

  return (
    <Card size="small" styles={{ body: { padding: 12 } }}>
      <Flex vertical gap={10}>
        <Flex align="center" gap={8} wrap>
          <ExperimentOutlined />
          <Typography.Text strong>Caso de la medición</Typography.Text>
          <Select
            showSearch allowClear placeholder="Elige el caso (V01, G03…)" style={{ minWidth: 300, flex: '1 1 300px' }}
            value={value ?? undefined} onChange={(v?: string) => onChange(v ?? null)}
            optionFilterProp="label" loading={casos.length === 0}
            options={casos.map(c => ({ value: c.id, label: `${c.id} · ${c.tipo} · ${c.paciente}` }))}
          />
        </Flex>
        {!value && (
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Si es una consulta real, déjalo vacío. Para una medición, elígelo antes de empezar: sin código no se puede trazar.
          </Typography.Text>
        )}
        {caso && (
          <Alert
            type="info" showIcon={false}
            title={<Flex align="center" gap={8} wrap><Tag color="green" style={{ margin: 0 }}>{caso.id}</Tag><span>{caso.tipo}</span></Flex>}
            description={<Typography.Paragraph copyable style={{ margin: 0 }}>{caso.texto}</Typography.Paragraph>}
          />
        )}
      </Flex>
    </Card>
  )
}
