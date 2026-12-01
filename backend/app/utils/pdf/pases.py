"""Diseño sin tablas para el PDF de pases disciplinarios.

Formato elegido: «pase/autorización». El número de registro se omite a pedido;
en su lugar se muestra cuántos pases tiene registrados el estudiante, que es
el dato relevante para secretaría. No lleva líneas de firma.
"""

from io import BytesIO

from reportlab.platypus import Paragraph

from app.models.schemas import PeticionPase
from app.utils.pdf.comun import (
  ESTILO_CUERPO,
  ESTILO_ETIQUETA,
  ESTILO_METADATOS,
  ESTILO_NOMBRE,
  ESTILO_TITULO_DOCUMENTO,
  _texto_parrafo,
  contexto_documento,
  finalizar_documento,
  separador,
  valor_legible,
)


def construir_pdf_pase(
  dto: PeticionPase,
  *,
  total_pases: int,
  grado: str | None = None,
  seccion: str | None = None,
) -> bytes:
  """Arma el pase de autorización con el recuento de pases del estudiante."""
  buffer = BytesIO()
  tipo = valor_legible(dto.tipo)
  titulo = f"PASE DE {tipo}"
  elementos = [
    Paragraph(titulo, ESTILO_TITULO_DOCUMENTO),
    Paragraph(
      (
        f"Pases registrados de {tipo}: {total_pases} · {_texto_parrafo(valor_legible(dto.fecha))}"
      ),
      ESTILO_METADATOS,
    ),
    separador(),
    Paragraph("Estudiante", ESTILO_ETIQUETA),
    Paragraph(_texto_parrafo(valor_legible(dto.estudiante)), ESTILO_NOMBRE),
    Paragraph(
      _texto_parrafo(
        contexto_documento(
          dto.estudiante,
          dto.cedula_estudiantil,
          dto.nivel,
          grado,
          seccion,
          dto.periodo_lectivo,
        )
      ),
      ESTILO_METADATOS,
    ),
    Paragraph("Motivo", ESTILO_ETIQUETA),
    Paragraph(_texto_parrafo(dto.motivo), ESTILO_CUERPO),
    separador(spaceBefore=14, spaceAfter=6),
    Paragraph(
      (
        f"Docente: {_texto_parrafo(valor_legible(dto.docente))} · "
        f"Autoriza: {_texto_parrafo(valor_legible(dto.autorizador))} · "
        f"Registrado por: {_texto_parrafo(valor_legible(dto.usuario))}"
      ),
      ESTILO_METADATOS,
    ),
  ]
  return finalizar_documento(buffer, titulo, elementos)
