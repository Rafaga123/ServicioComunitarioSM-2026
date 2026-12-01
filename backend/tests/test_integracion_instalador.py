"""Smoke del configurador sobre PostgreSQL desechable.

Se omite si no hay TEST_DATABASE_URL. El usuario de esa URL necesita permisos
para CREATEDB; se usa solo para crear/borrar una base cuyo nombre contiene
`test`.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.integration

BASE = "servicio_sm_inst_test"
ROL = "servicio_sm_inst_rol"


@pytest.fixture
def administrador_pg():
  url = os.getenv("TEST_DATABASE_URL")
  if not url or "test" not in url:
    pytest.skip("Define TEST_DATABASE_URL con una base PostgreSQL de pruebas")

  partes = urlparse(url)
  return {
    "user": unquote(partes.username or "postgres"),
    "password": unquote(partes.password or ""),
    "host": partes.hostname or "127.0.0.1",
    "port": partes.port or 5432,
  }


def _conninfo(admin: dict, base: str = "postgres") -> str:
  return make_conninfo(
    host=admin["host"],
    port=admin["port"],
    user=admin["user"],
    password=admin["password"],
    dbname=base,
  )


def test_configurador_crea_bd_env_xml_y_admin(administrador_pg, tmp_path):
  datos_dir = tmp_path / "datos"
  app_dir = tmp_path / "app"
  config = {
    "datos_dir": datos_dir.as_posix(),
    "app_dir": app_dir.as_posix(),
    "postgres_admin_user": administrador_pg["user"],
    "postgres_admin_password": administrador_pg["password"],
    "postgres_host": administrador_pg["host"],
    "postgres_port": administrador_pg["port"],
    "postgres_db": BASE,
    "app_db_user": ROL,
    "admin_usuario": "admin",
    "admin_clave": "clave-super-secreta-123",
    "servicio_hostname": "servidor-test",
    "servicio_ip": "100.64.0.1",
    "servicio_port": 8000,
    "log_level": "info",
  }
  archivo_config = tmp_path / "config.json"
  archivo_config.write_text(json.dumps(config), encoding="utf-8")

  entorno = os.environ.copy()
  for clave in (
    "SERVICIO_ENV_FILE",
    "SECRET_KEY",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "POSTGRES_DB",
  ):
    entorno.pop(clave, None)

  try:
    resultado = subprocess.run(
      [
        sys.executable,
        str(RAIZ_BACKEND / "installer" / "tools" / "configurar_instalacion.py"),
        "--config",
        str(archivo_config),
      ],
      cwd=RAIZ_BACKEND,
      env=entorno,
      capture_output=True,
      text=True,
      check=False,
    )
    assert resultado.returncode == 0, resultado.stderr
    resumen = json.loads(resultado.stdout.strip().splitlines()[-1])
    assert resumen["ok"] is True
    assert resumen["url"] == "http://servidor-test:8000"
    assert resumen["admin_creado"] is True

    env = {}

    def _leer_env(ruta: Path) -> dict[str, str]:
      salida: dict[str, str] = {}
      for linea in ruta.read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.startswith("#"):
          clave, valor = linea.split("=", 1)
          salida[clave] = valor.strip('"')
      return salida

    env = _leer_env(datos_dir / ".env")
    assert env["POSTGRES_USER"] == ROL
    assert len(env["SECRET_KEY"]) >= 32
    assert administrador_pg["password"] not in (datos_dir / ".env").read_text(
      encoding="utf-8"
    )
    assert "-m servicio" in (app_dir / "servicio-comunitario.xml").read_text(
      encoding="utf-8"
    )
    assert (datos_dir / "acceso.txt").read_text(encoding="utf-8").strip() == resumen[
      "url"
    ]

    conninfo_app = make_conninfo(
      host=administrador_pg["host"],
      port=administrador_pg["port"],
      user=ROL,
      password=env["POSTGRES_PASSWORD"],
      dbname=BASE,
    )
    with psycopg.connect(conninfo_app) as conexion:
      with conexion.cursor() as cursor:
        cursor.execute("SELECT nombre FROM usuarios WHERE rol::text = 'administrador'")
        assert cursor.fetchone()[0] == "admin"

    # El configurador debe ser idempotente si se vuelve a ejecutar.
    segunda = subprocess.run(
      [
        sys.executable,
        str(RAIZ_BACKEND / "installer" / "tools" / "configurar_instalacion.py"),
        "--config",
        str(archivo_config),
      ],
      cwd=RAIZ_BACKEND,
      env=entorno,
      capture_output=True,
      text=True,
      check=False,
    )
    assert segunda.returncode == 0, segunda.stderr
    assert json.loads(segunda.stdout.strip().splitlines()[-1])["admin_creado"] is False
  finally:
    with psycopg.connect(_conninfo(administrador_pg), autocommit=True) as conexion:
      with conexion.cursor() as cursor:
        cursor.execute(
          sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(BASE))
        )
        cursor.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(ROL)))
