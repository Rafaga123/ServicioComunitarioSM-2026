"""Fixtures comunes: base en memoria, clientes HTTP y datos de negocio."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.models.session import get_session
from app.utils import storage
from tests import soporte


@pytest.fixture
def motor():
  """Base SQLite en memoria, aislada por prueba."""
  motor = soporte.motor_sqlite()
  yield motor
  motor.dispose()


@pytest.fixture
def sesion(motor):
  with Session(motor) as sesion:
    yield sesion


@pytest.fixture
def usuarios(sesion):
  return soporte.crear_usuarios(sesion)


@pytest.fixture
def datos(sesion, usuarios):
  """Usuarios y datos académicos mínimos; `usuarios` queda disponible aparte."""
  academicos = soporte.crear_datos_academicos(sesion)
  return SimpleNamespace(usuarios=usuarios, **vars(academicos))


@pytest.fixture
def cliente(motor, datos, tmp_path, monkeypatch):
  """TestClient sin lifespan: no conecta con la base de producción."""
  monkeypatch.setattr(storage, "STORAGE_ROOT", str(tmp_path / "archivos"))

  def sesion_peticion():
    with Session(motor) as sesion:
      yield sesion

  app.dependency_overrides[get_session] = sesion_peticion
  client = TestClient(app)
  yield client
  app.dependency_overrides.clear()


@pytest.fixture
def auth(datos):
  """Devuelve los headers Bearer de una cuenta de prueba por su alias."""

  def _auth(alias: str) -> dict[str, str]:
    return soporte.cabecera(datos.usuarios[alias])

  return _auth
