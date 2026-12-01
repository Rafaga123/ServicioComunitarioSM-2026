"""Infraestructura de despliegue: .env externo, SPA y generación del configurador."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_BACKEND / "installer" / "tools"))

import configurar_instalacion as configurador  # noqa: E402
from app import main as main_modulo  # noqa: E402
from app import servicio  # noqa: E402


CONFIG_BASE = {
  "app_db_user": "servicio_sm",
  "datos_dir": "C:/ServicioComunitario/datos",
  "app_dir": "C:/Program Files/ServicioComunitario/app",
  "postgres_admin_user": "postgres",
  "postgres_admin_password": "clave-admin-no-debe-guardarse",
  "postgres_host": "127.0.0.1",
  "postgres_port": 5432,
  "postgres_db": "database",
  "admin_usuario": "admin",
  "admin_clave": "clave-larga-del-admin",
  "servicio_hostname": "servidor-servicio",
  "servicio_ip": "100.74.12.8",
  "servicio_port": 8000,
  "log_level": "info",
}


def test_config_lee_el_env_indicado_por_servicio_env_file(tmp_path):
  archivo_env = tmp_path / ".env"
  archivo_env.write_text(
    "SECRET_KEY=clave-super-larga-y-segura-para-pruebas-1234567890\n"
    "SERVICIO_HOSTNAME=servidor-servicio\n"
    "SERVICIO_PORT=9000\n"
    "SERVICIO_IP=100.1.2.3\n"
    "LOG_LEVEL=debug\n"
    "SERVICIO_ENV_FILE=ignorada\n",
    encoding="utf-8",
  )

  entorno = os.environ.copy()
  for clave in (
    "SECRET_KEY",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "POSTGRES_DB",
    "SERVICIO_HOSTNAME",
    "SERVICIO_IP",
    "SERVICIO_PORT",
    "LOG_LEVEL",
    "FRONTEND_DIST",
  ):
    entorno.pop(clave, None)
  entorno["SERVICIO_ENV_FILE"] = str(archivo_env)

  codigo = (
    "from app.core import config; "
    "print(config.SERVICIO_PORT, config.SERVICIO_HOSTNAME, "
    "config.LOG_LEVEL, config.FRONTEND_DIST.name)"
  )
  resultado = subprocess.run(
    [sys.executable, "-c", codigo],
    cwd=RAIZ_BACKEND,
    env=entorno,
    capture_output=True,
    text=True,
    check=False,
  )
  assert resultado.returncode == 0, resultado.stderr
  assert resultado.stdout.strip() == "9000 servidor-servicio debug static"


def test_sin_spa_el_root_sigue_siendo_health(cliente, tmp_path, monkeypatch):
  monkeypatch.setattr(main_modulo, "FRONTEND_DIST", tmp_path / "sin-spa")
  respuesta = cliente.get("/")
  assert respuesta.status_code == 200
  assert respuesta.json() == {"status": "Ok"}
  assert cliente.get("/estudiantes/1").status_code == 404


def test_con_spa_el_root_y_los_deep_links_devuelven_index(
  cliente, tmp_path, monkeypatch
):
  spa = tmp_path / "web"
  spa.mkdir()
  (spa / "index.html").write_text("<html>SPA Santa Marta</html>", encoding="utf-8")
  (spa / "assets").mkdir()
  (spa / "assets" / "app.js").write_text("console.log('ok')", encoding="utf-8")
  monkeypatch.setattr(main_modulo, "FRONTEND_DIST", spa)

  root = cliente.get("/")
  assert root.status_code == 200
  assert "SPA Santa Marta" in root.text

  profundo = cliente.get("/estudiantes/1")
  assert profundo.status_code == 200
  assert "SPA Santa Marta" in profundo.text

  asset = cliente.get("/assets/app.js")
  assert asset.status_code == 200
  assert asset.text == "console.log('ok')"

  api = cliente.get("/api/no-existe")
  assert api.status_code == 404
  assert api.json()["detail"] == "No encontrado"


def test_resolver_host_prefiere_magicdns_y_cae_a_la_ip(monkeypatch):
  monkeypatch.setattr(servicio.config, "SERVICIO_HOSTNAME", "servidor-servicio")
  monkeypatch.setattr(servicio.config, "SERVICIO_IP", "100.74.12.8")
  monkeypatch.setattr(servicio.socket, "gethostbyname", lambda _: "100.9.9.9")
  assert servicio.resolver_host() == "100.9.9.9"

  def sin_dns(_nombre):
    raise OSError("no resuelve")

  monkeypatch.setattr(servicio.socket, "gethostbyname", sin_dns)
  assert servicio.resolver_host() == "100.74.12.8"

  monkeypatch.setattr(servicio.config, "SERVICIO_HOSTNAME", "")
  assert servicio.resolver_host() == "100.74.12.8"


def test_cargar_config_rechaza_datos_incompletos(tmp_path):
  archivo = tmp_path / "config.json"
  archivo.write_text(json.dumps({"datos_dir": "C:/datos"}), encoding="utf-8")
  with pytest.raises(SystemExit, match="Faltan datos"):
    configurador.cargar_config(archivo)


def test_cargar_config_detecta_tailscale_cuando_faltan(tmp_path, monkeypatch):
  datos = {
    clave: valor
    for clave, valor in CONFIG_BASE.items()
    if clave not in ("servicio_hostname", "servicio_ip")
  }
  archivo = tmp_path / "config.json"
  archivo.write_text(json.dumps(datos), encoding="utf-8")
  monkeypatch.setattr(
    configurador, "detectar_tailscale", lambda: ("servidor-detectado", "100.7.7.7")
  )

  configuracion = configurador.cargar_config(archivo)
  assert configuracion["servicio_hostname"] == "servidor-detectado"
  assert configuracion["servicio_ip"] == "100.7.7.7"


def test_construir_env_preserva_claves_no_administradas():
  config = dict(CONFIG_BASE)
  env = configurador.construir_env(
    config,
    "clave-super-larga-y-segura-para-pruebas-1234567890",
    "clave-aleatoria-del-rol",
    {"LIMITE_LOGIN_IP": "99", "SECRET_KEY": "vieja-pero-larga-y-segura-1234567890"},
  )

  assert env["LIMITE_LOGIN_IP"] == "99"
  assert env["SECRET_KEY"] == "clave-super-larga-y-segura-para-pruebas-1234567890"
  assert env["POSTGRES_USER"] == "servicio_sm"
  assert env["POSTGRES_PASSWORD"] == "clave-aleatoria-del-rol"
  assert env["DEBUG"] == "False"
  assert env["REUTILIZAR_DOCUMENTOS_IGUALES"] == "True"
  assert env["SERVICIO_HOSTNAME"] == "servidor-servicio"
  assert env["SERVICIO_IP"] == "100.74.12.8"
  assert "postgres_admin_password" not in env.values()


def test_escribir_env_no_filtra_la_clave_de_administrador(tmp_path):
  ruta = tmp_path / ".env"
  datos = configurador.construir_env(
    CONFIG_BASE, "clave-super-larga-y-segura-para-pruebas-1234567890", "clave-del-rol"
  )
  configurador.escribir_env(ruta, datos)
  contenido = ruta.read_text(encoding="utf-8")

  assert "SECRET_KEY=clave-super-larga" in contenido
  assert CONFIG_BASE["postgres_admin_password"] not in contenido
  if os.name != "nt":
    assert os.stat(ruta).st_mode & 0o777 == 0o600


def test_xml_de_winsw_apunta_al_env_y_al_modulo_servicio(tmp_path):
  ruta_env = tmp_path / "datos" / ".env"
  xml = configurador.renderizar_xml(CONFIG_BASE, ruta_env)
  assert "{{" not in xml
  assert "-m servicio" in xml
  assert ".venv" in xml
  assert configurador.escape(ruta_env.as_posix()) in xml
  assert "<id>servicio-comunitario-sm</id>" in xml


def test_xml_escapea_comillas_en_rutas_con_espacios(tmp_path):
  ruta_env = tmp_path / 'datos "especiales"' / ".env"
  xml = configurador.renderizar_xml(CONFIG_BASE, ruta_env)
  assert "&quot;" in xml
  assert 'datos "especiales"' not in xml


def test_url_de_acceso_usa_magicdns():
  assert configurador.url_acceso(CONFIG_BASE) == "http://servidor-servicio:8000"
  sin_nombre = {**CONFIG_BASE, "servicio_hostname": ""}
  assert configurador.url_acceso(sin_nombre) == "http://100.74.12.8:8000"
