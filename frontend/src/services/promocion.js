// Cierre de año y promoción por nivel.
//
// No hay endpoints de "cascada" ni de reasignación: el backend ejecuta el
// cierre completo de una sola vez.
//
//   GET  /gestion/periodos/activo?nivel= -> PeticionPeriodoLectivo | null
//   POST /gestion/cerrar-anio/escuela    -> PeticionCierreAnio
//   POST /gestion/cerrar-anio/liceo      -> PeticionCierreAnio
//   Body: { periodo_actual, periodo_siguiente?, estudiantes_retenidos? }
//
// `estudiantes_retenidos` son IDs de estudiantes activos del nivel y período
// que repiten el mismo grado. La sección se resuelve en el backend: reutiliza
// la misma letra si existe o asigna la sección con menos estudiantes. Viene
// vacío por defecto, así que el body anterior sigue siendo válido.
//
// Ante un 409 (el período ya estaba cerrado o lo cerró otra solicitud) hay que
// recargar los períodos; no se reintenta automáticamente.
import { apiFetch } from './api'
import { obtenerPeriodoActivo } from './periodos'

export const NIVELES_CIERRE = Object.freeze([
  {
    valor: 'ESCUELA',
    etiqueta: 'Escuela',
    descripcion: 'Promueve 6to Grado a 1er Año de Liceo y egresa a quien corresponda.',
  },
  {
    valor: 'LICEO',
    etiqueta: 'Liceo',
    descripcion: 'Promueve al resto de los años y egresa a 5to Año.',
  },
])

export const etiquetaNivelCierre = (nivel) =>
  NIVELES_CIERRE.find((opcion) => opcion.valor === nivel)?.etiqueta ?? nivel ?? '—'

export const etiquetaPeriodo = (anio) =>
  anio ? `${anio}-${Number(anio) + 1}` : '—'

export const periodoActivo = (nivel) => obtenerPeriodoActivo({ nivel })

/**
 * Cierra el nivel indicado con el período activo que se le pasa.
 *
 * @param {'ESCUELA'|'LICEO'} nivel
 * @param {number} periodoActual
 * @param {object} [opciones]
 * @param {number|null} [opciones.periodoSiguiente] Por defecto, periodoActual + 1.
 * @param {number[]} [opciones.estudiantesRetenidos] IDs que repiten el mismo grado.
 */
export function cerrarAnio(
  nivel,
  periodoActual,
  { periodoSiguiente = null, estudiantesRetenidos = [] } = {},
) {
  const ruta = nivel === 'ESCUELA' ? '/gestion/cerrar-anio/escuela' : '/gestion/cerrar-anio/liceo'
  return apiFetch(ruta, {
    method: 'POST',
    body: {
      periodo_actual: Number(periodoActual),
      periodo_siguiente: periodoSiguiente != null ? Number(periodoSiguiente) : null,
      estudiantes_retenidos: estudiantesRetenidos.map(Number),
    },
    timeout: 60000,
  })
}
