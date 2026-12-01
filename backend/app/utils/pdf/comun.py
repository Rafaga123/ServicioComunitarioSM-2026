"""Núcleo compartido de los PDFs institucionales (ReportLab).

Aquí viven los márgenes, el membrete, los estilos base y los helpers de
construcción. Cada documento (listados, horarios, pases y reportes) define su
diseño en su propio módulo y reutiliza este núcleo.
"""

from datetime import datetime
from enum import Enum
from functools import lru_cache
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate

from app.core.config import INSTITUCION_NOMBRE, LOGO_PATH

# Hoja carta con márgenes institucionales: 4 cm a la izquierda y 3 cm al resto.
MARGEN_IZQUIERDO = 4 * cm
MARGEN = 3 * cm

# El PNG original mide 455x548 (≈0.83).
LOGO_ALTO = 2.2 * cm
LOGO_ANCHO = LOGO_ALTO * 455 / 548
LOGO_X = MARGEN_IZQUIERDO
LOGO_Y = letter[1] - MARGEN - LOGO_ALTO

# Texto a la derecha del logo, sin salirse del margen derecho de 3 cm.
COLOR_MEMBRETE = colors.HexColor("#1b2a47")
COLOR_SUBTITULO = colors.HexColor("#5f6f81")
COLOR_LINEA_MEMBRETE = colors.HexColor("#c4ced6")
COLOR_DESTACADO = colors.HexColor("#f2ead8")
MEMBRETE_X = LOGO_X + LOGO_ANCHO + 0.3 * cm
INSTITUCION_Y = letter[1] - MARGEN - 0.55 * cm
TITULO_Y = letter[1] - MARGEN - 1.25 * cm
LINEA_MEMBRETE_Y = letter[1] - MARGEN - LOGO_ALTO - 0.2 * cm
ESPACIO_MEMBRETE = LOGO_ALTO + 0.55 * cm

# Los estilos se crean una sola vez al importar el módulo: construir un PDF
# no debería reconstruir la hoja de estilos ni los ParagraphStyle.
_ESTILOS_BASE = getSampleStyleSheet()

ESTILO_ENCABEZADO_LISTADO = ParagraphStyle(
  "EncabezadoListado",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=8,
  leading=10,
  alignment=TA_CENTER,
  textColor=colors.whitesmoke,
)
ESTILO_CELDA_LISTADO = ParagraphStyle(
  "CeldaListado",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=8,
  leading=10,
  alignment=TA_CENTER,
)
ESTILO_ENCABEZADO_HORARIO = ParagraphStyle(
  "EncabezadoHorario",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=8,
  leading=10,
  alignment=TA_CENTER,
  textColor=colors.white,
)
ESTILO_FILA_PERIODO_HORARIO = ParagraphStyle(
  "FilaPeriodoHorario",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=7.5,
  leading=9,
  alignment=TA_CENTER,
  textColor=colors.white,
)
ESTILO_CELDA_HORARIO = ParagraphStyle(
  "CeldaHorario",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=7.5,
  leading=9,
  alignment=TA_CENTER,
)
ESTILO_IZQUIERDA_HORARIO = ParagraphStyle(
  "CeldaDocente",
  parent=ESTILO_CELDA_HORARIO,
  alignment=TA_LEFT,
)
ESTILO_TITULO_SECCION = ParagraphStyle(
  "TituloDocentes",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=9,
  leading=11,
)

