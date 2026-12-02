"""Carga jerárquica e idempotente de nóminas para producción.

Es la misma carga que `cargar_datos_prueba`, pero **no crea** los tres
usuarios de prueba (`admin_prueba`, `secretaria_liceo`, `secretaria_escuela`).
El administrador inicial debe existir previamente (lo crea el instalador).

Uso (desde la carpeta `backend/` con el entorno virtual activo):

    python -m scripts.cargar_datos_produccion
    python -m scripts.cargar_datos_produccion --sql ruta.sql --json ruta.json
    python -m scripts.cargar_datos_produccion --solo-reclasificar-docentes
    python -m scripts.cargar_datos_produccion --recrear-tablas

También se puede ejecutar desde el pendrive con el Python de la instalación:

    "C:\\Program Files\\ServicioComunitario\\app\\.venv\\Scripts\\python.exe" ^
      cargar_datos_produccion.py --app-dir "C:\\Program Files\\ServicioComunitario\\app" ^
      --sql nominas\\00_todo_seed.sql --json nominas\\horarios_liceo_2026.json

Los datos sensibles viven solo en `scripts/nominas/` (carpeta ignorada por Git).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def _bootstrap_app() -> None:
  """Expone el paquete `app` y `scripts` desde el layout del instalador.

  El instalador deja el paquete `app` en `{app}\\app`; al ejecutar un script
  desde esa carpeta, `import app` falla salvo que su padre esté en `sys.path`.
  Se admiten `SERVICIO_APP_DIR`, `--app-dir`, la ubicación del intérprete y la
  instalación por defecto. En el repo también deja importable `scripts/`.
  """

  candidatos: list[Path] = []

  env = os.getenv("SERVICIO_APP_DIR")
  if env:
    candidatos.append(Path(env))

  for i, arg in enumerate(sys.argv):
    if arg == "--app-dir" and i + 1 < len(sys.argv):
      candidatos.append(Path(sys.argv[i + 1]))
    elif arg.startswith("--app-dir="):
      candidatos.append(Path(arg.split("=", 1)[1]))

  for padre in Path(sys.executable).resolve().parents:
    candidatos.append(padre)

  candidatos.extend(
    [
      Path(r"C:\Program Files\ServicioComunitario"),
      Path.cwd(),
      Path(__file__).resolve().parent.parent,
    ]
  )

  vistos: set[str] = set()
  for base in candidatos:
    try:
      base = base.resolve()
    except OSError:
      continue
    key = str(base).lower()
    if key in vistos:
      continue
    vistos.add(key)

    if (base / "app" / "__init__.py").is_file() or (base / "app" / "main.py").is_file():
      rutas = [base, base / "app"]
    elif (base / "main.py").is_file() and base.name == "app":
      rutas = [base.parent, base]
    else:
      continue

    for ruta in rutas:
      if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))
    return


_bootstrap_app()

from sqlmodel import Session, SQLModel  # noqa: E402

from app.models.session import create_db_tables, engine  # noqa: E402
from scripts.cargar_datos_prueba import (  # noqa: E402
  RUTA_JSON,
  RUTA_SQL,
  cargar_datos_prueba,
  reclasificar_docentes_sin_materias,
)


def cargar_datos_produccion(
  session: Session,
  ruta_sql: Path = RUTA_SQL,
  ruta_json: Path = RUTA_JSON,
  actualizar_horarios: bool = True,
) -> dict:
  """Ejecuta la carga completa sin los usuarios de prueba."""
  resumen = cargar_datos_prueba(
    session,
    ruta_sql=ruta_sql,
    ruta_json=ruta_json,
    actualizar_horarios=actualizar_horarios,
    incluir_usuarios_prueba=False,
  )
  resumen["usuarios"] = {"creados": 0, "existentes": 0, "omitidos": True}
  return resumen


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Carga los datos de nóminas en producción, sin usuarios de prueba."
  )
  parser.add_argument("--sql", type=Path, default=RUTA_SQL)
  parser.add_argument("--json", type=Path, default=RUTA_JSON)
  parser.add_argument(
    "--app-dir",
    type=Path,
    default=None,
    help=(
      "Ruta a la carpeta que contiene el paquete app (o la carpeta app misma). "
      "También se puede definir con SERVICIO_APP_DIR."
    ),
  )
  parser.add_argument(
    "--no-actualizar-horarios",
    action="store_true",
    help="No sobreescribe asignatura/docente de horarios ya existentes.",
  )
  parser.add_argument(
    "--solo-reclasificar-docentes",
    action="store_true",
    help="Pasa a ESCUELA los docentes sin asignaturas ni horarios activos y sale.",
  )
  parser.add_argument(
    "--recrear-tablas",
    action="store_true",
    help="ADVERTENCIA: borra todas las tablas y sus datos antes de cargar.",
  )
  args = parser.parse_args()

  if args.solo_reclasificar_docentes and args.recrear_tablas:
    parser.error(
      "--solo-reclasificar-docentes no puede combinarse con --recrear-tablas"
    )

  if args.recrear_tablas:
    print("ADVERTENCIA: --recrear-tablas borra todas las tablas y sus datos.")
    SQLModel.metadata.drop_all(engine)
  create_db_tables()

  if args.solo_reclasificar_docentes:
    with Session(engine) as session:
      docentes = reclasificar_docentes_sin_materias(session)
    print(
      f"Docentes: {docentes['reclasificados']} reclasificados a ESCUELA, "
      f"{docentes['omitidos_por_titularidad_liceo']} omitidos por titularidad de LICEO"
    )
    return

  with Session(engine) as session:
    resumen = cargar_datos_produccion(
      session,
      ruta_sql=args.sql,
      ruta_json=args.json,
      actualizar_horarios=not args.no_actualizar_horarios,
    )

  catalogo = resumen["catalogo"]
  horarios = resumen["horarios"]
  docentes = resumen["docentes"]
  print(
    f"Catálogo base: {catalogo['grados_nuevos']} grados, "
    f"{catalogo['bloques_nuevos']} bloques y "
    f"{catalogo['articulos_nuevos']} artículos nuevos"
  )
  print(f"SQL: {resumen['sql_inserciones']} INSERT ejecutados (idempotente)")
  print(
    "Horarios: "
    f"{horarios['asignaturas_creadas']} asignaturas creadas, "
    f"{horarios['vinculos_creados']} vínculos creados, "
    f"{horarios['horarios_creados']} horarios creados, "
    f"{horarios['horarios_actualizados']} actualizados, "
    f"{horarios['horarios_existentes']} ya existentes"
  )
  print(
    f"Docentes: {docentes['reclasificados']} reclasificados a ESCUELA, "
    f"{docentes['omitidos_por_titularidad_liceo']} omitidos por titularidad de LICEO"
  )
  print("Usuarios: omitidos. Este script no crea usuarios de prueba.")
  print("Carga finalizada.")
  print("Usa el administrador inicial creado por el instalador.")
  print("El hash de su clave se guardó en la configuración de la BD.")


if __name__ == "__main__":
  main()
