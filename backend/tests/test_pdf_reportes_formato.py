"""Formato del PDF de reportes según la categoría."""

from datetime import datetime

from reportlab.platypus import Paragraph

from app.models.enums import (
  CategoriaReportes,
  NivelEducativo,
  NivelGravedad,
  Reglamentos,
)
from app.models.schemas import PeticionReporte
from app.utils.pdf import reportes as modulo_pdf


def _dto(categoria: CategoriaReportes) -> PeticionReporte:
  return PeticionReporte(
    id=1,
    id_estudiante=1,
    id_usuario=1,
    estudiante="Estudiante Prueba",
    cedula_estudiantil="V-1001",
    nivel=NivelEducativo.escuela,
    usuario="Coordinador",
    fecha=datetime(2026, 5, 20, 10, 0),
    incidencia="Incidencia de prueba",
    defensa="Texto de la defensa",
    nivel_gravedad=NivelGravedad.leve,
    categoria=categoria,
    reglamento=Reglamentos.loe if categoria == CategoriaReportes.conducta else None,
    articulo_numero="20" if categoria == CategoriaReportes.conducta else None,
    articulo_texto="Texto del artículo"
    if categoria == CategoriaReportes.conducta
    else None,
  )


def _textos(categoria: CategoriaReportes) -> list[str]:
  original = modulo_pdf.finalizar_documento
  capturados: list[str] = []

  def capturar(_buffer, _titulo, elementos):
    capturados.extend(
      elemento.text for elemento in elementos if isinstance(elemento, Paragraph)
    )
    return b"%PDF-1.4"

  modulo_pdf.finalizar_documento = capturar
  try:
    modulo_pdf.construir_pdf_reporte(_dto(categoria))
  finally:
    modulo_pdf.finalizar_documento = original
  return capturados


def test_pdf_conductual_titulo_y_bloques():
  textos = _textos(CategoriaReportes.conducta)
  assert "REPORTE CONDUCTUAL" in textos
  assert "REPORTE ACADÉMICO" not in textos
  assert "Art. 88, LOPNNA: Derecho a la Defensa" in textos
  assert "FUNDAMENTO REGLAMENTARIO" in textos


def test_pdf_academico_titulo_y_sin_fundamento_reglamentario():
  textos = _textos(CategoriaReportes.academico)
  assert "REPORTE ACADÉMICO" in textos
  assert "REPORTE CONDUCTUAL" not in textos
  # El Art. 88 es la cita del bloque 'Derecho a la Defensa', va en ambos.
  assert "Art. 88, LOPNNA: Derecho a la Defensa" in textos
  assert "DERECHO A LA DEFENSA" in textos
  assert "FUNDAMENTO REGLAMENTARIO" not in textos
