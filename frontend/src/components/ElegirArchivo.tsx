import { Button, Flex, Typography, Upload } from 'antd'
import { CloseOutlined, PaperClipOutlined } from '@ant-design/icons'

/** Botón para elegir un archivo, con el nombre del elegido al lado. No lo sube: solo lo entrega. */
export default function ElegirArchivo({ archivo, onElegir, block = false }: {
  archivo: File | null
  onElegir: (f: File | null) => void
  block?: boolean
}) {
  return (
    <Flex align="center" gap={8} style={{ minWidth: 0, maxWidth: '100%', width: block ? '100%' : undefined }}>
      <Upload showUploadList={false} beforeUpload={f => { onElegir(f); return false }}>
        <Button icon={<PaperClipOutlined />}>{archivo ? 'Cambiar archivo' : 'Elegir archivo'}</Button>
      </Upload>
      {archivo && (
        <>
          <Typography.Text ellipsis={{ tooltip: archivo.name }} style={{ maxWidth: 220, minWidth: 0 }}>{archivo.name}</Typography.Text>
          <Button type="text" size="small" icon={<CloseOutlined />} aria-label="Quitar el archivo elegido" onClick={() => onElegir(null)} />
        </>
      )}
    </Flex>
  )
}
