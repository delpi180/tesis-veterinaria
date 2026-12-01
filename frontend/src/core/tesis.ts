/**
 * Interruptor de los módulos de tesis en el navegador: espejo de MODULOS_TESIS del
 * servidor. Con VITE_MODULOS_TESIS=true aparecen Mediciones y, en la consulta, el
 * selector de caso de prueba. Se lee al compilar.
 */
export const MODULOS_TESIS = import.meta.env.VITE_MODULOS_TESIS === 'true'
