// Cierre de año y promoción por nivel.
//
//   GET  /gestion/periodos/activo?nivel=          -> PeticionPeriodoLectivo | null
//   GET  /gestion/promocion/{nivel}/resumen?...   -> resumen por grado
//   POST /gestion/cerrar-anio/escuela              -> PeticionCierreAnio
//   POST /gestion/cerrar-anio/liceo                -> PeticionCierreAnio
//
// `estudiantes_retenidos` son IDs de estudiantes activos del nivel y período
// que repiten el mismo grado. Viene vacío por defecto.
import { apiFetch } from './api'
import { obtenerPeriodoActivo } from './periodos'

export const NIVELES_CIERRE = Object.freeze([
  {
    valor: 'ESCUELA',
    etiqueta: 'Escuela',
    descripcion:
      'Promueve 1.º a 5.º grado al siguiente grado. Los estudiantes de 6.º Grado egresan y se eliminan del sistema.',
  },
  {
    valor: 'LICEO',
    etiqueta: 'Liceo',
    descripcion:
      'Promueve 1.º a 4.º año al siguiente año. Los estudiantes de 5.º Año egresan.',
  },
])

export const etiquetaNivelCierre = (nivel) =>
  NIVELES_CIERRE.find((opcion) => opcion.valor === nivel)?.etiqueta ?? nivel ?? '—'

export const etiquetaPeriodo = (anio) =>
  anio ? `${anio}-${Number(anio) + 1}` : '—'

export const periodoActivo = (nivel) => obtenerPeriodoActivo({ nivel })

export async function resumenPromocion(nivel, periodo) {
  const ruta = `/gestion/promocion/${nivel.toLowerCase()}/resumen`
  const datos = await apiFetch(ruta, { params: { periodo } })
  return {
    nivel: datos.nivel,
    periodoLectivo: datos.periodo_lectivo,
    totalEstudiantes: datos.total_estudiantes ?? 0,
    gradoTerminalNumero: datos.grado_terminal_numero ?? null,
    gradoTerminalNombre: datos.grado_terminal_nombre ?? null,
    grados: (datos.grados ?? []).map((grado) => ({
      id: grado.id,
      numero: grado.numero,
      nombre: grado.nombre,
      estudiantes: grado.estudiantes ?? 0,
    })),
  }
}

/**
 * Cierra el nivel indicado con el período activo que se le pasa.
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