# Estilos para los documentos sin tablas (pases y reportes).
ESTILO_TITULO_DOCUMENTO = ParagraphStyle(
  "TituloDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=14,
  leading=17,
  textColor=COLOR_MEMBRETE,
  spaceAfter=2,
)
ESTILO_METADATOS = ParagraphStyle(
  "MetadatosDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=8.5,
  leading=11,
  textColor=COLOR_SUBTITULO,
)
ESTILO_ETIQUETA = ParagraphStyle(
  "EtiquetaDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=8,
  leading=10,
  textColor=COLOR_SUBTITULO,
  spaceBefore=8,
  spaceAfter=2,
)
ESTILO_NOMBRE = ParagraphStyle(
  "NombreDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=12,
  leading=15,
  textColor=COLOR_MEMBRETE,
)
ESTILO_CUERPO = ParagraphStyle(
  "CuerpoDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=9.5,
  leading=13,
  alignment=TA_LEFT,
)
ESTILO_DESTACADO = ParagraphStyle(
  "DestacadoDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Bold",
  fontSize=8,
  leading=11,
  textColor=COLOR_MEMBRETE,
  backColor=COLOR_DESTACADO,
  borderPadding=3,
  spaceBefore=6,
  spaceAfter=4,
)
ESTILO_CITA_LEGAL = ParagraphStyle(
  "CitaLegal",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica-Oblique",
  fontSize=7.5,
  leading=9,
  textColor=COLOR_SUBTITULO,
  spaceAfter=3,
)
ESTILO_FIRMA = ParagraphStyle(
  "FirmaDocumento",
  parent=_ESTILOS_BASE["BodyText"],
  fontName="Helvetica",
  fontSize=9,
  leading=14,
  spaceBefore=14,
)


@lru_cache(maxsize=1)
def _logo_reader() -> ImageReader:
  """Carga el logo una sola vez; valida el archivo en el primer uso."""
  if not LOGO_PATH.is_file():
    raise FileNotFoundError(f"No se encontró el logo institucional: {LOGO_PATH}")
  return ImageReader(BytesIO(LOGO_PATH.read_bytes()))


def _tamano_ajustado(
  texto: str, fuente: str, tamano_max: float, tamano_min: float, ancho_max: float
) -> float:
  """Reduce la fuente hasta que el texto quepa en una sola línea."""
  tamano = tamano_max
  while tamano > tamano_min and stringWidth(texto, fuente, tamano) > ancho_max:
    tamano -= 0.25
  return max(tamano, tamano_min)


def _membrete(titulo: str):
  """Devuelve el callback que dibuja logo + membrete en todas las páginas."""

  def dibujar(canvas, doc) -> None:
    """Dibuja el membrete y el título en cada página del PDF."""
    canvas.saveState()
    try:
      canvas.drawImage(
        _logo_reader(),
        LOGO_X,
        LOGO_Y,
        width=LOGO_ANCHO,
        height=LOGO_ALTO,
        mask="auto",
      )
      ancho_texto = letter[0] - MEMBRETE_X - MARGEN

      canvas.setFillColor(COLOR_MEMBRETE)
      size_institucion = _tamano_ajustado(
        INSTITUCION_NOMBRE, "Helvetica-Bold", 12.0, 9.5, ancho_texto
      )
      canvas.setFont("Helvetica-Bold", size_institucion)
      canvas.drawString(MEMBRETE_X, INSTITUCION_Y, INSTITUCION_NOMBRE)

      canvas.setFillColor(COLOR_SUBTITULO)
      size_titulo = _tamano_ajustado(titulo, "Helvetica", 8.8, 7.5, ancho_texto)
      canvas.setFont("Helvetica", size_titulo)
      canvas.drawString(MEMBRETE_X, TITULO_Y, titulo)

      canvas.setStrokeColor(COLOR_LINEA_MEMBRETE)
      canvas.setLineWidth(0.6)
      canvas.line(
        MARGEN_IZQUIERDO, LINEA_MEMBRETE_Y, letter[0] - MARGEN, LINEA_MEMBRETE_Y
      )
    finally:
      canvas.restoreState()

  return dibujar


def _texto_parrafo(valor: object) -> str:
  """Escapa el texto para ReportLab y conserva los saltos de línea."""
  return escape(str(valor)).replace("\n", "<br/>")


