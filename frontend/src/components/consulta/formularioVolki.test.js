import { describe, it, expect } from 'vitest'
import {
  armarPayloadConsulta, buildPayload, formFromHistoria, formularioVacio,
  normalizarBorrador, ESTADOS_SISTEMA_VOLKI, edadLegible, proximasDosis, ultimoPeso, mezclarDatosIA, conDuracion,
} from '@src/utils/historiaClinica'

// El formulario nuevo guarda cuatro cosas que la consulta no tenía: veces al
// día, «a libre demanda», observaciones y productos aplicados. Si el payload las
// pierde, el doctor cree que quedaron anotadas y no es así.
const formBase = () => normalizarBorrador({})

describe('campos nuevos de la consulta estilo Volki', () => {
  it('manda veces al día, observaciones y libre demanda', () => {
    const p = buildPayload({
      ...formBase(), alimentacion_veces_dia: '2', alimentacion_cantidad_gr: '150',
      observaciones: 'Come bien',
    })
    expect(p.alimentacion_veces_dia).toBe(2)
    expect(p.alimentacion_cantidad_gr).toBe(150)
    expect(p.observaciones).toBe('Come bien')
    expect(p.alimentacion_libre_demanda).toBeNull()
  })

  it('a libre demanda no guarda cantidad ni veces al día', () => {
    // Los campos quedan deshabilitados; lo que se escribió antes de marcar no debe colarse
    const p = buildPayload({
      ...formBase(), alimentacion_libre_demanda: true,
      alimentacion_veces_dia: '3', alimentacion_cantidad_gr: '200',
    })
    expect(p.alimentacion_libre_demanda).toBe(true)
    expect(p.alimentacion_veces_dia).toBeNull()
    expect(p.alimentacion_cantidad_gr).toBeNull()
  })

  it('productos aplicados: guarda producto, nombre y cantidad; descarta filas vacías', () => {
    const p = buildPayload({
      ...formBase(),
      productos_aplicados: [
        { producto_id: 7, nombre: ' Suero 500 ml ', cantidad: 2 },
        { producto_id: null, nombre: '', cantidad: 1 },
        { producto_id: 9, nombre: 'Jeringa', cantidad: 0 },
      ],
    })
    expect(p.productos_aplicados).toEqual([{ producto_id: 7, nombre: 'Suero 500 ml', cantidad: 2 }])
  })

  it('sin productos aplicados manda nulo, no una lista vacía', () => {
    expect(buildPayload(formBase()).productos_aplicados).toBeNull()
  })

  it('la consulta nueva (Volki) conserva los campos nuevos', () => {
    const p = armarPayloadConsulta(
      {
        ...formBase(), observaciones: 'Volver en una semana', alimentacion_veces_dia: '2',
        productos_aplicados: [{ producto_id: 1, nombre: 'Suero', cantidad: 1 }],
        antecedentes: 'esto no es de Volki',
      },
      { editando: false, modo: 'manual', inicioMs: 1000, ahoraMs: 61000 },
    )
    expect(p.observaciones).toBe('Volver en una semana')
    expect(p.alimentacion_veces_dia).toBe(2)
    expect(p.productos_aplicados).toHaveLength(1)
    expect(p.antecedentes).toBeNull()
    expect(p.segundos_registro).toBe(60)
    expect(p.metodo_registro).toBe('manual')
  })

  it('al corregir una consulta guardada se vuelve a abrir con los campos nuevos y se mandan de nuevo', () => {
    const f = formFromHistoria({
      id: 5, observaciones: 'Control en 7 días', alimentacion_veces_dia: 3,
      alimentacion_libre_demanda: false,
      productos_aplicados: [{ producto_id: 4, nombre: 'Suero', cantidad: 2 }],
    })
    expect(f.observaciones).toBe('Control en 7 días')
    expect(f.alimentacion_veces_dia).toBe('3')
    expect(f.productos_aplicados).toEqual([{ producto_id: 4, nombre: 'Suero', cantidad: 2 }])
    const p = armarPayloadConsulta(f, { editando: true, modo: null, inicioMs: null })
    expect(p.productos_aplicados).toEqual([{ producto_id: 4, nombre: 'Suero', cantidad: 2 }])
    expect(p.segundos_registro).toBeUndefined()   // corregir no vuelve a medir
  })

  it('un borrador viejo, sin los campos nuevos, se completa solo', () => {
    const f = normalizarBorrador({ motivo_consulta: 'vómitos' })
    expect(f.alimentacion_libre_demanda).toBe(false)
    expect(f.productos_aplicados).toEqual([])
    expect(f.observaciones).toBe('')
  })

  it('marcar libre demanda o agregar un producto cuenta como formulario con algo escrito', () => {
    expect(formularioVacio(formBase())).toBe(true)
    expect(formularioVacio({ ...formBase(), alimentacion_libre_demanda: true })).toBe(false)
    expect(formularioVacio({
      ...formBase(), productos_aplicados: [{ producto_id: 1, nombre: 'Suero', cantidad: 1 }],
    })).toBe(false)
  })
})

