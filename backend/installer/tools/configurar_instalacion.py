"""Deja lista una instalación de Windows: BD, .env, XML de WinSW y admin.

El instalador (Inno Setup) escribe un JSON temporal con lo que completó en el
asistente y llama a este script antes de iniciar el servicio. Así ninguna
credencial viaja por la línea de comandos y el .env se genera en un solo lugar.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

# Al ejecutarse como script, Python antepone installer/tools al sys.path.
# El código se importa como `app.models...`, así que además de la raíz de la
# aplicación hay que exponer su directorio padre (donde vive el paquete app).
RAIZ_APP = Path(__file__).resolve().parents[2]
PADRE_APP = RAIZ_APP.parent
for _ruta in (PADRE_APP, RAIZ_APP):
  if str(_ruta) not in sys.path:
    sys.path.insert(0, str(_ruta))

CAMPOS_OBLIGATORIOS = (
  "datos_dir",
  "app_dir",
  "postgres_admin_user",
  "postgres_admin_password",
  "postgres_host",
  "postgres_port",
  "postgres_db",
  "admin_usuario",
  "admin_clave",
)


def _salida_tailscale(argumentos: list[str]) -> str:
  """Ejecuta tailscale.exe desde el PATH o desde su ruta de Windows."""
  candidatos = (
    shutil.which("tailscale"),
    r"C:\Program Files\Tailscale\tailscale.exe",
    r"C:\Program Files (x86)\Tailscale\tailscale.exe",
  )
  for ejecutable in candidatos:
    if not ejecutable:
      continue
    try:
      resultado = subprocess.run(
        [ejecutable, *argumentos],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
      )
    except (OSError, subprocess.TimeoutExpired):
      continue
    if resultado.returncode == 0:
      return resultado.stdout
  return ""


def detectar_tailscale() -> tuple[str, str]:
  """Devuelve el nombre MagicDNS y la IP de Tailscale detectados."""
  lineas = _salida_tailscale(["ip", "-4"]).splitlines()
  ip = next((linea.strip() for linea in lineas if linea.strip().startswith("100.")), "")

  nombre = ""
  crudo = _salida_tailscale(["status", "--json"])
  if crudo:
    try:
      propio = json.loads(crudo).get("Self", {})
      # El DNSName es el nombre MagicDNS real; HostName suele ser el nombre de
      # la máquina y no resuelve desde otras clientes del tailnet.
      nombre = (propio.get("DNSName") or "").rstrip(".").split(".")[0] or propio.get(
        "HostName", ""
      )
    except (AttributeError, json.JSONDecodeError):
      nombre = ""
  return nombre, ip


def cargar_config(ruta: str | Path) -> dict:
  """Lee y valida el JSON que produce el asistente del instalador."""
  # utf-8-sig acepta el JSON con o sin BOM (TStringList.SaveToFile de Inno
  # Setup puede agregar uno según la versión).
  datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
  faltan = [campo for campo in CAMPOS_OBLIGATORIOS if not datos.get(campo)]
  if faltan:
    raise SystemExit(f"Faltan datos en la configuración: {', '.join(faltan)}")

  try:
    datos["postgres_port"] = int(datos["postgres_port"])
    datos["servicio_port"] = int(datos.get("servicio_port", 8000))
  except (TypeError, ValueError) as error:
    raise SystemExit("Los puertos deben ser números enteros.") from error

  if datos["postgres_port"] <= 0 or datos["servicio_port"] <= 0:
    raise SystemExit("Los puertos deben ser mayores que cero.")

  if len(str(datos["admin_clave"])) < 8:
    raise SystemExit("La clave del administrador debe tener al menos 8 caracteres.")

  datos.setdefault("app_db_user", "servicio_sm")
  datos.setdefault("log_level", "info")
  datos.setdefault("rotar_clave_app", False)

  # Los campos de Tailscale son opcionales: el asistente los deja vacíos y se
  # detectan aquí, ya dentro del equipo servidor.
  if not datos.get("servicio_hostname") or not datos.get("servicio_ip"):
    nombre, ip = detectar_tailscale()
    datos["servicio_hostname"] = datos.get("servicio_hostname") or nombre
    datos["servicio_ip"] = datos.get("servicio_ip") or ip or "127.0.0.1"
  return datos


def leer_env(ruta: Path) -> dict[str, str]:
  """Lee un .env existente para preservar valores en actualizaciones."""
  if not ruta.is_file():
    return {}

  valores: dict[str, str] = {}
  for linea in ruta.read_text(encoding="utf-8").splitlines():
    texto = linea.strip()
    if not texto or texto.startswith("#") or "=" not in texto:
      continue
    clave, valor = texto.split("=", 1)
    valores[clave.strip()] = valor.strip().strip('"')
  return valores


def secretos(env_actual: dict[str, str]) -> tuple[str, str]:
  """Reutiliza los secretos existentes o genera unos nuevos."""
  clave = env_actual.get("SECRET_KEY") or secrets.token_urlsafe(48)
  if len(clave.encode("utf-8")) < 32:
    raise SystemExit("El SECRET_KEY actual es demasiado corto; genera uno nuevo.")

  password = env_actual.get("POSTGRES_PASSWORD") or secrets.token_urlsafe(24)
  return clave, password


def formatear_valor(valor: object) -> str:
  """Escapa un valor para python-dotenv."""
  texto = str(valor)
  if any(caracter in texto for caracter in " \t#\"'"):
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"') + '"'
  return texto


def construir_env(
  config: dict,
  secret_key: str,
  password_app: str,
  env_actual: dict[str, str] | None = None,
) -> dict[str, str]:
  """Arma el .env completo, conservando claves no administradas."""
  datos = dict(env_actual or {})
  datos.update(
    {
      "POSTGRES_USER": config["app_db_user"],
      "POSTGRES_PASSWORD": password_app,
      "POSTGRES_HOST": config["postgres_host"],
      "POSTGRES_PORT": config["postgres_port"],
      "POSTGRES_DB": config["postgres_db"],
      "DEBUG": "False",
      "STORAGE_ROOT": Path(config["datos_dir"], "archivos").as_posix(),
      "REUTILIZAR_DOCUMENTOS_IGUALES": "True",
      "SECRET_KEY": secret_key,
      "ALGORITHM": "HS256",
      "ACCESS_TOKEN_EXPIRE_MINUTES": "360",
      "SERVICIO_HOSTNAME": config["servicio_hostname"],
      "SERVICIO_IP": config["servicio_ip"],
      "SERVICIO_PORT": config["servicio_port"],
      "LOG_LEVEL": config["log_level"],
      "INSTITUCION_NOMBRE": config.get(
        "institucion_nombre", "UNIDAD EDUCATIVA PRIVADA SANTA MARTA"
      ),
      "LOGO_SANTA_MARTA_PATH": config.get(
        "logo_path",
        Path(config["app_dir"], "assets", "logo_santa_marta_grande.png").as_posix(),
      ),
    }
  )
  return datos


def escribir_env(ruta: Path, datos: dict[str, str]) -> None:
  """Escribe el .env con las claves administradas primero."""
  preferidas = (
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "POSTGRES_DB",
    "DEBUG",
    "STORAGE_ROOT",
    "REUTILIZAR_DOCUMENTOS_IGUALES",
    "SECRET_KEY",
    "ALGORITHM",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "SERVICIO_HOSTNAME",
    "SERVICIO_IP",
    "SERVICIO_PORT",
    "LOG_LEVEL",
    "INSTITUCION_NOMBRE",
    "LOGO_SANTA_MARTA_PATH",
  )
  lineas = [
    f"{clave}={formatear_valor(datos[clave])}" for clave in preferidas if clave in datos
  ]
  lineas += [
    f"{clave}={formatear_valor(valor)}"
    for clave, valor in datos.items()
    if clave not in preferidas
  ]
  ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
  asegurar_permisos(ruta)


def _sid_usuario_actual() -> str | None:
  """Devuelve el SID del usuario que ejecuta el instalador, si es Windows."""
  if os.name != "nt":
    return None
  resultado = subprocess.run(["whoami", "/user"], capture_output=True, check=False)
  # whoami escribe en la codepage del sistema; el SID es ASCII, así que basta
  # con ignorar los bytes no decodificables del encabezado en español.
  salida = resultado.stdout.decode("utf-8", errors="ignore")
  hallazgo = re.search(r"S-1-\d+(?:-\d+)+", salida)
  return hallazgo.group(0) if hallazgo else None


def asegurar_permisos(ruta: Path) -> None:
  """Solo el instalador, Administradores y SYSTEM pueden leer el archivo sensible.

  El propio configurador vuelve a leer el .env justo después de escribirlo
  (para inicializar la BD), así que hay que conservar acceso para el usuario
  que ejecuta el instalador. Si solo se dejan Administradores y SYSTEM, un
  proceso sin token elevado no puede leerlo y la configuración falla.
  """
  if os.name == "nt":
    argumentos = [
      "icacls",
      str(ruta),
      "/inheritance:r",
      "/grant:r",
      "*S-1-5-32-544:(F)",
      "*S-1-5-18:(F)",
    ]
    sid = _sid_usuario_actual()
    if sid:
      argumentos.append(f"*{sid}:(F)")
    subprocess.run(argumentos, capture_output=True, check=False)
  else:
    os.chmod(ruta, 0o600)


def preparar_bd(config: dict, password_app: str) -> None:
  """Crea el rol y la base de datos si no existen."""
  conninfo = make_conninfo(
    host=config["postgres_host"],
    port=config["postgres_port"],
    user=config["postgres_admin_user"],
    password=config["postgres_admin_password"],
    dbname="postgres",
  )
  rol = config["app_db_user"]
  base = config["postgres_db"]

  with (
    psycopg.connect(conninfo, autocommit=True) as conexion,
    conexion.cursor() as cursor,
  ):
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (rol,))
    existe_rol = cursor.fetchone() is not None
    if not existe_rol:
      cursor.execute(
        sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
          sql.Identifier(rol), sql.Literal(password_app)
        )
      )
    else:
      # Alinear siempre la clave del rol con la que se escribe en el .env.
      # Si una instalación anterior generó una clave distinta, sin esto el
      # servicio no podría conectarse y el instalador reportaría un error de
      # PostgreSQL aunque las credenciales de administrador sean correctas.
      cursor.execute(
        sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
          sql.Identifier(rol), sql.Literal(password_app)
        )
      )

    cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (base,))
    if not cursor.fetchone():
      cursor.execute(
        sql.SQL("CREATE DATABASE {} OWNER {}").format(
          sql.Identifier(base), sql.Identifier(rol)
        )
      )

  # PostgreSQL 15+ no permite crear objetos en public a usuarios que no sean
  # superusuarios, aunque sean dueños de la base. El instalador necesita crear
  # tipos/tablas allí, así que concede el permiso explícitamente.
  conninfo_app = make_conninfo(
    host=config["postgres_host"],
    port=config["postgres_port"],
    user=config["postgres_admin_user"],
    password=config["postgres_admin_password"],
    dbname=base,
  )
  with (
    psycopg.connect(conninfo_app, autocommit=True) as conexion,
    conexion.cursor() as cursor,
  ):
    cursor.execute(
      sql.SQL("GRANT CREATE ON SCHEMA public TO {}").format(sql.Identifier(rol))
    )
    _transferir_propiedad_objetos(cursor, config["postgres_admin_user"], rol)


def _transferir_propiedad_objetos(cursor, administrador: str, rol: str) -> None:
  """Hace dueño de los objetos de la app al rol del servicio.

  Cuando el instalador apunta a una base ya existente (por ejemplo la de
  desarrollo), las tablas y enums pertenecen al administrador. Las migraciones
  ejecutan ALTER TABLE/ALTER TYPE y PostgreSQL exige ser dueño, así que un
  simple GRANT no basta. Se transferen solo objetos del esquema public que
  sean propiedad del administrador, sin tocar objetos compartidos del cluster.
  """
  cursor.execute(
    """
    SELECT 'TABLE'::text AS tipo, tablename AS nombre
      FROM pg_tables
     WHERE schemaname = 'public' AND tableowner = %s
    UNION ALL
    SELECT 'VIEW'::text, viewname
      FROM pg_views
     WHERE schemaname = 'public' AND viewowner = %s
    UNION ALL
    SELECT 'TYPE'::text, typname
      FROM pg_type AS t
      JOIN pg_namespace AS n ON n.oid = t.typnamespace
     WHERE n.nspname = 'public' AND t.typtype IN ('e', 'd')
       AND pg_get_userbyid(t.typowner) = %s
    ORDER BY 1, 2
    """,
    (administrador, administrador, administrador),
  )
  objetos = cursor.fetchall()
  for tipo, nombre in objetos:
    cursor.execute(
      sql.SQL("ALTER {} {}.{} OWNER TO {}").format(
        sql.SQL(tipo),
        sql.Identifier("public"),
        sql.Identifier(nombre),
        sql.Identifier(rol),
      )
    )


def renderizar_xml(config: dict, ruta_env: Path) -> str:
  """Rellena la plantilla de WinSW con las rutas de esta instalación."""
  plantilla = Path(__file__).resolve().parents[1] / "winsw" / "servicio-comunitario.xml"
  texto = plantilla.read_text(encoding="utf-8")
  app_dir = Path(config["app_dir"])
  datos_dir = Path(config["datos_dir"])
  python = app_dir / (
    ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
  )
  reemplazos = {
    "PYTHON_EXE": python.as_posix(),
    "APP_DIR": app_dir.as_posix(),
    "LOG_DIR": datos_dir.joinpath("logs").as_posix(),
    "ENV_FILE": ruta_env.as_posix(),
  }
  # escape() cubre &, < y >; las comillas también deben escaparse porque los
  # valores se insertan dentro de atributos XML entre comillas dobles.
  markup = {'"': "&quot;"}
  for clave, valor in reemplazos.items():
    texto = texto.replace("{{" + clave + "}}", escape(valor, markup))
  return texto


def url_acceso(config: dict) -> str:
  """Devuelve la URL que deben abrir las clientas."""
  host = config["servicio_hostname"] or config["servicio_ip"]
  return f"http://{host}:{config['servicio_port']}"


def inicializar_y_crear_admin(config: dict, ruta_env: Path) -> bool:
  """Crea esquema, semilla y administrador. Devuelve si creó el admin."""
  os.environ["SERVICIO_ENV_FILE"] = str(ruta_env)

  # Importaciones diferidas: config.py necesita el .env recién escrito.
  from sqlmodel import Session, select

  from app.models.db import Usuarios
  from app.models.enums import RolesUsuario
  from app.models.session import engine, inicializar_base_datos
  from app.utils.security import obtener_hash_clave

  inicializar_base_datos()
  with Session(engine) as sesion:
    existe = sesion.exec(
      select(Usuarios)
      .where(Usuarios.rol == RolesUsuario.administrador)
      .where(Usuarios.fecha_eliminacion.is_(None))
    ).first()
    if existe:
      return False

    if (
      sesion.exec(
        select(Usuarios).where(Usuarios.nombre == config["admin_usuario"])
      ).first()
      is not None
    ):
      raise SystemExit(f"El usuario '{config['admin_usuario']}' ya existe.")

    nuevo_admin = Usuarios(
      nombre=config["admin_usuario"],
      clave=obtener_hash_clave(config["admin_clave"]),
      rol=RolesUsuario.administrador,
    )
    sesion.add(nuevo_admin)
    sesion.commit()
    print(f"Administrador '{config['admin_usuario']}' creado correctamente.")
    return True


def ejecutar(config: dict) -> dict:
  """Ejecuta toda la configuración y devuelve un resumen."""
  datos_dir = Path(config["datos_dir"])
  app_dir = Path(config["app_dir"])
  for carpeta in ("archivos", "logs", "backups"):
    datos_dir.joinpath(carpeta).mkdir(parents=True, exist_ok=True)

  ruta_env = datos_dir / ".env"
  actual = leer_env(ruta_env)
  secret_key, password_app = secretos(actual)

  preparar_bd(config, password_app)
  escribir_env(ruta_env, construir_env(config, secret_key, password_app, actual))

  ruta_xml = app_dir / "servicio-comunitario.xml"
  ruta_xml.parent.mkdir(parents=True, exist_ok=True)
  ruta_xml.write_text(renderizar_xml(config, ruta_env), encoding="utf-8")

  url = url_acceso(config)
  datos_dir.joinpath("acceso.txt").write_text(url + "\n", encoding="utf-8")
  admin_creado = inicializar_y_crear_admin(config, ruta_env)

  return {
    "ok": True,
    "url": url,
    "env_file": ruta_env.as_posix(),
    "servicio_xml": ruta_xml.as_posix(),
    "admin_creado": admin_creado,
  }


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument(
    "--config", required=True, help="JSON con los datos del asistente"
  )
  argumentos = parser.parse_args()
  resultado = ejecutar(cargar_config(argumentos.config))
  print(json.dumps(resultado, ensure_ascii=False))


if __name__ == "__main__":
  sys.exit(main())
