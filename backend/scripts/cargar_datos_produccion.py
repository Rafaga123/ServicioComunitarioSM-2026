"""Carga jerárquica e idempotente de nóminas para producción.

Es la misma carga que `cargar_datos_prueba`, pero **no crea** los tres
usuarios de prueba (`admin_prueba`, `secretaria_liceo`, `secretaria_escuela`).
El administrador inicial debe existir previamente (lo crea el instalador).

Uso (desde la carpeta `backend/` con el entorno virtual activo, o desde el USB
apuntando a la app instalada):

    python -m scripts.cargar_datos_produccion
    python -m scripts.cargar_datos_produccion --sql ruta.sql --json ruta.json
    python -m scripts.cargar_datos_produccion --solo-reclasificar-docentes
    python -m scripts.cargar_datos_produccion --recrear-tablas
    python cargar_datos_produccion.py --sql nominas/00_todo_seed.sql --json nominas/horarios_liceo_2026.json --app-dir "C:\\Program Files\\ServicioComunitario\app"

Los datos sensibles viven en `scripts/nominas/` (carpeta ignorada por Git).
Para instalaciones el script recibe las rutas con `--sql` y `--json`.

El script es autocontenido: importa solo el paquete `app` y las librerías del
entorno, sin depender de otros módulos de `scripts` ni de la carpeta de datos.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path


def _bootstrap_app() -> None:
  """Asegura que el paquete `app` sea importable al ejecutar desde el USB.

  El script se puede lanzar desde cualquier carpeta (por ejemplo, desde el USB)
  siempre que el backend esté instalado o disponible en una de estas ubicaciones:
  - variable de entorno `SERVICIO_APP_DIR`
  - argumento `--app-dir <ruta>` (se inspecciona antes de argparse)
  - instalación por defecto: `C:\\Program Files\\ServicioComunitario\app`
  - directorio actual y sus padres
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

  # Heurística: si se ejecuta con el venv del backend/instalación, subir desde
  # el ejecutable hasta encontrar una carpeta que contenga el paquete app.
  for padre in Path(sys.executable).resolve().parents:
    candidatos.append(padre)
    if (padre / "app" / "main.py").is_file() or (padre / "app" / "__init__.py").is_file():
      break

  candidatos.extend(
    [
      Path(r"C:\Program Files\ServicioComunitario\app"),
      Path.cwd(),
      Path(__file__).resolve().parent,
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

    # base contiene el paquete app/ (p. ej. backend/ o padre de instalación)
    if (base / "app" / "__init__.py").is_file() or (base / "app" / "main.py").is_file():
      if str(base) not in sys.path:
        sys.path.insert(0, str(base))
      return

    # base ES el paquete app/ (contiene main.py)
    if (base / "main.py").is_file() and base.name == "app":
      padre = base.parent
      if str(padre) not in sys.path:
        sys.path.insert(0, str(padre))
      if str(base) not in sys.path:
        sys.path.insert(0, str(base))
      return


_bootstrap_app()

from sqlmodel import Session, SQLModel, select

from app.core.semilla import sembrar_datos
from app.models.db import (
  Asignaturas,
  AsignaturasDocentes,
  BloquesHorarios,
  Docentes,
  Grados,
  Horarios,
  PeriodosLectivos,
  Secciones,
)
from app.models.enums import NivelEducativo, TipoBloqueHorario
from app.models.session import create_db_tables, engine
from app.utils.fechas import ahora_caracas

RUTA_NOMINAS = Path(__file__).with_name("nominas")
RUTA_SQL = RUTA_NOMINAS / "00_todo_seed.sql"
RUTA_JSON = RUTA_NOMINAS / "horarios_liceo_2026.json"


def normalizar_cedula(cedula: str) -> str:
  """Extrae solo los dígitos de la cédula para comparar sin importar prefijos o guiones."""

  return re.sub(r"\D", "", cedula)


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
    for nivel in NivelEducativo:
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


def sembrar_horarios_desde_json(
  session: Session, datos: dict, actualizar_existentes: bool
) -> dict[str, int]:
  """Inserta asignaturas, asignaturas_docentes y horarios respetando FKs y soft delete."""
  grados_por_numero: dict[int, Grados] = {
    g.numero: g
    for g in session.exec(
      select(Grados).where(Grados.fecha_eliminacion.is_(None))
    ).all()
  }

  bloques_por_numero: dict[int, BloquesHorarios] = {
    b.numero: b
    for b in session.exec(
      select(BloquesHorarios).where(
        BloquesHorarios.tipo == TipoBloqueHorario.academico,
        BloquesHorarios.numero.is_not(None),
        BloquesHorarios.fecha_eliminacion.is_(None),
      )
    ).all()
    if b.numero is not None
  }

  docentes_por_cedula: dict[str, Docentes] = {
    normalizar_cedula(d.cedula): d
    for d in session.exec(
      select(Docentes).where(Docentes.fecha_eliminacion.is_(None))
    ).all()
  }

  secciones_por_clave: dict[tuple[int, str, int], Secciones] = {}
  for sec in session.exec(
    select(Secciones).where(Secciones.fecha_eliminacion.is_(None))
  ).all():
    grado_sec = next(
      (g for g in grados_por_numero.values() if g.id == sec.id_grado),
      None,
    )
    if grado_sec is not None:
      secciones_por_clave[
        (grado_sec.numero, sec.letra.strip().upper(), sec.periodo_lectivo)
      ] = sec

  if not grados_por_numero or not bloques_por_numero:
    raise RuntimeError(
      "Faltan grados o bloques horarios base. Ejecuta inicializar_base_datos() primero."
    )

  contadores = {
    "asignaturas_creadas": 0,
    "asignaturas_existentes": 0,
    "vinculos_creados": 0,
    "vinculos_existentes": 0,
    "horarios_creados": 0,
    "horarios_actualizados": 0,
    "horarios_existentes": 0,
  }

  asignaturas_index: dict[tuple[int, str, int], Asignaturas] = {}
  for item in datos.get("asignaturas", []):
    grado_num = int(item["grado_numero"])
    periodo = int(item["periodo_lectivo"])
    nombre = item["nombre"].strip()

    grado = grados_por_numero.get(grado_num)
    if grado is None or grado.id is None:
      raise ValueError(f"Grado {grado_num} no encontrado en la base de datos.")
    if grado.nivel != NivelEducativo.liceo:
      raise ValueError(
        f"El grado {grado_num} ({grado.nombre}) no pertenece al nivel LICEO."
      )

    existente = session.exec(
      select(Asignaturas).where(
        Asignaturas.id_grado == grado.id,
        Asignaturas.nombre == nombre,
        Asignaturas.periodo_lectivo == periodo,
        Asignaturas.fecha_eliminacion.is_(None),
      )
    ).first()

    if existente is not None:
      asignaturas_index[(grado_num, nombre, periodo)] = existente
      contadores["asignaturas_existentes"] += 1
      continue

    nueva = Asignaturas(
      id_grado=grado.id,
      periodo_lectivo=periodo,
      nombre=nombre,
    )
    session.add(nueva)
    session.flush()
    asignaturas_index[(grado_num, nombre, periodo)] = nueva
    contadores["asignaturas_creadas"] += 1

  vinculos_validos: set[tuple[int, int]] = set()
  for item in datos.get("asignaturas_docentes", []):
    grado_num = int(item["grado_numero"])
    periodo = int(item["periodo_lectivo"])
    nombre_asig = item["asignatura"].strip()
    cedula_raw = item["docente_cedula"].strip().upper()
    cedula_num = normalizar_cedula(cedula_raw)

    asignatura = asignaturas_index.get((grado_num, nombre_asig, periodo))
    if asignatura is None or asignatura.id is None:
      raise ValueError(
        f"Asignatura '{nombre_asig}' (grado {grado_num}, período {periodo}) no encontrada."
      )

    docente = docentes_por_cedula.get(cedula_num)
    if docente is None or docente.id is None:
      raise ValueError(
        f"Docente con cédula '{cedula_raw}' ({item.get('docente_nombre', '')}) no encontrado en la base de datos."
      )
    if docente.nivel != NivelEducativo.liceo:
      raise ValueError(f"El docente '{cedula_raw}' no pertenece al nivel LICEO.")

    vinculos_validos.add((asignatura.id, docente.id))

    existente = session.exec(
      select(AsignaturasDocentes).where(
        AsignaturasDocentes.id_asignatura == asignatura.id,
        AsignaturasDocentes.id_docente == docente.id,
        AsignaturasDocentes.fecha_eliminacion.is_(None),
      )
    ).first()

    if existente is not None:
      contadores["vinculos_existentes"] += 1
      continue

    session.add(
      AsignaturasDocentes(
        id_asignatura=asignatura.id,
        id_docente=docente.id,
      )
    )
    session.flush()
    contadores["vinculos_creados"] += 1

  for item in datos.get("horarios", []):
    grado_num = int(item["grado_numero"])
    letra = item["seccion_letra"].strip().upper()
    periodo = int(item["periodo_lectivo"])
    dia_semana = int(item["dia_semana"])
    bloque_num = int(item["bloque_numero"])
    nombre_asig = item["asignatura"].strip()
    cedula_raw = item["docente_cedula"].strip().upper()
    cedula_num = normalizar_cedula(cedula_raw)

    seccion = secciones_por_clave.get((grado_num, letra, periodo))
    if seccion is None or seccion.id is None:
      raise ValueError(f"Sección '{grado_num} - {letra}' (período {periodo}) no encontrada.")

    bloque = bloques_por_numero.get(bloque_num)
    if bloque is None:
      raise ValueError(f"Bloque académico número {bloque_num} no encontrado.")

    asignatura = asignaturas_index.get((grado_num, nombre_asig, periodo))
    if asignatura is None or asignatura.id is None:
      raise ValueError(
        f"Asignatura '{nombre_asig}' (grado {grado_num}, período {periodo}) no encontrada."
      )

    docente = docentes_por_cedula.get(cedula_num)
    if docente is None or docente.id is None:
      raise ValueError(f"Docente '{cedula_raw}' no encontrado.")

    if (asignatura.id, docente.id) not in vinculos_validos:
      raise ValueError(
        f"El docente '{cedula_raw}' no está vinculado a '{nombre_asig}' en grado {grado_num}."
      )

    existente = session.exec(
      select(Horarios).where(
        Horarios.id_seccion == seccion.id,
        Horarios.id_bloque == bloque.id,
        Horarios.periodo_lectivo == periodo,
        Horarios.dia_semana == dia_semana,
        Horarios.fecha_eliminacion.is_(None),
      )
    ).first()

    if existente is not None:
      if actualizar_existentes and (
        existente.id_asignatura != asignatura.id or existente.id_docente != docente.id
      ):
        existente.id_asignatura = asignatura.id
        existente.id_docente = docente.id
        existente.fecha_actualizacion = ahora_caracas()
        session.add(existente)
        contadores["horarios_actualizados"] += 1
      else:
        contadores["horarios_existentes"] += 1
      continue

    session.add(
      Horarios(
        id_seccion=seccion.id,
        id_bloque=bloque.id,
        id_asignatura=asignatura.id,
        id_docente=docente.id,
        periodo_lectivo=periodo,
        dia_semana=dia_semana,
      )
    )
    contadores["horarios_creados"] += 1

  session.commit()
  return contadores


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
      Docentes.nivel == NivelEducativo.liceo,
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
        Grados.nivel == NivelEducativo.liceo,
      )
    ).first()

    if titular_liceo is not None:
      contadores["omitidos_por_titularidad_liceo"] += 1
      continue
    if vinculos is not None or horarios is not None:
      continue

    docente.nivel = NivelEducativo.escuela
    contadores["reclasificados"] += 1

  session.commit()
  return contadores


def cargar_datos_produccion(
  session: Session,
  ruta_sql: Path = RUTA_SQL,
  ruta_json: Path = RUTA_JSON,
  actualizar_horarios: bool = True,
) -> dict:
  """Ejecuta la carga completa sin los usuarios de prueba."""
  faltantes = [str(r) for r in (ruta_sql, ruta_json) if not r.is_file()]
  if faltantes:
    raise FileNotFoundError("Faltan datos locales de nóminas: " + ", ".join(faltantes))

  grados, bloques, articulos = sembrar_datos(session)
  inserciones = ejecutar_seed(session, ruta_sql)
  horarios = sembrar_horarios_desde_json(
    session, json.loads(ruta_json.read_text(encoding="utf-8")), actualizar_horarios
  )
  docentes = reclasificar_docentes_sin_materias(session)

  return {
    "catalogo": {
      "grados_nuevos": grados,
      "bloques_nuevos": bloques,
      "articulos_nuevos": articulos,
    },
    "sql_inserciones": inserciones,
    "horarios": horarios,
    "docentes": docentes,
    "usuarios": {"creados": 0, "existentes": 0, "omitidos": True},
  }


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