describe('estados del examen particular con las palabras de Volki', () => {
  it('cambian los nombres pero no lo que se guarda', () => {
    expect(ESTADOS_SISTEMA_VOLKI.map(o => o.v)).toEqual(['normal', 'alterado', 'no_evaluado'])
    expect(ESTADOS_SISTEMA_VOLKI.map(o => o.l)).toEqual(['Normal', 'Anormal', 'No explorado'])
  })
})

describe('columna derecha del paciente', () => {
  it('la edad sale de la fecha de nacimiento', () => {
    expect(edadLegible({ fecha_nacimiento: '2024-04-10' }, '2026-10-21')).toBe('2 años y 6 meses')
    expect(edadLegible({ fecha_nacimiento: '2026-08-25' }, '2026-10-21')).toBe('1 mes')
  })

  it('sin fecha de nacimiento usa la edad anotada', () => {
    expect(edadLegible({ edad: 4 })).toBe('4 años')
    expect(edadLegible({ edad: 1 })).toBe('1 año')
    expect(edadLegible({})).toBeNull()
  })

  it('el último peso es el de la consulta más reciente que lo tenga', () => {
    const historias = [
      { id: 3, fecha: '2026-10-01T15:00:00Z', peso_kg: null },
      { id: 2, fecha: '2026-09-01T15:00:00Z', peso_kg: '12.3' },
      { id: 1, fecha: '2026-08-01T15:00:00Z', peso_kg: '11.0' },
    ]
    expect(ultimoPeso(historias).kg).toBe('12.3')
    expect(ultimoPeso([{ id: 9, peso_kg: null }])).toBeNull()
  })

  it('solo muestra las próximas dosis con fecha completa y de hoy en adelante, sin repetir', () => {
    const historias = [
      { id: 2, vacunas_items: [{ vacuna: 'Rabia', proxima_dosis: '2026-11-05' }, { vacuna: 'Triple', proxima_dosis: 'En 1 año' }] },
      { id: 1, vacunas_items: [{ vacuna: 'Rabia', proxima_dosis: '2026-11-05' }, { vacuna: 'Vieja', proxima_dosis: '2026-01-01' }] },
    ]
    expect(proximasDosis(historias, '2026-10-21')).toEqual([{ vacuna: 'Rabia', fecha: '2026-11-05' }])
  })
})

