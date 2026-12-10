"""Reutilización de PDFs por firma canónica (flag activo por defecto)."""

from pathlib import Path

from sqlmodel import select

from app.models.db import Auditorias, DocumentosGenerados
from app.services import firmas
from app.utils import storage
from tests import soporte

CUERPO_LISTADO = {"periodo_lectivo": 2026, "nivel": "ESCUELA"}


def test_default_del_codigo_es_true():
  config = Path(__file__).resolve().parents[1] / "app" / "core" / "config.py"
  texto = config.read_text(encoding="utf-8")
  assert 'os.getenv("REUTILIZAR_DOCUMENTOS_IGUALES", "True")' in texto


def test_misma_firma_devuelve_el_mismo_pdf_y_audita_reutilizar(
  cliente, auth, sesion, monkeypatch
):
  monkeypatch.setattr(firmas, "REUTILIZAR_DOCUMENTOS_IGUALES", True)

  primera = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  segunda = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  assert primera.status_code == 201, primera.text
  assert segunda.status_code == 201, segunda.text
  assert segunda.json()["id"] == primera.json()["id"]
  assert segunda.json()["nombre_archivo"] == primera.json()["nombre_archivo"]
  assert len(sesion.exec(select(DocumentosGenerados)).all()) == 1

  reutilizados = sesion.exec(
    select(Auditorias).where(Auditorias.accion == "REUTILIZAR")
  ).all()
  assert len(reutilizados) == 1


def test_datos_distintos_generan_una_nueva_version(
  cliente, auth, sesion, datos, monkeypatch
):
  monkeypatch.setattr(firmas, "REUTILIZAR_DOCUMENTOS_IGUALES", True)

  primera = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  soporte.crear_estudiante(sesion, datos.secciones["escuela_5a"], "V-9999", "Nuevo")
  sesion.commit()

  segunda = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  assert primera.status_code == 201
  assert segunda.status_code == 201, segunda.text
  assert segunda.json()["id"] != primera.json()["id"]
  assert "_v2" in segunda.json()["nombre_archivo"]
  assert len(sesion.exec(select(DocumentosGenerados)).all()) == 2


def test_si_el_archivo_desaparece_se_genera_otro(cliente, auth, sesion, monkeypatch):
  monkeypatch.setattr(firmas, "REUTILIZAR_DOCUMENTOS_IGUALES", True)

  primera = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  documento = sesion.get(DocumentosGenerados, primera.json()["id"])
  Path(storage.ruta_absoluta(documento.ruta_relativa)).unlink()

  segunda = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  assert segunda.json()["id"] != primera.json()["id"]
  # Al haberse borrado el archivo, el nombre original vuelve a estar libre.
  assert len(sesion.exec(select(DocumentosGenerados)).all()) == 2


def test_con_flag_false_siempre_se_crea_un_pdf(cliente, auth, sesion, monkeypatch):
  monkeypatch.setattr(firmas, "REUTILIZAR_DOCUMENTOS_IGUALES", False)

  primera = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  segunda = cliente.post(
    "/api/listados/nominas", json=CUERPO_LISTADO, headers=auth("admin")
  )
  assert primera.status_code == 201
  assert segunda.status_code == 201
  assert segunda.json()["id"] != primera.json()["id"]
  assert (
    sesion.exec(select(Auditorias).where(Auditorias.accion == "REUTILIZAR")).all() == []
  )
