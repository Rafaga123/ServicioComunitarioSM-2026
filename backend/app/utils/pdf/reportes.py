"""Diseño sin tablas para el PDF de reportes: resumen para coordinación."""

from io import BytesIO

from reportlab.platypus import Paragraph

from app.models.enums import CategoriaReportes
from app.models.schemas import PeticionReporte
from app.utils.pdf.comun import (
  ESTILO_CITA_LEGAL,
  ESTILO_CUERPO,
  ESTILO_DESTACADO,
  ESTILO_ETIQUETA,
  ESTILO_METADATOS,
  ESTILO_TITULO_DOCUMENTO,
  _texto_parrafo,
  bloque_firmas,
  contexto_documento,
  finalizar_documento,
  separador,
  valor_legible,
)


def construir_pdf_reporte(
  dto: PeticionReporte, *, grado: str | None = None, seccion: str | None = None
) -> bytes:
  """Arma el resumen disciplinario con el bloque de firma del docente.

  El número de registro se omite a pedido. La firma queda en blanco porque
  generar el PDF es opcional y puede hacerse antes de que el docente firme.
  """
  buffer = BytesIO()
  categoria = valor_legible(dto.categoria)
  gravedad = valor_legible(dto.nivel_gravedad)
  titulo = (
    "REPORTE CONDUCTUAL"
    if dto.categoria == CategoriaReportes.conducta
    else "REPORTE ACADÉMICO"
  )
  distintivo = f"{categoria} · {gravedad}"

  contexto = contexto_documento(
    dto.estudiante,
    dto.cedula_estudiantil,
    dto.nivel,
    grado,
    seccion,
    dto.periodo_lectivo,
  )
  elementos = [
    Paragraph(titulo, ESTILO_TITULO_DOCUMENTO),
    Paragraph(_texto_parrafo(contexto), ESTILO_METADATOS),
    Paragraph(
      (
        f"Fecha: {_texto_parrafo(valor_legible(dto.fecha))} · "
        f"Docente: {_texto_parrafo(valor_legible(dto.docente))} · "
        f"Asignatura: {_texto_parrafo(valor_legible(dto.asignatura))} · "
        f"Registrado por: {_texto_parrafo(valor_legible(dto.usuario))}"
      ),
      ESTILO_METADATOS,
    ),
    Paragraph(_texto_parrafo(distintivo), ESTILO_DESTACADO),
    separador(spaceBefore=8, spaceAfter=8),
    Paragraph("INCIDENCIA", ESTILO_ETIQUETA),
    Paragraph(_texto_parrafo(dto.incidencia), ESTILO_CUERPO),
    Paragraph("DERECHO A LA DEFENSA", ESTILO_ETIQUETA),
    Paragraph("Art. 88, LOPNNA: Derecho a la Defensa", ESTILO_CITA_LEGAL),
    Paragraph(_texto_parrafo(dto.defensa), ESTILO_CUERPO),
  ]

  if dto.categoria == CategoriaReportes.conducta and dto.articulo_numero:
    fundamento = (
      f"{valor_legible(dto.reglamento)} · Art. {dto.articulo_numero} — "
      f"{valor_legible(dto.articulo_texto)}"
    )
    elementos.extend(
      [
        Paragraph("FUNDAMENTO REGLAMENTARIO", ESTILO_ETIQUETA),
        Paragraph(_texto_parrafo(fundamento), ESTILO_CUERPO),
      ]
    )

  elementos.extend(
    [
      separador(spaceBefore=18, spaceAfter=4),
      bloque_firmas(
        valor_legible(dto.estudiante),
        valor_legible(dto.cedula_estudiantil),
        valor_legible(dto.docente),
      ),
    ]
  )

  return finalizar_documento(buffer, titulo, elementos)
