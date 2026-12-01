"""PDF del horario de una sección de liceo."""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, Spacer, Table

from app.utils.pdf.comun import (
  ESTILO_CELDA_HORARIO,
  ESTILO_ENCABEZADO_HORARIO,
  ESTILO_FILA_PERIODO_HORARIO,
  ESTILO_IZQUIERDA_HORARIO,
  ESTILO_TITULO_SECCION,
  MARGEN,
  MARGEN_IZQUIERDO,
  _texto_parrafo,
  finalizar_documento,
)


def construir_pdf_horarios(
  cabecera: dict[str, str],
  filas: list[list[str]],
  docentes: list[tuple[str, str]],
) -> bytes:
  """Construye el PDF del horario de una sección de liceo.

  Tabla de 12 filas: periodo/curso/sección, días, y los 10 bloques de la
  jornada. Las filas de receso muestran «RECESO» en las columnas de los días.
  Al final se lista «Materia: Docente» para cada asignatura de la sección.
  """
  buffer = BytesIO()
  ancho_util = letter[0] - MARGEN_IZQUIERDO - MARGEN
  for fila in filas:
    if len(fila) != 6:
      raise ValueError("Cada fila del horario debe tener hora y cinco días")

  fila_periodo = [
    Paragraph(
      f"<b>Periodo:</b> {_texto_parrafo(cabecera['periodo'])}",
      ESTILO_FILA_PERIODO_HORARIO,
    ),
    "",
    Paragraph(
      f"<b>Curso:</b> {_texto_parrafo(cabecera['curso'])}", ESTILO_FILA_PERIODO_HORARIO
    ),
    "",
    Paragraph(
      f"<b>Sección:</b> {_texto_parrafo(cabecera['seccion'])}",
      ESTILO_FILA_PERIODO_HORARIO,
    ),
    "",
  ]
  fila_dias = [
    Paragraph(_texto_parrafo(dia), ESTILO_ENCABEZADO_HORARIO)
    for dia in ("Hora", "LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES")
  ]
  filas_tabla = [fila_periodo, fila_dias] + [
    [Paragraph(_texto_parrafo(celda), ESTILO_CELDA_HORARIO) for celda in fila]
    for fila in filas
  ]

  ancho_hora = 2.2 * cm
  ancho_dia = (ancho_util - ancho_hora) / 5
  tabla = Table(filas_tabla, colWidths=[ancho_hora] + [ancho_dia] * 5)
  estilo_tabla = [
    ("SPAN", (0, 0), (1, 0)),
    ("SPAN", (2, 0), (3, 0)),
    ("SPAN", (4, 0), (5, 0)),
    ("BACKGROUND", (0, 0), (-1, 1), colors.HexColor("#1b2a47")),
    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 4),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c4ced6")),
  ]
  for indice, fila in enumerate(filas, start=2):
    if any("RECESO" in celda.upper() for celda in fila[1:]):
      estilo_tabla.append(
        ("BACKGROUND", (0, indice), (-1, indice), colors.HexColor("#f2ead8"))
      )
  tabla.setStyle(estilo_tabla)

  subtitulo = (
    f"HORARIO DE CLASES · {cabecera['periodo']} · "
    f"{cabecera['curso']} {cabecera['seccion']}"
  )
  elementos = [
    tabla,
    Spacer(1, 14),
    Paragraph("Docentes:", ESTILO_TITULO_SECCION),
    Spacer(1, 4),
  ]
  for materia, docente in docentes:
    elementos.append(
      Paragraph(
        f"{_texto_parrafo(materia)}: {_texto_parrafo(docente)}",
        ESTILO_IZQUIERDA_HORARIO,
      )
    )

  return finalizar_documento(buffer, subtitulo, elementos)
