"""Genera los .sql (con INSERT) y el JSON de las nóminas del colegio.

El generador completo vive en `scripts/excel.py`; este archivo es el punto de
entrada recomendado porque además adapta la salida al esquema actual:

- deja las cédulas solo con dígitos (sin prefijo `V-`/`E-`);
- agrega los `periodos_lectivos` activos por nivel que usa la aplicación;
- permite marcar egresados de prueba con `--egresados`.

Uso (desde backend/, con el entorno virtual activo):

    python scripts/generar_sql.py todo --carpeta scripts/nominas
    python scripts/generar_sql.py todo --carpeta scripts/nominas --salida scripts/nominas
    python scripts/generar_sql.py docentes --carpeta scripts/nominas

La carpeta de origen debe contener los PDF de docentes/primaria y los .xls del
liceo, normalmente organizados en `PDFs/` y `Excels/` dentro de `nominas/`.
También puede indicarse con la variable de entorno NOMINAS_CARPETA.

Si `--salida` es la misma carpeta de origen, los archivos se escriben ahí sin
que el lector confunda la salida con una nómina de entrada.

Correcciones de nombres: el PDF trae "APELLIDOS NOMBRES" sin separador y los
nombres de 3 palabras son ambiguos. El script los lista como "REVISAR"; se
corrigen con `correcciones_docentes.csv` o `correcciones_estudiantes.csv` en la
carpeta de nóminas.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
  sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
  from scripts import excel as generador
except ImportError:  # ejecutado directamente como `python scripts/generar_sql.py`
  import excel as generador

CARPETA_SALIDA = "sql"
PASOS = ("todo", "docentes", "secciones", "representantes", "estudiantes")
NIVELES = ("escuela", "liceo")


# ---------------------------------------------------------------------------
# Adaptaciones al esquema actual
# ---------------------------------------------------------------------------
def sin_prefijo_cedula(cedula: str) -> str:
  """'V-1927' / 'E-1927' -> '1927'; deja intacto un valor sin dígitos."""
  return generador.solo_digitos(cedula) or cedula


def adaptar_cedulas(docentes, estudiantes):
  """El CRUD y los horarios guardan cédulas sin prefijo."""
  return (
    [replace(d, cedula=sin_prefijo_cedula(d.cedula)) for d in docentes],
    [
      replace(e, cedula_estudiantil=sin_prefijo_cedula(e.cedula_estudiantil))
      for e in estudiantes
    ],
  )


def sql_periodos(anios: list[int]) -> str:
  """Inserta un periodo activo por nivel para cada año usado por las secciones."""
  lineas = [
    "-- Un periodo activo por nivel (el esquema tiene índice único en anio+nivel).",
  ]
  for anio in sorted(set(anios)):
    for nivel in NIVELES:
      lineas.append(
        "INSERT INTO periodos_lectivos "
        "(anio, nivel, activo, cerrado, fecha_creacion, fecha_actualizacion)\n"
        f"SELECT {anio}, {generador.sql_texto(nivel)}, TRUE, FALSE, "
        "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP\n"
        "WHERE NOT EXISTS (\n"
        "  SELECT 1 FROM periodos_lectivos\n"
        f"  WHERE anio = {anio} AND nivel = {generador.sql_texto(nivel)} "
        "AND fecha_eliminacion IS NULL\n"
        ");\n"
      )
  return "\n".join(lineas)


def sql_egresados(cedulas: list[str], fecha: str) -> str:
  """Marca los egresados de prueba después de insertar a los estudiantes."""
  if not cedulas:
    return ""
  valores = ", ".join(generador.sql_texto(c) for c in cedulas)
  return (
    "-- Egresados de prueba (fecha_egreso).\n"
    "UPDATE estudiantes\n"
    f"SET fecha_egreso = TIMESTAMP {generador.sql_texto(fecha)}, "
    "fecha_actualizacion = CURRENT_TIMESTAMP\n"
    f"WHERE cedula_estudiantil IN ({valores}) "
    "AND fecha_eliminacion IS NULL AND fecha_egreso IS NULL;\n"
  )


def encabezado(titulo: str, total: int) -> list[str]:
  return [
    f"-- {titulo} (generado por scripts/generar_sql.py)",
    (
      f"-- Generado el {datetime.now(UTC).astimezone():%d-%m-%Y %H:%M} | "
      f"{total} registros"
    ),
    "-- Script idempotente: puede re-ejecutarse sin duplicar registros activos.",
    "-- Adaptado al esquema actual: cédulas sin prefijo y periodos activos por nivel.",
    "",
    "SET client_encoding = 'UTF8';",
    "BEGIN;",
    "",
  ]


def cerrar(lineas: list[str]) -> str:
  lineas.append("COMMIT;")
  return "\n".join(lineas) + "\n"


# ---------------------------------------------------------------------------
# Archivos SQL
# ---------------------------------------------------------------------------
def sql_docentes(docentes) -> str:
  lineas = encabezado("01. Docentes (sin dependencias)", len(docentes))
  lineas.append(generador.sql_docentes(docentes, envolver_tx=False))
  return cerrar(lineas)


def sql_secciones(secciones) -> str:
  lineas = encabezado(
    "02. Grados (catálogo base) y Secciones (depende de grados.id)",
    len(secciones),
  )
  lineas.append(sql_periodos([s.periodo_lectivo for s in secciones]))
  lineas.append("")
  lineas.append(generador.sql_grados_y_secciones(secciones, envolver_tx=False))
  return cerrar(lineas)


def sql_representantes(representantes) -> str:
  lineas = encabezado("03. Representantes (sin dependencias)", len(representantes))
  lineas.append(generador.sql_representantes(representantes, envolver_tx=False))
  return cerrar(lineas)


def sql_estudiantes(
  estudiantes, representantes, egresados: list[str], fecha_egreso: str
) -> str:
  lineas = encabezado(
    "04. Estudiantes (depende de secciones.id y representantes.id)",
    len(estudiantes),
  )
  lineas.append(
    generador.sql_estudiantes(estudiantes, representantes, envolver_tx=False)
  )
  lineas.append(sql_egresados(egresados, fecha_egreso))
  return cerrar(lineas)


def sql_maestro(
  docentes,
  secciones,
  representantes,
  estudiantes,
  egresados: list[str],
  fecha_egreso: str,
) -> str:
  total = len(docentes) + len(secciones) + len(representantes) + len(estudiantes)
  partes = encabezado("00. Seed completo en orden de dependencias FK", total)
  partes.append(sql_periodos([s.periodo_lectivo for s in secciones]))
  partes.append("")
  partes.append("-- === 1. DOCENTES ===")
  partes.append(generador.sql_docentes(docentes, envolver_tx=False))
  partes.append("-- === 2. GRADOS Y SECCIONES ===")
  partes.append(generador.sql_grados_y_secciones(secciones, envolver_tx=False))
  partes.append("-- === 3. REPRESENTANTES ===")
  partes.append(generador.sql_representantes(representantes, envolver_tx=False))
  partes.append("-- === 4. ESTUDIANTES ===")
  partes.append(
    generador.sql_estudiantes(estudiantes, representantes, envolver_tx=False)
  )
  partes.append(sql_egresados(egresados, fecha_egreso))
  return cerrar(partes)


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main() -> None:
  now = datetime.now(UTC).astimezone()
  periodo_actual = now.year if now.month >= 8 else now.year - 1

  ap = argparse.ArgumentParser(
    description=(
      "Genera .sql y .json a partir de las nóminas, adaptados al esquema actual."
    )
  )
  ap.add_argument(
    "paso",
    choices=PASOS,
    default="todo",
    nargs="?",
    help="Qué entidad generar (por defecto: todo)",
  )
  ap.add_argument(
    "--carpeta",
    default=os.environ.get("NOMINAS_CARPETA"),
    help="Carpeta con los PDF/.xls. También vale NOMINAS_CARPETA.",
  )
  ap.add_argument(
    "--salida",
    help=f"Carpeta de salida (por defecto <carpeta>/{CARPETA_SALIDA})",
  )
  ap.add_argument(
    "--formato",
    choices=["sql", "json", "ambos"],
    default="ambos",
    help="Formato de salida (por defecto: ambos)",
  )
  ap.add_argument(
    "--nivel-docentes",
    choices=NIVELES,
    default="liceo",
    help="Nivel por defecto para docentes cuando el PDF no lo indica.",
  )
  ap.add_argument(
    "--periodo",
    type=int,
    default=None,
    help="Fuerza el periodo lectivo (ej. 2026). Si se omite, se detecta.",
  )
  ap.add_argument(
    "--sin-placeholder-pdf",
    action="store_true",
    help="No crear representantes placeholder para los PDF de primaria.",
  )
  ap.add_argument(
    "--egresados",
    default="",
    help="Cédulas separadas por coma para marcar con fecha_egreso de prueba.",
  )
  ap.add_argument(
    "--fecha-egreso",
    default="2026-07-15 00:00:00",
    help="Fecha que se asigna a los egresados de --egresados.",
  )
  args = ap.parse_args()

  if args.periodo is not None and args.periodo < 2000:
    sys.exit("El --periodo debe ser mayor o igual a 2000 (ej. 2026).")

  if not args.carpeta:
    sys.exit(
      "Indica la carpeta de nóminas con --carpeta o con la variable NOMINAS_CARPETA"
    )
  carpeta = Path(args.carpeta).expanduser().resolve()
  if not carpeta.is_dir():
    sys.exit(f"No existe la carpeta: {carpeta}")

  salida = (
    Path(args.salida).expanduser().resolve()
    if args.salida
    else carpeta / CARPETA_SALIDA
  )
  salida.mkdir(parents=True, exist_ok=True)

  # Si la salida es la misma carpeta (o un ancestro), el lector la confundiría
  # con una carpeta de nóminas y omitiría todos los archivos de entrada.
  salida_escaneo = salida
  if salida == carpeta or salida in carpeta.parents:
    salida_escaneo = carpeta / "__salida_no_es_nomina__"

  periodo_base = args.periodo if args.periodo is not None else periodo_actual
  forzar_periodo = args.periodo is not None

  print(f"Leyendo nóminas desde: {carpeta}")
  docentes, rev_doc, av_doc = generador.extraer_docentes(
    carpeta, salida_escaneo, nivel_defecto=args.nivel_docentes
  )
  secciones, representantes, estudiantes, rev_acad, av_acad = (
    generador.extraer_academico(
      carpeta,
      salida_escaneo,
      periodo_defecto=periodo_base,
      forzar_periodo=forzar_periodo,
      incluir_placeholder_pdf=not args.sin_placeholder_pdf,
    )
  )

  docentes, estudiantes = adaptar_cedulas(docentes, estudiantes)
  egresados = [sin_prefijo_cedula(c) for c in args.egresados.split(",") if c.strip()]

  if args.formato in ("sql", "ambos"):
    if args.paso in ("todo", "docentes"):
      (salida / "01_docentes.sql").write_text(sql_docentes(docentes), encoding="utf-8")
    if args.paso in ("todo", "secciones"):
      (salida / "02_grados_y_secciones.sql").write_text(
        sql_secciones(secciones), encoding="utf-8"
      )
    if args.paso in ("todo", "representantes"):
      (salida / "03_representantes.sql").write_text(
        sql_representantes(representantes), encoding="utf-8"
      )
    if args.paso in ("todo", "estudiantes"):
      (salida / "04_estudiantes.sql").write_text(
        sql_estudiantes(estudiantes, representantes, egresados, args.fecha_egreso),
        encoding="utf-8",
      )
    if args.paso == "todo":
      (salida / "00_todo_seed.sql").write_text(
        sql_maestro(
          docentes,
          secciones,
          representantes,
          estudiantes,
          egresados,
          args.fecha_egreso,
        ),
        encoding="utf-8",
      )

  if args.formato in ("json", "ambos"):
    (salida / "seed_data.json").write_text(
      generador.construir_json(docentes, secciones, representantes, estudiantes),
      encoding="utf-8",
    )

  print(
    f"\nListo -> {salida}\n"
    f"  Docentes: {len(docentes)} | Secciones: {len(secciones)} | "
    f"Representantes: {len(representantes)} | Estudiantes: {len(estudiantes)}"
  )

  por_revisar = rev_doc + rev_acad
  if por_revisar:
    print(f"\n=== REVISAR ({len(por_revisar)}): nombres ambiguos ===")
    for linea in por_revisar:
      print("  ", linea)
    print(
      f"  Corrige docentes en {carpeta / generador.CORRECCIONES_DOCENTES} "
      f"y estudiantes en {carpeta / generador.CORRECCIONES_ESTUDIANTES}."
    )

  avisos = av_doc + av_acad
  if avisos:
    print(f"\n=== AVISOS ({len(avisos)}) ===")
    for aviso in avisos:
      print("  ", aviso)

  if args.formato in ("sql", "ambos"):
    destinos = {
      "todo": "00_todo_seed.sql",
      "docentes": "01_docentes.sql",
      "secciones": "02_grados_y_secciones.sql",
      "representantes": "03_representantes.sql",
      "estudiantes": "04_estudiantes.sql",
    }
    destino = salida / destinos[args.paso]
    print(
      f'\nPara poblar PostgreSQL:\n  psql -U postgres -d <nombre_bd> -f "{destino}"'
    )


if __name__ == "__main__":
  main()
