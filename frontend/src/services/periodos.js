// Servicio del período lectivo.
//
//   GET   /gestion/periodos?nivel=         -> PeticionPeriodoLectivo[] (solo ADMIN)
//   GET   /gestion/periodos/activo?nivel=  -> PeticionPeriodoLectivo | null
//   POST  /gestion/periodos                -> PeticionPeriodoLectivo (solo ADMIN)
//   PATCH /gestion/periodos/{id}           -> PeticionPeriodoLectivo (solo ADMIN)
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

export async function crearPeriodo({ anio, nivel, activo = false }) {
  const periodo = await apiFetch('/gestion/periodos', {
    method: 'POST',
    body: { anio: Number(anio), nivel, activo: Boolean(activo) },
  })
  return aPeriodo(periodo)
}

export async function actualizarPeriodo(id, datos) {
  const periodo = await apiFetch(`/gestion/periodos/${id}`, {
    method: 'PATCH',
    body: datos,
  })
  return aPeriodo(periodo)
}