def bloque_firmas(alumno: str, cedula: str, docente: str) -> Paragraph:
  """Dibuja ALUMNO/DOCENTE y C.I./FIRMA en dos columnas, sin usar tablas.

  La separación se mide con `stringWidth` para que la segunda columna quede
  alineada aunque los nombres tengan distinta longitud. La firma se deja en
  blanco: generar el PDF es opcional y puede hacerse antes de firmar.
  """
  fuente, tamano = "Helvetica", 9
  ancho_nbsp = stringWidth("\u00a0", fuente, tamano)
  objetivo = (letter[0] - MARGEN_IZQUIERDO - MARGEN) / 2

  def separador_columna(texto: str) -> str:
    libre = max(objetivo - stringWidth(texto, fuente, tamano), 12)
    return "&nbsp;" * max(1, int(libre / ancho_nbsp))

  superior = f"ALUMNO: {alumno}"
  inferior = f"C.I.: {cedula}"
  primera = (
    f"{_texto_parrafo(superior)}{separador_columna(superior)}"
    f"DOCENTE: {_texto_parrafo(docente)}"
  )
  segunda = (
    f"{_texto_parrafo(inferior)}{separador_columna(inferior)}"
    "FIRMA: ______________________________"
  )
  return Paragraph(f"{primera}<br/>{segunda}", ESTILO_FIRMA)


def valor_legible(valor: object) -> str:
  """Da un texto presentable a fechas, enums y valores vacíos."""
  if valor is None or valor == "":
    return "—"
  if isinstance(valor, datetime):
    return valor.strftime("%d/%m/%Y %H:%M")
  if isinstance(valor, Enum):
    return str(valor.value)
  return str(valor)


def contexto_documento(
  estudiante: object,
  cedula: object,
  nivel: object,
  grado: object,
  seccion: object,
  periodo: object,
) -> str:
  """Arma la línea de contexto del estudiante sin repetir guiones vacíos."""
  partes = [
    valor_legible(parte)
    for parte in (estudiante, cedula, nivel, grado, seccion, periodo)
    if parte is not None and parte != ""
  ]
  return " · ".join(partes)


def separador(**kwargs) -> HRFlowable:
  """Regla horizontal delgada con el color institucional."""
  opciones = {
    "width": "100%",
    "thickness": 0.6,
    "color": COLOR_LINEA_MEMBRETE,
    "spaceBefore": 8,
    "spaceAfter": 8,
  }
  opciones.update(kwargs)
  return HRFlowable(**opciones)


def _validar_tabla(
  encabezados: list[str],
  filas: list[list[str]],
  col_anchos: list[float] | None,
) -> None:
  """Verifica que encabezados, filas y anchos tengan la misma cantidad de columnas."""
  if not encabezados:
    raise ValueError("El listado necesita al menos un encabezado")

  total_columnas = len(encabezados)
  for indice, fila in enumerate(filas, start=1):
    if len(fila) != total_columnas:
      raise ValueError(
        f"La fila {indice} tiene {len(fila)} columnas; se esperaban {total_columnas}"
      )

  if col_anchos is not None and len(col_anchos) != total_columnas:
    raise ValueError(
      f"Se definieron {len(col_anchos)} anchos para {total_columnas} columnas"
    )


def _anchos_en_puntos(
  col_anchos: list[float] | None, ancho_util: float
) -> list[float] | None:
  """Convierte los anchos de centímetros a puntos y los ajusta al ancho útil."""
  if col_anchos is None:
    return None

  # Copia explícita: ReportLab puede modificar la lista recibida.
  anchos = [float(ancho) * cm for ancho in list(col_anchos)]
  if not anchos or any(ancho <= 0 for ancho in anchos):
    raise ValueError("Los anchos de columna deben ser mayores que cero")

  total = sum(anchos)
  if total > ancho_util:
    factor = ancho_util / total
    anchos = [ancho * factor for ancho in anchos]

  return anchos


def crear_documento(buffer: BytesIO, titulo: str) -> SimpleDocTemplate:
  """Crea el template con los márgenes que deja libre el membrete."""
  return SimpleDocTemplate(
    buffer,
    pagesize=letter,
    leftMargin=MARGEN_IZQUIERDO,
    rightMargin=MARGEN,
    topMargin=MARGEN + ESPACIO_MEMBRETE,
    bottomMargin=MARGEN,
  )


def finalizar_documento(buffer: BytesIO, titulo: str, elementos: list) -> bytes:
  """Aplica el membrete a todas las páginas y devuelve los bytes del PDF."""
  membrete = _membrete(titulo)
  crear_documento(buffer, titulo).build(
    elementos,
    onFirstPage=membrete,
    onLaterPages=membrete,
  )
  return buffer.getvalue()
