// Servicio del período lectivo activo.
//
//   GET /gestion/periodos?nivel=         -> PeticionPeriodoLectivo[] (solo ADMIN)
//   GET /gestion/periodos/activo?nivel=  -> PeticionPeriodoLectivo | null (lectura de gestión)
//
// Los formularios necesitan el año activo para crear la sección de un
// estudiante cuando todavía no existe (grado + letra + período). La vista de
// secciones permite elegir entre todos los períodos cuando el backend lo
// autoriza; si no, se trabaja solo con el activo.
import { apiFetch } from './api'

const aPeriodo = (periodo) => ({
  id: periodo.id ?? null,
  anio: periodo.anio,
  nivel: periodo.nivel ?? null,
  activo: Boolean(periodo.activo),
  cerrado: Boolean(periodo.cerrado),
})

/** Todos los períodos lectivos, opcionalmente por nivel (solo administrador). */
export async function listarPeriodos({ nivel } = {}) {
  const periodos = await apiFetch('/gestion/periodos', {
    params: { nivel: nivel || undefined },
  })
  return (periodos ?? []).map(aPeriodo)
}

/** Período activo del nivel indicado, o el más reciente si no se indica. */
export async function obtenerPeriodoActivo({ nivel } = {}) {
  const periodo = await apiFetch('/gestion/periodos/activo', {
    params: { nivel: nivel || undefined },
  })
  return periodo ? aPeriodo(periodo) : null
}
