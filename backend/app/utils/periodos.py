"""Resolución del periodo lectivo activo para los endpoints."""

from sqlmodel import Session, select

from app.models.db import PeriodosLectivos
from app.models.enums import NivelEducativo


def etiqueta_periodo(anio: int) -> str:
  """Devuelve la etiqueta legible del periodo: 2026 → «2026-2027»."""
  return f"{anio}-{anio + 1}"


def periodo_activo(
  session: Session, nivel: NivelEducativo | None = None
) -> PeriodosLectivos | None:
  """Devuelve el periodo activo más reciente, opcionalmente de un nivel."""
  consulta = select(PeriodosLectivos).where(
    PeriodosLectivos.activo.is_(True),
    PeriodosLectivos.fecha_eliminacion.is_(None),
  )
  if nivel is not None:
    consulta = consulta.where(PeriodosLectivos.nivel == nivel)

  return session.exec(consulta.order_by(PeriodosLectivos.anio.desc())).first()


def periodo_lectivo_efectivo(
  session: Session,
  periodo_lectivo: int | None,
  nivel: NivelEducativo | None = None,
) -> int | None:
  """Devuelve el periodo indicado o, si falta, el año del periodo activo.

  Si no hay periodo activo se devuelve `None` para conservar el
  comportamiento previo de los listados (sin filtro de periodo).
  """
  if periodo_lectivo is not None:
    return periodo_lectivo
  activo = periodo_activo(session, nivel)
  return activo.anio if activo is not None else None
