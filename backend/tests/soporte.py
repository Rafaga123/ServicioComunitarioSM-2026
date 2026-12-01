"""Utilidades compartidas por las pruebas de la API.

Las pruebas locales usan SQLite en memoria con el mismo esquema y la misma
semilla que la aplicación. Las de integración pueden reutilizar estas
funciones con un PostgreSQL desechable indicado en `TEST_DATABASE_URL`.
"""

import sqlite3
from datetime import datetime
from types import SimpleNamespace

from sqlalchemy import event, inspect
from sqlmodel import SQLModel, Session, create_engine, select

from app.core.migraciones import aplicar_migraciones
from app.core.semilla import sembrar_datos
from app.models import db  # noqa: F401  # registra los modelos en SQLModel.
from app.models.db import Estudiantes, Grados, PeriodosLectivos, Secciones, Usuarios
from app.models.enums import (
  EspecialidadCoordinador,
  NivelEducativo,
  RolesUsuario,
)
from app.utils.security import crear_token_acceso

ANIO_PRUEBA = 2026
CLAVE_PRUEBA = "clave-de-prueba-123"


def registrar_unaccent_sqlite(dbapi_conexion, _registro) -> None:
  """Registra `unaccent` para que los buscadores funcionen en SQLite."""
  if isinstance(dbapi_conexion, sqlite3.Connection):
    dbapi_conexion.create_function(
      "unaccent", 1, lambda valor: valor if valor is not None else ""
    )


def motor_sqlite():
  """Crea un motor SQLite en memoria con el esquema y la semilla listos."""
  from sqlalchemy.pool import StaticPool

  motor = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
  )
  event.listen(motor, "connect", registrar_unaccent_sqlite)
  preparar_esquema(motor)
  return motor


def limpiar_tablas(motor) -> None:
  """Borra las filas de todas las tablas conocidas, de hijas a padres."""
  with Session(motor) as sesion:
    for tabla in reversed(SQLModel.metadata.sorted_tables):
      if inspect(motor).has_table(tabla.name):
        sesion.execute(tabla.delete())
    sesion.commit()


def preparar_esquema(motor, *, limpiar: bool = False, sembrar: bool = True) -> None:
  """Crea tablas, aplica migraciones idempotentes y carga la semilla."""
  if limpiar:
    limpiar_tablas(motor)
  SQLModel.metadata.create_all(motor)
  aplicar_migraciones(motor)
  if sembrar:
    with Session(motor) as sesion:
      sembrar_datos(sesion)


def crear_usuarios(sesion: Session) -> dict[str, Usuarios]:
  """Crea una cuenta por cada combinación de rol, nivel y especialidad."""
  cuentas = (
    ("admin", RolesUsuario.administrador, None, None),
    (
      "acad_escuela",
      RolesUsuario.coordinador,
      NivelEducativo.escuela,
      EspecialidadCoordinador.academico,
    ),
    (
      "acad_liceo",
      RolesUsuario.coordinador,
      NivelEducativo.liceo,
      EspecialidadCoordinador.academico,
    ),
    (
      "cond_escuela",
      RolesUsuario.coordinador,
      NivelEducativo.escuela,
      EspecialidadCoordinador.conductual,
    ),
    (
      "cond_liceo",
      RolesUsuario.coordinador,
      NivelEducativo.liceo,
      EspecialidadCoordinador.conductual,
    ),
    ("sec_escuela", RolesUsuario.secretaria, NivelEducativo.escuela, None),
    ("sec_liceo", RolesUsuario.secretaria, NivelEducativo.liceo, None),
  )
  usuarios: dict[str, Usuarios] = {}
  for nombre, rol, nivel, especialidad in cuentas:
    usuario = Usuarios(
      nombre=nombre,
      clave=CLAVE_PRUEBA,
      rol=rol,
      nivel=nivel,
      especialidad=especialidad,
    )
    sesion.add(usuario)
    usuarios[nombre] = usuario
  sesion.commit()
  for usuario in usuarios.values():
    sesion.refresh(usuario)
  return usuarios


def token_para(usuario: Usuarios) -> str:
  """Emite un JWT válido sin pasar por el límite anti fuerza bruta."""
  return crear_token_acceso(
    {
      "sub": str(usuario.id),
      "rol": usuario.rol.value,
      "nivel": usuario.nivel.value if usuario.nivel else None,
      "esp": usuario.especialidad.value if usuario.especialidad else None,
    },
    usuario.version_tokens,
  )


def cabecera(usuario: Usuarios) -> dict[str, str]:
  """Devuelve el header Bearer de una cuenta de prueba."""
  return {"Authorization": f"Bearer {token_para(usuario)}"}


def crear_estudiante(
  sesion: Session, seccion: Secciones, cedula: str, nombre: str
) -> Estudiantes:
  """Inscribe un estudiante activo en la sección indicada."""
  estudiante = Estudiantes(
    id_seccion=seccion.id,
    cedula_estudiantil=cedula,
    primer_nombre=nombre,
    primer_apellido="Prueba",
    fecha_nacimiento=datetime(2011, 5, 20),
  )
  sesion.add(estudiante)
  sesion.flush()
  return estudiante


def crear_datos_academicos(sesion: Session) -> SimpleNamespace:
  """Crea periodos, secciones y estudiantes mínimos para los endpoints."""
  grados = {grado.numero: grado for grado in sesion.exec(select(Grados)).all()}

  periodos = {}
  for nivel in (NivelEducativo.escuela, NivelEducativo.liceo):
    periodo = PeriodosLectivos(anio=ANIO_PRUEBA, nivel=nivel, activo=True)
    sesion.add(periodo)
    periodos[nivel.value] = periodo
  sesion.flush()

  secciones = {}
  combinaciones = (
    ("escuela_5a", 5, "A"),
    ("escuela_6a", 6, "A"),
    ("liceo_7a", 7, "A"),
    ("liceo_11a", 11, "A"),
  )
  for clave, numero, letra in combinaciones:
    seccion = Secciones(
      id_grado=grados[numero].id,
      letra=letra,
      periodo_lectivo=ANIO_PRUEBA,
    )
    sesion.add(seccion)
    sesion.flush()
    secciones[clave] = seccion

  estudiantes = {
    "escuela_5a": crear_estudiante(
      sesion, secciones["escuela_5a"], "V-1001", "Escuela"
    ),
    "escuela_6a": crear_estudiante(sesion, secciones["escuela_6a"], "V-1002", "Sexto"),
    "liceo_7a": crear_estudiante(sesion, secciones["liceo_7a"], "V-1003", "Primero"),
    "liceo_11a": crear_estudiante(sesion, secciones["liceo_11a"], "V-1004", "Quinto"),
  }
  sesion.commit()
  for objeto in (*periodos.values(), *secciones.values(), *estudiantes.values()):
    sesion.refresh(objeto)

  return SimpleNamespace(
    anio=ANIO_PRUEBA,
    grados=grados,
    periodos=periodos,
    secciones=secciones,
    estudiantes=estudiantes,
  )


def sql_url_es_prueba(url: str) -> bool:
  """Evita apuntar las pruebas destructivas a una base de datos real."""
  nombre = url.rsplit("/", 1)[-1].split("?", 1)[0].lower()
  return "test" in nombre
