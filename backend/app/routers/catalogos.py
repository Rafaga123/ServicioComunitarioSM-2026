"""Catálogos de apoyo para los formularios de reportes."""

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.models.db import Articulos, Usuarios
from app.models.schemas import PeticionArticulo
from app.models.session import get_session
from app.utils.security import obtener_usuario_actual

router = APIRouter(prefix="/catalogos", tags=["Catálogos"])


@router.get("/articulos", response_model=list[PeticionArticulo])
def listar_articulos(
  session: Session = Depends(get_session),
  usuario_actual: Usuarios = Depends(obtener_usuario_actual),
) -> list[PeticionArticulo]:
  """Devuelve el catálogo de artículos de faltas leves y graves.

  Es dato de apoyo no sensible: cualquier usuario autenticado puede leerlo,
  incluidos los coordinadores conductuales que no acceden a la gestión.
  """
  articulos = session.exec(
    select(Articulos)
    .where(Articulos.fecha_eliminacion.is_(None))
    .order_by(Articulos.id)
  ).all()

  return [
    PeticionArticulo(
      id=articulo.id,
      numero=articulo.numero,
      texto=articulo.texto,
      gravedad=articulo.gravedad,
    )
    for articulo in articulos
  ]
