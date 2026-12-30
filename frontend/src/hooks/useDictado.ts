import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Dictado en vivo con el reconocimiento de voz del propio navegador (Chrome y Edge).
 * El texto aparece mientras se habla y no necesita claves ni servidor.
 *
 * El audio lo procesa el fabricante del navegador, no este sistema: por eso se
 * avisa junto al botón.
 */
interface Resultado { isFinal: boolean; 0: { transcript: string } }
interface Reconocedor {
  lang: string; continuous: boolean; interimResults: boolean
  onresult: ((e: { resultIndex: number; results: ArrayLike<Resultado> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void; stop: () => void; abort: () => void
}
type Fabrica = new () => Reconocedor

const fabrica = (): Fabrica | undefined => {
  if (typeof window === 'undefined') return undefined
  const w = window as unknown as { SpeechRecognition?: Fabrica; webkitSpeechRecognition?: Fabrica }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}
export const hayDictadoEnVivo = () => !!fabrica()

export function useDictado({ alCambiar, alTerminar, alFallar }: {
  /** Texto dictado en esta tanda, incluido lo que aún se está reconociendo. */
  alCambiar: (texto: string) => void
  alTerminar: (texto: string) => void
  /** `sin_servicio`: el navegador no puede reconocer voz; conviene grabar y enviar el audio. */
  alFallar: (motivo: 'permiso' | 'sin_servicio' | 'silencio') => void
}) {
  const [escuchando, setEscuchando] = useState(false)
  const rec = useRef<Reconocedor | null>(null)
  const activo = useRef(false)
  const avisos = useRef({ alCambiar, alTerminar, alFallar })
  useEffect(() => { avisos.current = { alCambiar, alTerminar, alFallar } })
  useEffect(() => () => { activo.current = false; rec.current?.abort() }, [])

  const empezar = useCallback(() => {
    const F = fabrica()
    if (!F) { avisos.current.alFallar('sin_servicio'); return }
    let fijo = ''       // de los tramos que el navegador ya cerró
    let tramo = ''      // del tramo en curso
    let ultimo = ''
    let fallo: 'permiso' | 'sin_servicio' | null = null
    const r = new F()
    r.lang = 'es-PE'; r.continuous = true; r.interimResults = true
    r.onresult = e => {
      tramo = Array.from({ length: e.results.length }, (_, i) => e.results[i][0].transcript.trim()).join(' ')
      ultimo = `${fijo} ${tramo}`.trim()
      avisos.current.alCambiar(ultimo)
    }
    r.onerror = e => {
      if (e.error === 'not-allowed' || e.error === 'audio-capture') fallo = 'permiso'
      else if (e.error !== 'no-speech' && e.error !== 'aborted') fallo = 'sin_servicio'
    }
    r.onend = () => {
      fijo = `${fijo} ${tramo}`.trim(); tramo = ''
      // Chrome corta solo tras un silencio: mientras no se pulse «Detener», se sigue.
      if (activo.current && !fallo) { try { r.start(); return } catch { /* ya no se puede: se cierra */ } }
      activo.current = false
      setEscuchando(false)
      if (fallo) avisos.current.alFallar(fallo)
      else if (ultimo) avisos.current.alTerminar(ultimo)
      else avisos.current.alFallar('silencio')
    }
    rec.current = r
    activo.current = true
    setEscuchando(true)
    try { r.start() } catch { activo.current = false; setEscuchando(false); avisos.current.alFallar('sin_servicio') }
  }, [])

  const detener = useCallback(() => { activo.current = false; rec.current?.stop() }, [])
  return { escuchando, empezar, detener }
}
