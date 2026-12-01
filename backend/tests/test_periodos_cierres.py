"""Periodos por nivel, cierres independientes y ausencia de PDFs en el cierre."""

import pytest
from sqlmodel import select

from app.models.db import (
  Auditorias,
  DocumentosGenerados,
  Estudiantes,
  Grados,
  PeriodosLectivos,
  Secciones,
)
from app.models.enums import NivelEducativo
from tests import soporte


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
  liceo = cliente.get("/api/gestion/periodos?nivel=LICEO", headers=auth("admin")).json()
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


def test_cierre_sin_repitientes_no_crea_secciones_de_mismo_grado(
  cliente, auth, datos, sesion
):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 0
  assert resultado["secciones_creadas"] == 1

  sesion.expire_all()
  secciones = sesion.exec(
    select(Secciones)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(Secciones.periodo_lectivo == 2027)
  ).all()
  assert [seccion.grado.numero for seccion in secciones] == [8]


@pytest.mark.parametrize(
  ("alias", "ruta"),
  [
    ("acad_liceo", "/api/gestion/cerrar-anio/escuela"),
    ("acad_escuela", "/api/gestion/cerrar-anio/liceo"),
    ("cond_escuela", "/api/gestion/cerrar-anio/escuela"),
    ("sec_escuela", "/api/gestion/cerrar-anio/escuela"),
  ],
)
def test_cierre_de_nivel_ajeno_o_sin_permiso_devuelve_403(cliente, auth, alias, ruta):
  respuesta = cliente.post(ruta, json={"periodo_actual": 2026}, headers=auth(alias))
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


def _estudiante_con_grado(sesion, estudiante_id):
  """Devuelve el estudiante, su sección y su grado actuales."""
  estudiante = sesion.get(Estudiantes, estudiante_id)
  seccion = sesion.get(Secciones, estudiante.id_seccion)
  return estudiante, seccion, sesion.get(Grados, seccion.id_grado)


