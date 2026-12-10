"""Smoke de PostgreSQL con una base desechable (se omite si no hay entorno).

Para ejecutarlo:

    TEST_DATABASE_URL=postgresql+psycopg://usuario:clave@127.0.0.1:5432/servicio_test \
      .venv/bin/python -m pytest -m integration

El nombre de la base debe contener `test`: las fixtures limpian las tablas.
"""

import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, create_engine, select

from app.main import app
from app.models.db import Articulos, Auditorias, DocumentosGenerados
from app.models.session import get_session
from app.services import firmas
from app.utils import storage
from tests import soporte

pytestmark = pytest.mark.integration


@pytest.fixture
def motor_pg():
  url = os.getenv("TEST_DATABASE_URL")
  if not url or not soporte.sql_url_es_prueba(url):
    pytest.skip("Define TEST_DATABASE_URL con una base PostgreSQL de pruebas")
  motor = create_engine(url)
  try:
    with motor.connect():
      pass
  except SQLAlchemyError as error:
    motor.dispose()
    pytest.skip(f"PostgreSQL de pruebas no disponible: {error}")
  yield motor
  motor.dispose()


@pytest.fixture
def escenario_pg(motor_pg, tmp_path, monkeypatch):
  soporte.preparar_esquema(motor_pg, limpiar=True, sembrar=True)
  sesion = Session(motor_pg)
  usuarios = soporte.crear_usuarios(sesion)
  academicos = soporte.crear_datos_academicos(sesion)

  monkeypatch.setattr(storage, "STORAGE_ROOT", str(tmp_path / "archivos"))
  monkeypatch.setattr(firmas, "REUTILIZAR_DOCUMENTOS_IGUALES", True)

  def sesion_peticion():
    with Session(motor_pg) as sesion:
      yield sesion

  app.dependency_overrides[get_session] = sesion_peticion
  cliente = TestClient(app)
  yield SimpleNamespace(
    cliente=cliente,
    sesion=sesion,
    usuarios=usuarios,
    datos=academicos,
    auth=lambda alias: soporte.cabecera(usuarios[alias]),
  )
  app.dependency_overrides.clear()
  sesion.close()


def test_matriz_en_postgresql(escenario_pg):
  cliente, auth = escenario_pg.cliente, escenario_pg.auth
  casos = (
    ("/api/gestion/resumen", "admin", 200),
    ("/api/gestion/resumen", "acad_escuela", 200),
    ("/api/gestion/resumen", "cond_escuela", 403),
    ("/api/reportes/", "cond_escuela", 200),
    ("/api/reportes/", "sec_escuela", 403),
    ("/api/pases/", "sec_escuela", 200),
    ("/api/pases/", "admin", 403),
    ("/api/auditorias/", "admin", 200),
    ("/api/auditorias/", "sec_escuela", 403),
  )
  for ruta, alias, esperado in casos:
    respuesta = cliente.get(ruta, headers=auth(alias))
    assert respuesta.status_code == esperado, (ruta, alias, respuesta.text)


def test_catalogo_y_reutilizacion_en_postgresql(escenario_pg):
  cliente, auth, sesion = (
    escenario_pg.cliente,
    escenario_pg.auth,
    escenario_pg.sesion,
  )
  assert (
    len(cliente.get("/api/catalogos/articulos", headers=auth("cond_escuela")).json())
    == 52
  )

  cuerpo = {"periodo_lectivo": 2026, "nivel": "ESCUELA"}
  primera = cliente.post("/api/listados/nominas", json=cuerpo, headers=auth("admin"))
  segunda = cliente.post("/api/listados/nominas", json=cuerpo, headers=auth("admin"))
  assert primera.status_code == 201, primera.text
  assert segunda.status_code == 201, segunda.text
  assert segunda.json()["id"] == primera.json()["id"]
  assert len(sesion.exec(select(DocumentosGenerados)).all()) == 1
  assert sesion.exec(select(Auditorias).where(Auditorias.accion == "REUTILIZAR")).all()


def test_cierre_en_postgresql(escenario_pg):
  respuesta = escenario_pg.cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026},
    headers=escenario_pg.auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  assert respuesta.json()["documentos_generados"] == 0
  assert len(escenario_pg.sesion.exec(select(Articulos)).all()) == 52
