"""Carga completa, jerárquica e idempotente de los datos de prueba de nóminas.

Uso (desde la carpeta backend/ con el entorno virtual activo):

    python -m scripts.cargar_datos_prueba
    python -m scripts.cargar_datos_prueba --clave "OtraClave2026!"
    python -m scripts.cargar_datos_prueba --limpiar
    python -m scripts.cargar_datos_prueba --limpiar --si
    python -m scripts.cargar_datos_prueba --solo-reclasificar-docentes
    python -m scripts.cargar_datos_prueba --recrear-tablas

Los datos sensibles viven solo en scripts/nominas/ (carpeta ignorada por Git).
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

from sqlalchemy import inspect
from sqlmodel import Session, SQLModel, select

import app.models.enums as en
from app.core.semilla import sembrar_datos
from app.models.db import (
  AsignaturasDocentes,
  Docentes,
  Grados,
  Horarios,
  PeriodosLectivos,
  Secciones,
  Usuarios,
)
from app.models.enums import EspecialidadCoordinador as es
from app.models.session import create_db_tables, engine
from app.utils.security import obtener_hash_clave
from scripts.sembrar_horarios import sembrar_horarios_desde_json

RUTA_NOMINAS = Path(__file__).with_name("nominas")
RUTA_SQL = RUTA_NOMINAS / "00_todo_seed.sql"
RUTA_JSON = RUTA_NOMINAS / "horarios_liceo_2026.json"
CLAVE_PRUEBA_DEFECTO = "Prueba123*"

USUARIOS_PRUEBA = (
  ("admin_prueba", en.RolesUsuario.administrador, None, None),
  ("secretaria_liceo", en.RolesUsuario.secretaria, en.NivelEducativo.liceo, None),
  ("secretaria_escuela", en.RolesUsuario.secretaria, en.NivelEducativo.escuela, None),
  ("coordinador_escuela", en.RolesUsuario.coordinador, en.NivelEducativo.escuela, None),
  (
    "coordinador_liceo",
    en.RolesUsuario.coordinador,
    en.NivelEducativo.liceo,
    es.academico,
  ),
)


def asegurar_periodos_lectivos(session: Session, contenido_sql: str) -> list[int]:
  """Precrea los periodos por nivel que el seed histórico da por activos.

  El SQL de nóminas inserta `periodos_lectivos` sin `nivel`, columna que hoy es
  NOT NULL y única por (anio, nivel). Al crear ambos niveles primero, ese INSERT
  queda como no-op y el resto del seed se ejecuta sin violaciones.
  """
  anios = sorted(
    {
      int(hallazgo.group(1))
      for hallazgo in re.finditer(
        r"INSERT\s+INTO\s+periodos_lectivos\b.*?\bSELECT\s+(\d{4})\b",
        contenido_sql,
        re.IGNORECASE | re.DOTALL,
      )
    }
  )
  if not anios:
    return []

  for anio in anios:
    for nivel in en.NivelEducativo:
      periodo = session.exec(
        select(PeriodosLectivos).where(
          PeriodosLectivos.anio == anio,
          PeriodosLectivos.nivel == nivel,
        )
      ).first()
      if periodo is None:
        session.add(
          PeriodosLectivos(anio=anio, nivel=nivel, activo=True, cerrado=False)
        )
      elif periodo.fecha_eliminacion is not None:
        periodo.fecha_eliminacion = None
        periodo.activo = True
      elif not periodo.cerrado:
        periodo.activo = True
  session.commit()
  return anios


def ejecutar_seed(session: Session, ruta_sql: Path) -> int:
  """Ejecuta el SQL adaptado en una sola transacción y devuelve el total de INSERT."""
  contenido = ruta_sql.read_text(encoding="utf-8")
  asegurar_periodos_lectivos(session, contenido)
  lineas = [
    linea
    for linea in contenido.splitlines(keepends=True)
    if not re.match(r"^\s*(SET\s+client_encoding|BEGIN;|COMMIT;)", linea, re.IGNORECASE)
  ]
  sql = "".join(lineas)
  # Ejecutar sentencia por sentencia funciona igual en psycopg y en SQLite (smokes).
  sentencias = []
  for bloque in re.split(r";\s*\n", sql):
    bloque = bloque.strip()
    if not bloque:
      continue
    codigo = "\n".join(
      linea for linea in bloque.splitlines() if not linea.strip().startswith("--")
    ).strip()
    if codigo:
      sentencias.append(bloque)
  for sentencia in sentencias:
    session.connection().exec_driver_sql(sentencia + ";")
  session.commit()
  return sql.count("INSERT INTO")


def cargar_horarios(
  session: Session, ruta_json: Path, actualizar_existentes: bool = True
) -> dict[str, int]:
  datos = json.loads(ruta_json.read_text(encoding="utf-8"))
  return sembrar_horarios_desde_json(session, datos, actualizar_existentes)


def limpiar_tablas(session: Session) -> int:
  """Vacía todas las tablas conocidas y reinicia sus secuencias.

  En PostgreSQL usa un único `TRUNCATE ... RESTART IDENTITY CASCADE`, que es
  transaccional y no toca el esquema, las extensiones ni los tipos enum. En
  SQLite (solo pruebas) borra las filas de hijas a padres porque no tiene
  `TRUNCATE`.
  """
  inspector = inspect(session.connection())
  tablas = [
    tabla
    for tabla in SQLModel.metadata.sorted_tables
    if inspector.has_table(tabla.name)
  ]
  if not tablas:
    return 0

  if session.get_bind().dialect.name == "postgresql":
    nombres = ", ".join(f'"{tabla.name}"' for tabla in tablas)
    session.connection().exec_driver_sql(
      f"TRUNCATE TABLE {nombres} RESTART IDENTITY CASCADE"
    )
  else:
    for tabla in reversed(tablas):
      session.execute(tabla.delete())

  session.commit()
  return len(tablas)


def confirmar_destruccion(accion: str) -> bool:
  """Pide una confirmación explícita antes de borrar datos."""
  print(f"ADVERTENCIA: {accion}")
  url = engine.url
  print(f"Base de datos: {url.host}:{url.port}/{url.database}")
  try:
    respuesta = input("Escribe SI para continuar: ").strip().upper()
  except EOFError:
    return False
  return respuesta == "SI"


def reclasificar_docentes_sin_materias(session: Session) -> dict[str, int]:
  """Pasa a ESCUELA los docentes de LICEO sin asignaturas ni horarios activos.

  Se ejecuta después de cargar los horarios para que los vínculos ya existan.
  Es idempotente: los docentes ya reclasificados no se cuentan de nuevo.
  """
  contadores = {
    "reclasificados": 0,
    "omitidos_por_titularidad_liceo": 0,
  }
  docentes = session.exec(
    select(Docentes).where(
      Docentes.nivel == en.NivelEducativo.liceo,
      Docentes.fecha_eliminacion.is_(None),
    )
  ).all()

  for docente in docentes:
    if docente.id is None:
      continue

    vinculos = session.exec(
      select(AsignaturasDocentes).where(
        AsignaturasDocentes.id_docente == docente.id,
        AsignaturasDocentes.fecha_eliminacion.is_(None),
      )
    ).first()
    horarios = session.exec(
      select(Horarios).where(
        Horarios.id_docente == docente.id,
        Horarios.fecha_eliminacion.is_(None),
      )
    ).first()
    titular_liceo = session.exec(
      select(Secciones)
      .join(Grados, Secciones.id_grado == Grados.id)
      .where(
        Secciones.id_docente_titular == docente.id,
        Secciones.fecha_eliminacion.is_(None),
        Grados.fecha_eliminacion.is_(None),
        Grados.nivel == en.NivelEducativo.liceo,
      )
    ).first()

    if titular_liceo is not None:
      contadores["omitidos_por_titularidad_liceo"] += 1
      continue
    if vinculos is not None or horarios is not None:
      continue

    docente.nivel = en.NivelEducativo.escuela
    contadores["reclasificados"] += 1

  session.commit()
  return contadores


def crear_usuarios_prueba(session: Session, clave: str) -> dict[str, int]:
  contadores = {"creados": 0, "existentes": 0}
  for nombre, rol, nivel, especialidad in USUARIOS_PRUEBA:
    existente = session.exec(
      select(Usuarios).where(
        Usuarios.nombre == nombre,
        Usuarios.fecha_eliminacion.is_(None),
      )
    ).first()
    if existente is not None:
      contadores["existentes"] += 1
      continue

    session.add(
      Usuarios(
        nombre=nombre,
        clave=obtener_hash_clave(clave),
        rol=rol,
        nivel=nivel,
        especialidad=especialidad,
      )
    )
    contadores["creados"] += 1

  session.commit()
  return contadores


def cargar_datos_prueba(
  session: Session,
  ruta_sql: Path = RUTA_SQL,
  ruta_json: Path = RUTA_JSON,
  clave: str = CLAVE_PRUEBA_DEFECTO,
  actualizar_horarios: bool = True,
  incluir_usuarios_prueba: bool = True,
) -> dict:
  """Carga todo en orden de dependencias. Puede ejecutarse las veces que haga falta.

  `incluir_usuarios_prueba=False` deja de crear los tres usuarios de prueba;
  lo usa el script de carga de producción.
  """
  faltantes = [str(r) for r in (ruta_sql, ruta_json) if not r.is_file()]
  if faltantes:
    raise FileNotFoundError("Faltan datos locales de nóminas: " + ", ".join(faltantes))

  grados, bloques, articulos = sembrar_datos(session)
  inserciones = ejecutar_seed(session, ruta_sql)
  horarios = cargar_horarios(session, ruta_json, actualizar_horarios)
  docentes = reclasificar_docentes_sin_materias(session)
  usuarios = (
    crear_usuarios_prueba(session, clave)
    if incluir_usuarios_prueba
    else {"creados": 0, "existentes": 0}
  )

  return {
    "catalogo": {
      "grados_nuevos": grados,
      "bloques_nuevos": bloques,
      "articulos_nuevos": articulos,
    },
    "sql_inserciones": inserciones,
    "horarios": horarios,
    "docentes": docentes,
    "usuarios": usuarios,
  }


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Carga los datos de prueba de nóminas en orden de dependencias."
  )
  parser.add_argument("--sql", type=Path, default=RUTA_SQL)
  parser.add_argument("--json", type=Path, default=RUTA_JSON)
  parser.add_argument(
    "--clave",
    default=os.getenv("CLAVE_PRUEBA", CLAVE_PRUEBA_DEFECTO),
    help="Clave de los usuarios de prueba (defecto: Prueba123*)",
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
    "--limpiar",
    action="store_true",
    help=(
      "Borra todas las filas de las tablas y reinicia los IDs antes de cargar. "
      "Conserva el esquema, las migraciones y los tipos enum."
    ),
  )
  parser.add_argument(
    "--si",
    action="store_true",
    help="No pide confirmación para --limpiar ni para --recrear-tablas.",
  )
  parser.add_argument(
    "--recrear-tablas",
    action="store_true",
    help="ADVERTENCIA: borra todas las tablas y sus datos antes de cargar.",
  )
  args = parser.parse_args()

  if args.limpiar and args.recrear_tablas:
    parser.error("--limpiar no puede combinarse con --recrear-tablas")
  if args.limpiar and args.solo_reclasificar_docentes:
    parser.error("--limpiar no puede combinarse con --solo-reclasificar-docentes")
  if args.solo_reclasificar_docentes and args.recrear_tablas:
    parser.error(
      "--solo-reclasificar-docentes no puede combinarse con --recrear-tablas"
    )

  if not args.solo_reclasificar_docentes:
    faltantes = [str(ruta) for ruta in (args.sql, args.json) if not ruta.is_file()]
    if faltantes:
      parser.error("Faltan datos locales de nóminas: " + ", ".join(faltantes))

  if (args.limpiar or args.recrear_tablas) and not args.si:
    accion = (
      "se van a borrar todas las filas de las tablas antes de cargar."
      if args.limpiar
      else "se van a borrar todas las tablas y sus datos antes de cargar."
    )
    if not confirmar_destruccion(accion):
      print("Cancelado.")
      return

  if args.recrear_tablas:
    print("ADVERTENCIA: --recrear-tablas borra todas las tablas y sus datos.")
    SQLModel.metadata.drop_all(engine)
  create_db_tables()

  if args.limpiar:
    with Session(engine) as session:
      tablas = limpiar_tablas(session)
    print(f"Base limpia: {tablas} tablas vaciadas y secuencias reiniciadas.")

  if args.solo_reclasificar_docentes:
    with Session(engine) as session:
      docentes = reclasificar_docentes_sin_materias(session)
    print(
      f"Docentes: {docentes['reclasificados']} reclasificados a ESCUELA, "
      f"{docentes['omitidos_por_titularidad_liceo']} omitidos por titularidad de LICEO"
    )
    return

  with Session(engine) as session:
    resumen = cargar_datos_prueba(
      session,
      ruta_sql=args.sql,
      ruta_json=args.json,
      clave=args.clave,
      actualizar_horarios=not args.no_actualizar_horarios,
      incluir_usuarios_prueba=True,
    )

  catalogo = resumen["catalogo"]
  horarios = resumen["horarios"]
  docentes = resumen["docentes"]
  usuarios = resumen["usuarios"]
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
  print(
    f"Usuarios: {usuarios['creados']} creados, {usuarios['existentes']} ya existían"
  )
  print("Carga finalizada. Clave de prueba documentada en README (sección 8.3).")


if __name__ == "__main__":
  main()
