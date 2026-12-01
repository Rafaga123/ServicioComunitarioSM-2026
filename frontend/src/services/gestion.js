// Servicio del resumen de gestión académica.
//
//   GET /gestion/resumen?nivel=&periodo_lectivo=  -> PeticionResumenGestion
//
// Devuelve de una sola vez la cantidad de registros activos por módulo. El
// administrador puede pedir LICEO, ESCUELA o ningún nivel (ambos); los
// operadores quedan restringidos a su nivel por el backend. Si no se indica
// período, el backend usa el activo.
import { apiFetch } from './api'

const aEntero = (valor) => (typeof valor === 'number' ? valor : Number(valor) || 0)

/** Conteos globales de la vista de gestión académica. */
export async function obtenerResumenGestion({ nivel, periodoLectivo } = {}) {
  const data = await apiFetch('/gestion/resumen', {
    params: {
      nivel: nivel || undefined,
      periodo_lectivo: periodoLectivo || undefined,
    },
  })

  return {
    nivel: data?.nivel ?? null,
    periodo_lectivo: data?.periodo_lectivo ?? null,
    representantes: aEntero(data?.representantes),
    estudiantes: aEntero(data?.estudiantes),
    secciones: aEntero(data?.secciones),
    docentes: aEntero(data?.docentes),
    asignaturas: aEntero(data?.asignaturas),
    horarios: aEntero(data?.horarios),
    pases: aEntero(data?.pases),
    reportes: aEntero(data?.reportes),
  }
}
