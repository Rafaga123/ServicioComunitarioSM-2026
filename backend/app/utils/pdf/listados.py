"""PDF de listados institucionales (nóminas, representantes, docentes)."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import Paragraph, Table

from app.utils.pdf.comun import (
  ESTILO_CELDA_LISTADO,
  ESTILO_ENCABEZADO_LISTADO,
  MARGEN,
  MARGEN_IZQUIERDO,
  _anchos_en_puntos,
  _texto_parrafo,
  _validar_tabla,
  finalizar_documento,
)


def construir_pdf(
  titulo: str,
  encabezados: list[str],
  filas: list[list[str]],
  col_anchos: list[float] | None = None,
  nivel: str | None = None,
  grado: str | None = None,
  seccion: str | None = None,
  periodo_lectivo: str | None = None,
) -> bytes:
  """Construye el PDF de un listado.

  El membrete institucional (logo, nombre y título con su alcance) se dibuja
  en todas las páginas desde el canvas. El cuerpo contiene únicamente la
  tabla de `filas` con `encabezados` como cabecera de columna. `col_anchos`
  en centímetros; se convierten a puntos y se escalan proporcionalmente si
  superan el ancho útil de la hoja carta.
  """
  buffer = BytesIO()
  ancho_util = letter[0] - MARGEN_IZQUIERDO - MARGEN
  _validar_tabla(encabezados, filas, col_anchos)

  elementos: list = []

  fila_encabezado = [
    Paragraph(_texto_parrafo(encabezado), ESTILO_ENCABEZADO_LISTADO)
    for encabezado in encabezados
  ]
  filas_parrafo = [
    [Paragraph(_texto_parrafo(celda), ESTILO_CELDA_LISTADO) for celda in fila]
    for fila in filas
  ]

  tabla = Table(
    [fila_encabezado] + filas_parrafo,
    colWidths=_anchos_en_puntos(col_anchos, ancho_util),
    repeatRows=1,  # La cabecera se repite en cada página del listado.
  )
  tabla.setStyle(
    [
      ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b2a47")),
      ("ALIGN", (0, 0), (-1, -1), "CENTER"),
      ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
      ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
      ("TOPPADDING", (0, 0), (-1, -1), 4),
      ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c4ced6")),
    ]
  )
  elementos.append(tabla)

  return finalizar_documento(buffer, titulo, elementos)
