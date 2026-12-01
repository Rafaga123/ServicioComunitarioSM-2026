"""Generación de PDFs institucionales.

El núcleo compartido vive en `comun.py`; cada documento tiene su módulo de
diseño. Este archivo conserva los nombres públicos usados por los routers.
"""

from app.utils.pdf.horarios import construir_pdf_horarios
from app.utils.pdf.listados import construir_pdf
from app.utils.pdf.pases import construir_pdf_pase
from app.utils.pdf.reportes import construir_pdf_reporte

__all__ = [
  "construir_pdf",
  "construir_pdf_horarios",
  "construir_pdf_pase",
  "construir_pdf_reporte",
]
