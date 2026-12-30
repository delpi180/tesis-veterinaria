import { describe, it, expect, vi, afterEach } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import CampoDictado from './CampoDictado'

globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver

/** Reconocedor de mentira: la prueba decide qué «oye» y cuándo se corta. */
class Falso {
  static ultimo: Falso
  onresult; onerror; onend
  arranques = 0
  constructor() { Falso.ultimo = this }
  start() { this.arranques++ }
  stop() { this.onend() }
  abort() {}
  oye(...t: string[]) { this.onresult({ resultIndex: 0, results: t.map(x => ({ isFinal: true, 0: { transcript: x } })) }) }
}
const Prueba = ({ alFin, inicial = '' }) => {
  const [v, setV] = useState(inicial)
  return <CampoDictado valor={v} onCambio={setV} onDictado={alFin} etiqueta="Texto" />
}
const texto = () => (screen.getByLabelText('Texto') as HTMLTextAreaElement).value

afterEach(() => { cleanup(); delete (window as unknown as Record<string, unknown>).webkitSpeechRecognition })

describe('CampoDictado', () => {
  it('escribe mientras se habla, sigue tras un silencio y entrega el texto completo al final', () => {
    (window as unknown as Record<string, unknown>).webkitSpeechRecognition = Falso
    const alFin = vi.fn()
    render(<Prueba alFin={alFin} inicial="una consulta" />)
    fireEvent.click(screen.getByRole('button', { name: /Dictar/ }))
    act(() => Falso.ultimo.oye('dos amoxicilinas'))
    expect(texto()).toBe('una consulta, dos amoxicilinas')
    act(() => Falso.ultimo.onend())                       // Chrome corta solo
    expect(Falso.ultimo.arranques).toBe(2)
    act(() => Falso.ultimo.oye('paga con Yape'))
    fireEvent.click(screen.getByRole('button', { name: /Listo/ }))
    expect(alFin).toHaveBeenCalledWith('una consulta, dos amoxicilinas paga con Yape')
  })

  it('sin permiso de micrófono lo explica y deja escribir', () => {
    (window as unknown as Record<string, unknown>).webkitSpeechRecognition = Falso
    render(<Prueba alFin={() => {}} />)
    fireEvent.click(screen.getByRole('button', { name: /Dictar/ }))
    act(() => { Falso.ultimo.onerror({ error: 'not-allowed' }); Falso.ultimo.onend() })
    expect(screen.getByText(/no tiene permiso/)).toBeTruthy()
    fireEvent.change(screen.getByLabelText('Texto'), { target: { value: 'a mano' } })
    expect(texto()).toBe('a mano')
  })
})
