// Cierre de año y promoción por nivel.
//
// No hay endpoints de "cascada" ni de reasignación: el backend ejecuta el
// cierre completo de una sola vez.
//
//   GET  /gestion/periodos/activo?nivel= -> PeticionPeriodoLectivo | null
//   POST /gestion/cerrar-anio/escuela    -> PeticionCierreAnio
//   POST /gestion/cerrar-anio/liceo      -> PeticionCierreAnio
//
// Ante un 409 (otra solicitud cerró el período) hay que recargar los períodos;
// no se reintenta automáticamente.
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

/** Cierra el nivel indicado con el período activo que se le pasa. */
export function cerrarAnio(nivel, periodoActual, periodoSiguiente = null) {
  const ruta = nivel === 'ESCUELA' ? '/gestion/cerrar-anio/escuela' : '/gestion/cerrar-anio/liceo'
  return apiFetch(ruta, {
    method: 'POST',
    body: {
      periodo_actual: Number(periodoActual),
      periodo_siguiente: periodoSiguiente != null ? Number(periodoSiguiente) : null,
    },
    timeout: 60000,
  })
}