// Lo que entiende la IA (códigos y sistemas agrupados) tiene que caer en las casillas de Volki
describe('dictado volcado a las casillas de Volki', () => {
  const volcar = datos => mezclarDatosIA(formBase(), datos, [], true)

  it('mucosas, hidratación y alimentación quedan como texto de Volki', () => {
    const f = volcar({ mucosas: 'palidas', hidratacion: 'leve_5', alimentacion_tipo: 'balanceado premium' })
    expect(f.mucosas).toBe('Pálidas')
    expect(f.hidratacion).toBe('Deshidratación leve (5%)')
    expect(f.hidratacion_estado).toBe('alterado')
    expect(f.alimentacion_tipo).toBe('Balanceado')
    expect(f.alimentacion_observaciones).toBe('balanceado premium')
  })

  it('«sentidos» se reparte entre ojos y oídos, y «endocrino» va a observaciones', () => {
    const f = volcar({ examen_particular: { sentidos: 'secreción en ambos oídos', endocrino: 'tiroides normal' } })
    expect(f.examen_particular.oidos.detalle).toBe('secreción en ambos oídos')
    expect(f.examen_particular.ojos.detalle).toBe('')
    expect(f.observaciones).toContain('Endocrino: tiroides normal')
  })

  it('la receta pasa a frecuencia y duración con unidad; la vía no se pierde', () => {
    const [t] = volcar({
      tratamiento_items: [{ medicamento: 'Amoxicilina', dosis: '1 tableta', via: 'oral', frecuencia: 'cada 12 horas', duracion: '7 días' }],
    }).tratamiento_items
    expect(t.dosis).toBe('1 tableta, vía oral')
    expect([t.frecuencia_valor, t.frecuencia_unidad]).toEqual(['12', 'horas'])
    expect([t.duracion_valor, t.duracion_unidad]).toEqual(['7', 'días'])
  })

  it('semanas se convierten en días para el seguimiento y el crónico no tiene fin', () => {
    expect(conDuracion('2', 'semanas').duracion_dias).toBe(14)
    const p = buildPayload({
      ...formBase(), tratamiento_items: [{ medicamento: 'Fenobarbital', duracion_dias: 30, cronico: true }],
    })
    expect(p.tratamiento_items[0].duracion_dias).toBeNull()
    expect(p.tratamiento_items[0].cronico).toBe(true)
  })

  it('al corregir una consulta antigua se conservan los sistemas que ya no se piden', () => {
    const f = formFromHistoria({
      id: 1, mucosas: 'rosadas', hidratacion: 'normal', condicion_corporal: 5,
      examen_particular: { endocrino: { estado: 'normal', detalle: '' } },
    })
    expect([f.mucosas, f.hidratacion, f.hidratacion_estado, f.condicion_corporal]).toEqual(['Rosadas', 'Normal', 'normal', '5'])
    expect(buildPayload(f).examen_particular.endocrino).toEqual({ estado: 'normal', detalle: null })
  })
})

describe('la IA llena las mismas casillas que se llenan a mano', () => {
  const r = mezclarDatosIA(formBase(), {
    alimentacion_veces_dia: 2, alimentacion_libre_demanda: true, alimentacion_observaciones: 'premios a diario',
    observaciones: 'muerde al revisar',
    examen_particular: { cardiovascular: 'sin soplos', digestivo: 'dolor abdominal' },
    examen_estado: { cardiovascular: 'normal', digestivo: 'alterado' },
    tratamiento_items: [{ medicamento: 'Benazepril', frecuencia: 'cada 24 horas', duracion: 'de por vida' }],
  }, [], true)

  it('alimentación y observaciones', () => {
    expect(String(r.alimentacion_veces_dia)).toBe('2')
    expect(r.alimentacion_libre_demanda).toBe(true)
    expect(r.alimentacion_observaciones).toBe('premios a diario')
    expect(r.observaciones).toContain('muerde al revisar')
  })

  it('Normal / Anormal de cada sistema y tratamiento crónico', () => {
    expect(r.examen_particular.cardiovascular).toEqual({ estado: 'normal', detalle: 'sin soplos' })
    expect(r.examen_particular.digestivo.estado).toBe('alterado')
    expect(r.tratamiento_items[0].cronico).toBe(true)
  })
})
