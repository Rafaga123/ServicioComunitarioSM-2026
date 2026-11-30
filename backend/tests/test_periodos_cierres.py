"""Periodos por nivel, cierres independientes y ausencia de PDFs en el cierre."""

import pytest
from sqlmodel import select

from app.models.db import DocumentosGenerados, Estudiantes, Grados, PeriodosLectivos, Secciones
from app.models.enums import NivelEducativo


def test_periodos_son_por_nivel_y_unicos(cliente, auth, sesion):
  respuesta = cliente.post(
    "/api/gestion/periodos",
    json={"anio": 2027, "nivel": "ESCUELA", "activo": True},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 201, respuesta.text
  assert respuesta.json()["nivel"] == "ESCUELA"

  duplicado = cliente.post(
    "/api/gestion/periodos",
    json={"anio": 2027, "nivel": "ESCUELA", "activo": False},
    headers=auth("admin"),
  )
  assert duplicado.status_code == 400

  otro_nivel = cliente.post(
    "/api/gestion/periodos",
    json={"anio": 2027, "nivel": "LICEO", "activo": False},
    headers=auth("admin"),
  )
  assert otro_nivel.status_code == 201

  escuela = cliente.get(
    "/api/gestion/periodos?nivel=ESCUELA", headers=auth("admin")
  ).json()
  liceo = cliente.get(
    "/api/gestion/periodos?nivel=LICEO", headers=auth("admin")
  ).json()
  assert [p["anio"] for p in escuela] == [2027, 2026]
  assert [p["anio"] for p in liceo] == [2027, 2026]

  activo_escuela = cliente.get(
    "/api/gestion/periodos/activo", headers=auth("acad_escuela")
  ).json()
  assert activo_escuela["anio"] == 2027
  assert activo_escuela["nivel"] == "ESCUELA"
  # Activar 2027 no debe desactivar el periodo activo del otro nivel.
  sesion.expire_all()  # el TestClient confirmó los cambios en otra sesión.
  periodos_2026 = sesion.exec(
    select(PeriodosLectivos).where(PeriodosLectivos.anio == 2026)
  ).all()
  assert {p.nivel: p.activo for p in periodos_2026} == {
    NivelEducativo.escuela: False,
    NivelEducativo.liceo: True,
  }


def test_cierre_de_escuela_cruza_a_liceo_y_no_genera_pdfs(cliente, auth, sesion, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["nivel"] == "ESCUELA"
  assert resultado["periodo_cerrado"] == 2026
  assert resultado["periodo_activado"] == 2027
  assert resultado["documentos_generados"] == 0
  assert resultado["estudiantes_promovidos"] == 2
  assert resultado["estudiantes_que_entran_desde_otro_nivel"] == 1
  assert resultado["egresados"] == 0
  assert resultado["secciones_creadas"] >= 2

  sesion.expire_all()  # el TestClient confirmó el cierre en otra sesión.
  egreso = sesion.get(Estudiantes, datos.estudiantes["escuela_6a"].id)
  seccion = sesion.get(Secciones, egreso.id_seccion)
  grado = sesion.get(Grados, seccion.id_grado)
  assert seccion.periodo_lectivo == 2027
  assert grado.nivel == NivelEducativo.liceo

  periodos = sesion.exec(select(PeriodosLectivos)).all()
  estados = {(p.nivel.value, p.anio): (p.activo, p.cerrado) for p in periodos}
  assert estados[("ESCUELA", 2026)] == (False, True)
  assert estados[("ESCUELA", 2027)] == (True, False)
  # El otro nivel sigue abierto: el cierre no es global.
  assert estados[("LICEO", 2026)] == (True, False)
  assert estados[("LICEO", 2027)] == (False, False)
  assert sesion.exec(select(DocumentosGenerados)).all() == []

  repetido = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert repetido.status_code == 400


def test_cierre_de_liceo_marca_egreso(cliente, auth, sesion, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["nivel"] == "LICEO"
  assert resultado["documentos_generados"] == 0
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["egresados"] == 1
  sesion.expire_all()
  assert sesion.get(Estudiantes, datos.estudiantes["liceo_11a"].id).fecha_egreso

  promovido = sesion.get(Estudiantes, datos.estudiantes["liceo_7a"].id)
  seccion = sesion.get(Secciones, promovido.id_seccion)
  assert seccion.periodo_lectivo == 2027


@pytest.mark.parametrize(
  ("alias", "ruta"),
  [
    ("acad_liceo", "/api/gestion/cerrar-anio/escuela"),
    ("acad_escuela", "/api/gestion/cerrar-anio/liceo"),
    ("cond_escuela", "/api/gestion/cerrar-anio/escuela"),
    ("sec_escuela", "/api/gestion/cerrar-anio/escuela"),
  ],
)
def test_cierre_de_nivel_ajeno_o_sin_permiso_devuelve_403(
  cliente, auth, alias, ruta
):
  respuesta = cliente.post(
    ruta, json={"periodo_actual": 2026}, headers=auth(alias)
  )
  assert respuesta.status_code == 403


def test_la_ruta_vieja_de_cierre_ya_no_existe(cliente, auth):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 404


def test_resumen_expone_el_periodo_lectivo(cliente, auth):
  respuesta = cliente.get("/api/gestion/resumen", headers=auth("acad_escuela"))
  assert respuesta.status_code == 200
  assert respuesta.json()["periodo_lectivo"] == 2026
  assert respuesta.json()["nivel"] == "ESCUELA"