def test_cierre_liceo_retiene_quinto_sin_egresar(cliente, auth, sesion, datos):
  retenido_id = datos.estudiantes["liceo_11a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["secciones_creadas"] == 2
  assert resultado["egresados"] == 0

  sesion.expire_all()
  retenido, seccion, grado = _estudiante_con_grado(sesion, retenido_id)
  assert retenido.fecha_egreso is None
  assert seccion.periodo_lectivo == 2027
  assert grado.numero == 11
  assert grado.nivel == NivelEducativo.liceo


def test_cierre_escuela_retiene_sexto_sin_cruzar(cliente, auth, sesion, datos):
  retenido_id = datos.estudiantes["escuela_6a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["secciones_creadas"] == 1
  assert resultado["estudiantes_que_entran_desde_otro_nivel"] == 0
  assert resultado["egresados"] == 0

  sesion.expire_all()
  retenido, seccion, grado = _estudiante_con_grado(sesion, retenido_id)
  assert retenido.fecha_egreso is None
  assert seccion.periodo_lectivo == 2027
  assert grado.numero == 6
  assert grado.nivel == NivelEducativo.escuela


def test_cierre_retencion_asigna_seccion_unica_disponible_del_grado(
  cliente, auth, sesion, datos
):
  """La retención conserva el grado y asigna la única sección disponible del destino."""
  retenido_id = datos.estudiantes["escuela_5a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  sesion.expire_all()
  retenido, seccion, grado = _estudiante_con_grado(sesion, retenido_id)
  assert retenido.fecha_egreso is None
  assert seccion.periodo_lectivo == 2027
  assert grado.numero == 5
  assert grado.nivel == NivelEducativo.escuela


def test_cierre_retencion_remapea_seccion_cuando_el_destino_no_tiene_la_original(
  cliente, auth, sesion, datos
):
  """La retención se asigna a la sección disponible cuando el destino no tiene la original."""
  retenido_id = datos.estudiantes["liceo_7a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  sesion.expire_all()
  retenido, seccion, grado = _estudiante_con_grado(sesion, retenido_id)
  assert retenido.fecha_egreso is None
  assert seccion.periodo_lectivo == 2027
  assert grado.numero == 7


def test_cierre_escuela_mixto_cuenta_retenidos_y_cruces(cliente, auth, sesion, datos):
  extra = soporte.crear_estudiante(
    sesion, datos.secciones["escuela_6a"], "V-2001", "Extra"
  )
  sesion.commit()
  retenido_id = datos.estudiantes["escuela_6a"].id

  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["estudiantes_promovidos"] == 2
  assert resultado["estudiantes_que_entran_desde_otro_nivel"] == 1
  assert resultado["egresados"] == 0

  sesion.expire_all()
  _, _, grado_extra = _estudiante_con_grado(sesion, extra.id)
  assert grado_extra.numero == 7
  assert grado_extra.nivel == NivelEducativo.liceo
  _, _, grado_retenido = _estudiante_con_grado(sesion, retenido_id)
  assert grado_retenido.numero == 6
  assert grado_retenido.nivel == NivelEducativo.escuela


def test_cierre_liceo_mixto_cuenta_retenidos_y_egresados(cliente, auth, sesion, datos):
  extra = soporte.crear_estudiante(
    sesion, datos.secciones["liceo_11a"], "V-2002", "Extra"
  )
  sesion.commit()
  retenido_id = datos.estudiantes["liceo_11a"].id

  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["egresados"] == 1

  sesion.expire_all()
  retenido, _, grado_retenido = _estudiante_con_grado(sesion, retenido_id)
  assert retenido.fecha_egreso is None
  assert grado_retenido.numero == 11
  extra_db, _, _ = _estudiante_con_grado(sesion, extra.id)
  assert extra_db.fecha_egreso is not None


def test_retenido_inexistente_devuelve_400_sin_cambios(cliente, auth, sesion, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [999999]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 400, respuesta.text
  assert "999999" in respuesta.text
  assert "no existe" in respuesta.text

  sesion.expire_all()
  periodo = sesion.exec(
    select(PeriodosLectivos).where(
      PeriodosLectivos.anio == 2026,
      PeriodosLectivos.nivel == NivelEducativo.liceo,
    )
  ).first()
  assert periodo is not None
  assert periodo.activo is True
  assert periodo.cerrado is False
  assert (
    sesion.exec(select(Secciones).where(Secciones.periodo_lectivo == 2027)).all() == []
  )
  assert (
    sesion.exec(select(PeriodosLectivos).where(PeriodosLectivos.anio == 2027)).all()
    == []
  )


def test_retenido_de_otro_nivel_devuelve_400(cliente, auth, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={
      "periodo_actual": 2026,
      "estudiantes_retenidos": [datos.estudiantes["escuela_6a"].id],
    },
    headers=auth("admin"),
  )
  assert respuesta.status_code == 400, respuesta.text
  assert "no pertenece" in respuesta.text


def test_retenidos_vacios_mantienen_comportamiento(cliente, auth, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": []},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 0
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["egresados"] == 1


def test_retenidos_duplicados_cuentan_una_vez(cliente, auth, sesion, datos):
  retenido_id = datos.estudiantes["liceo_11a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={
      "periodo_actual": 2026,
      "estudiantes_retenidos": [retenido_id, retenido_id],
    },
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["egresados"] == 0

  sesion.expire_all()
  seccion = sesion.exec(
    select(Secciones)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(
      Secciones.periodo_lectivo == 2027,
      Grados.numero == 11,
      Grados.nivel == NivelEducativo.liceo,
    )
  ).first()
  assert seccion is not None
  estudiantes = sesion.exec(
    select(Estudiantes).where(Estudiantes.id_seccion == seccion.id)
  ).all()
  assert [estudiante.id for estudiante in estudiantes] == [retenido_id]


def test_auditoria_incluye_retenidos(cliente, auth, sesion, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={
      "periodo_actual": 2026,
      "estudiantes_retenidos": [datos.estudiantes["liceo_11a"].id],
    },
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text

  sesion.expire_all()
  auditoria = sesion.exec(select(Auditorias).order_by(Auditorias.id.desc())).first()
  assert auditoria is not None
  assert "retenidos: 1" in auditoria.descripcion.lower()
