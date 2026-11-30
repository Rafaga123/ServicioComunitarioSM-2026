"""Carga jerárquica e idempotente de nóminas para producción.

Es la misma carga que `cargar_datos_prueba`, pero **no crea** los tres
usuarios de prueba (`admin_prueba`, `secretaria_liceo`, `secretaria_escuela`).
El administrador inicial debe existir previamente (lo crea el instalador).

Uso (desde la carpeta `backend/` con el entorno virtual activo):

    python -m scripts.cargar_datos_produccion
    python -m scripts.cargar_datos_produccion --sql ruta.sql --json ruta.json
    python -m scripts.cargar_datos_produccion --solo-reclasificar-docentes
    python -m scripts.cargar_datos_produccion --recrear-tablas

Los datos sensibles viven solo en `scripts/nominas/` (carpeta ignorada por Git).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from sqlmodel import Session, SQLModel

from app.models.session import create_db_tables, engine
from scripts.cargar_datos_prueba import (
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
