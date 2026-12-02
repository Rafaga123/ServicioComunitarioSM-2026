"""Pruebas del vaciado de tablas que usa `cargar_datos_prueba`."""

import sys

import pytest
from sqlalchemy import func
from sqlmodel import Session, SQLModel, select

from app.models.db import Grados
from scripts import cargar_datos_prueba as cargador
from tests import soporte


def test_limpiar_tablas_vacia_todas_las_tablas():
  motor = soporte.motor_sqlite()
  try:
    with Session(motor) as sesion:
      assert sesion.exec(select(Grados)).first() is not None

      tablas = cargador.limpiar_tablas(sesion)

      assert tablas == len(SQLModel.metadata.sorted_tables)
      for tabla in SQLModel.metadata.sorted_tables:
        cantidad = sesion.execute(
          select(func.count()).select_from(tabla)
        ).scalar_one()
        assert cantidad == 0
  finally:
    motor.dispose()


def test_limpiar_se_ejecuta_antes_de_cargar(monkeypatch, tmp_path):
  motor = soporte.motor_sqlite()
  sql = tmp_path / "seed.sql"
  json = tmp_path / "horarios.json"
  sql.write_text("", encoding="utf-8")
  json.write_text("{}", encoding="utf-8")

  llamadas = []

  def cargar_falso(
    sesion,
    ruta_sql,
    ruta_json,
    clave,
    actualizar_horarios,
    incluir_usuarios_prueba,
  ):
    llamadas.append(
      {
        "sesion": sesion,
        "ruta_sql": ruta_sql,
        "ruta_json": ruta_json,
        "incluir_usuarios_prueba": incluir_usuarios_prueba,
      }
    )
    return {
      "catalogo": {
        "grados_nuevos": 0,
        "bloques_nuevos": 0,
        "articulos_nuevos": 0,
      },
      "sql_inserciones": 0,
      "horarios": {
        "asignaturas_creadas": 0,
        "vinculos_creados": 0,
        "horarios_creados": 0,
        "horarios_actualizados": 0,
        "horarios_existentes": 0,
      },
      "docentes": {
        "reclasificados": 0,
        "omitidos_por_titularidad_liceo": 0,
      },
      "usuarios": {"creados": 0, "existentes": 0},
    }

  monkeypatch.setattr(cargador, "engine", motor)
  monkeypatch.setattr(cargador, "create_db_tables", lambda: None)
  monkeypatch.setattr(cargador, "cargar_datos_prueba", cargar_falso)
  monkeypatch.setattr(
    sys,
    "argv",
    [
      "cargar_datos_prueba.py",
      "--limpiar",
      "--si",
      "--sql",
      str(sql),
      "--json",
      str(json),
    ],
  )

  try:
    cargador.main()

    assert len(llamadas) == 1
    assert llamadas[0]["ruta_sql"] == sql
    assert llamadas[0]["ruta_json"] == json
    assert llamadas[0]["incluir_usuarios_prueba"] is True
    with Session(motor) as sesion:
      assert sesion.exec(select(Grados)).first() is None
  finally:
    motor.dispose()


def test_limpiar_no_borra_si_faltan_los_archivos(monkeypatch, tmp_path):
  motor = soporte.motor_sqlite()
  monkeypatch.setattr(cargador, "engine", motor)
  monkeypatch.setattr(
    sys,
    "argv",
    [
      "cargar_datos_prueba.py",
      "--limpiar",
      "--si",
      "--sql",
      str(tmp_path / "no-existe.sql"),
      "--json",
      str(tmp_path / "no-existe.json"),
    ],
  )

  try:
    with pytest.raises(SystemExit):
      cargador.main()

    with Session(motor) as sesion:
      assert sesion.exec(select(Grados)).first() is not None
  finally:
    motor.dispose()
