// Catálogos de apoyo para los formularios.
//
//   GET /catalogos/articulos -> PeticionArticulo[] (cualquier usuario autenticado)
//
// Los artículos se guardan como id en el reporte; el backend deriva el número
// y el texto para la ficha y el PDF.
import { apiFetch } from './api'

/** Artículos vigentes, ordenados por id (el backend ya los ordena). */
export async function listarArticulos() {
  const articulos = await apiFetch('/catalogos/articulos')
  return (articulos ?? []).map((articulo) => ({
    id: articulo.id,
    numero: articulo.numero ?? '',
    texto: articulo.texto ?? '',
    gravedad: articulo.gravedad ?? '',
  }))
}
