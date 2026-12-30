/**
 * Un cuadro de texto que también se llena hablando. Primero usa el dictado en vivo
 * del navegador; si no lo hay, graba y lo transcribe el servidor. En los dos casos
 * el texto queda a la vista y se puede corregir antes de usarlo.
 */
import { useRef, useState } from 'react'
import { Alert, Button, Flex, Input, Typography } from 'antd'
import { AudioOutlined, LoadingOutlined, StopOutlined } from '@ant-design/icons'
import { authHeaders } from '../services/api'
import { useAudioRecorder } from '../hooks/useAudioRecorder'
import { hayDictadoEnVivo, useDictado } from '../hooks/useDictado'

const BASE_URL = import.meta.env.VITE_API_URL ?? ''
const MENSAJES = {
  permiso: 'El navegador no tiene permiso para usar el micrófono. Actívalo en el candado de la barra de direcciones, o escribe el texto.',
  silencio: 'No se escuchó nada. Acércate al micrófono e inténtalo de nuevo.',
}

export default function CampoDictado({ valor, onCambio, onDictado, etiqueta, placeholder, id, filas = 2, ocupado = false, children }: {
  valor: string
  onCambio: (texto: string) => void
  /** Al terminar de dictar, con el texto completo: para interpretarlo sin otro clic. */
  onDictado?: (texto: string) => void
  etiqueta: string
  placeholder?: string
  id?: string
  filas?: number
  ocupado?: boolean
  /** Botones que van al lado de «Dictar». */
  children?: React.ReactNode
}) {
  const [aviso, setAviso] = useState<string | null>(null)
  const [transcribiendo, setTranscribiendo] = useState(false)
  const [conServidor, setConServidor] = useState(() => !hayDictadoEnVivo())
  const previo = useRef('')       // lo que ya estaba escrito: el dictado se suma, no lo borra
  const { isRecording, seconds, micError, start, stop } = useAudioRecorder()

  const unir = (t: string) => [previo.current, t].filter(Boolean).join(previo.current && !/[.,;]$/.test(previo.current) ? ', ' : ' ')
  const terminar = (t: string) => { const todo = unir(t); onCambio(todo); onDictado?.(todo) }

  const vivo = useDictado({
    alCambiar: t => onCambio(unir(t)),
    alTerminar: terminar,
    alFallar: motivo => {
      if (motivo !== 'sin_servicio') { setAviso(MENSAJES[motivo]); return }
      setConServidor(true)
      setAviso('El dictado en vivo no está disponible en este navegador. Pulsa «Dictar» otra vez para grabar el audio.')
    },
  })

  const grabando = vivo.escuchando || isRecording
  const pulsar = async () => {
    setAviso(null)
    if (vivo.escuchando) { vivo.detener(); return }
    if (!conServidor) { previo.current = valor.trim(); vivo.empezar(); return }
    if (!isRecording) { previo.current = valor.trim(); await start(); return }
    const audio = await stop()
    if (!audio) return
    setTranscribiendo(true)
    try {
      const fd = new FormData()
      fd.append('audio', audio, 'dictado.webm')
      const r = await fetch(`${BASE_URL}/api/transcribe`, { method: 'POST', body: fd, headers: authHeaders() })
      if (!r.ok) throw new Error()
      const { transcripcion } = await r.json()
      if (transcripcion?.trim()) terminar(transcripcion.trim())
      else setAviso(MENSAJES.silencio)
    } catch {
      setAviso('No se pudo transcribir el audio. Escribe el texto: el resto funciona igual.')
    } finally {
      setTranscribiendo(false)
    }
  }

  return (
    <Flex vertical gap={8}>
      <Input.TextArea id={id} value={valor} onChange={e => onCambio(e.target.value)} autoSize={{ minRows: filas, maxRows: 12 }}
        placeholder={placeholder} aria-label={etiqueta} readOnly={vivo.escuchando} />
      <Flex gap={8} align="center" wrap>
        <Button danger={grabando} type={grabando ? 'primary' : 'default'} className={grabando ? 'grabando' : undefined}
          disabled={ocupado || transcribiendo} onClick={pulsar}
          icon={transcribiendo ? <LoadingOutlined /> : grabando ? <StopOutlined /> : <AudioOutlined />}>
          {transcribiendo ? 'Transcribiendo…' : grabando ? `Listo${isRecording ? ` (${seconds}s)` : ''}` : 'Dictar'}
        </Button>
        {!grabando && children}
        <Typography.Text type="secondary" style={{ fontSize: 12 }} role="status">
          {grabando ? 'Te escucho. Pulsa «Listo» al terminar.'
            : !conServidor && 'El reconocimiento de voz lo hace tu navegador.'}
        </Typography.Text>
      </Flex>
      {(aviso || micError) && <Alert type="warning" showIcon title={aviso ?? micError} />}
    </Flex>
  )
}
