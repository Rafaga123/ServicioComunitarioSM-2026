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
from app.utils.fechas import ahora_caracas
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


def test_cierre_de_escuela_elimina_egresados_y_no_cruza_a_liceo(cliente, auth, sesion, datos):
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    headers=auth("admin"),
    json={"periodo_actual": 2026},
  )
  assert respuesta.status_code == 200
  resultado = respuesta.json()
  assert resultado["nivel"] == "ESCUELA"
  assert resultado["documentos_generados"] == 0
  assert resultado["periodo_activado"] == 2027
  assert resultado["estudiantes_promovidos"] >= 1
  assert resultado["egresados"] == 1
  assert resultado["estudiantes_que_entran_desde_otro_nivel"] == 0
  assert resultado["estudiantes_retenidos"] == 0

  sesion.expire_all()

  egreso = sesion.get(Estudiantes, datos.estudiantes["escuela_6a"].id)
  assert egreso.fecha_egreso is not None
  assert egreso.fecha_eliminacion is not None

  # No debe crear período ni secciones de Liceo desde Escuela.
  periodos_liceo_2027 = sesion.exec(
    select(PeriodosLectivos).where(
      PeriodosLectivos.anio == 2027,
      PeriodosLectivos.nivel == NivelEducativo.liceo,
    )
  ).all()
  assert periodos_liceo_2027 == []

  estados = _estado_periodos(sesion)
  assert estados[("ESCUELA", 2026)] == (False, True)
  assert estados[("ESCUELA", 2027)] == (True, False)

  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    headers=auth("admin"),
    json={"periodo_actual": 2026},
  )
  assert respuesta.status_code == 409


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


def test_cierre_escuela_mixto_cuenta_retenidos_y_egresados(cliente, auth, sesion, datos):
  extra = _nuevo_estudiante(
    sesion, datos.secciones["escuela_6a"], "V-2001", "Extra"
  )

  retenido_id = datos.estudiantes["escuela_6a"].id
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    headers=auth("admin"),
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido_id]},
  )
  assert respuesta.status_code == 200
  resultado = respuesta.json()
  assert resultado["estudiantes_promovidos"] == 1
  assert resultado["egresados"] == 1
  assert resultado["estudiantes_retenidos"] == 1
  assert resultado["estudiantes_que_entran_desde_otro_nivel"] == 0

  sesion.expire_all()

  extra_est = sesion.get(Estudiantes, extra.id)
  assert extra_est.fecha_egreso is not None
  assert extra_est.fecha_eliminacion is not None

  grado_retenido = sesion.get(Estudiantes, retenido_id).seccion.grado
  assert grado_retenido.nivel == NivelEducativo.escuela
  assert grado_retenido.numero == 6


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


def test_retenidos_se_balancean_segun_carga_del_destino(sesion, datos):
  """Sin la letra original, el repitiente va a la sección destino menos cargada."""
  from app.services.cierre import _seccion_destino_retentivo

  grados = datos.grados
  destino_a = Secciones(id_grado=grados[11].id, letra="A", periodo_lectivo=2027)
  destino_b = Secciones(id_grado=grados[11].id, letra="B", periodo_lectivo=2027)
  sesion.add(destino_a)
  sesion.add(destino_b)
  sesion.flush()
  soporte.crear_estudiante(sesion, destino_a, "V-5000", "EnA")
  soporte.crear_estudiante(sesion, destino_a, "V-5001", "EnA2")
  soporte.crear_estudiante(sesion, destino_b, "V-5002", "EnB")
  sesion.flush()
  seccion_origen = Secciones(id_grado=grados[11].id, letra="C", periodo_lectivo=2026)
  sesion.add(seccion_origen)
  sesion.flush()
  sesion.commit()

  destinos = {(11, "A"): destino_a, (11, "B"): destino_b}
  elegida = _seccion_destino_retentivo(sesion, destinos, seccion_origen)
  # Aunque 'A' es alfabéticamente primero, B tiene menos carga (1 vs 2).
  assert elegida.letra == "B"


def test_promovidos_se_ubican_antes_de_retenidos(cliente, auth, sesion, datos):
  """El balance de los retenidos ve la carga ya actualizada de los promovidos."""
  from app.services.cierre import _seccion_destino_retentivo

  grados = datos.grados
  destino_a = Secciones(id_grado=grados[11].id, letra="A", periodo_lectivo=2027)
  destino_b = Secciones(id_grado=grados[11].id, letra="B", periodo_lectivo=2027)
  sesion.add(destino_a)
  sesion.add(destino_b)
  sesion.flush()
  soporte.crear_estudiante(sesion, destino_a, "V-5100", "EnA")
  soporte.crear_estudiante(sesion, destino_b, "V-5101", "EnB")
  seccion_origen = Secciones(id_grado=grados[11].id, letra="C", periodo_lectivo=2026)
  sesion.add(seccion_origen)
  sesion.flush()
  sesion.commit()

  destinos = {(11, "A"): destino_a, (11, "B"): destino_b}
  # Con carga empatada gana la alfabética; tras mover un alumno a A, gana B.
  assert _seccion_destino_retentivo(sesion, destinos, seccion_origen).letra == "A"
  moved = sesion.exec(
    select(Estudiantes).where(Estudiantes.cedula_estudiantil == "V-5101")
  ).first()
  moved.id_seccion = destino_a.id
  sesion.add(moved)
  sesion.flush()
  assert _seccion_destino_retentivo(sesion, destinos, seccion_origen).letra == "B"


def test_cierre_rebalancea_retenidos_por_endpoint(cliente, auth, sesion, datos):
  """Si la letra original no existe en el destino, usa la sección menos cargada.

  Reproduce el caso acordado: retenido en 5°A (11°A) en 2026; las promociones
  desde 4°B y 4°C crean 5°B y 5°C en 2027, sin 5°A. El retenido debe ir a la
  sección con menos carga y no se debe crear 5°A.
  """
  grados = datos.grados
  retenido = datos.estudiantes["liceo_11a"]
  # Evita que promociones desde 10°A creen 11°A en 2027; ese es el caso que
  # debe activar el rebalanceo por carga.
  for estudiante in sesion.exec(
    select(Estudiantes)
    .join(Secciones, Estudiantes.id_seccion == Secciones.id)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(
      Grados.numero == 10,
      Secciones.periodo_lectivo == 2026,
      Estudiantes.fecha_eliminacion.is_(None),
    )
  ).all():
    estudiante.fecha_eliminacion = ahora_caracas()

  # Sección de 8° en 2026 para que la promoción desde 7° no genere avisos.
  sesion.add(Secciones(id_grado=grados[8].id, letra="A", periodo_lectivo=2026))
  # 4°B con dos alumnos y 4°C con uno: al promover, 11°B queda con más carga.
  seccion_10b = Secciones(id_grado=grados[10].id, letra="B", periodo_lectivo=2026)
  seccion_10c = Secciones(id_grado=grados[10].id, letra="C", periodo_lectivo=2026)
  sesion.add(seccion_10b)
  sesion.add(seccion_10c)
  sesion.flush()
  soporte.crear_estudiante(sesion, seccion_10b, "V-5301", "PromoB1")
  soporte.crear_estudiante(sesion, seccion_10b, "V-5302", "PromoB2")
  soporte.crear_estudiante(sesion, seccion_10c, "V-5303", "PromoC")
  sesion.commit()

  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido.id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["advertencias"] == []
  assert resultado["estudiantes_retenidos"] == 1

  sesion.expire_all()
  _, seccion_retenido, grado_retenido = _estudiante_con_grado(sesion, retenido.id)
  assert grado_retenido.numero == 11
  assert seccion_retenido.periodo_lectivo == 2027
  assert seccion_retenido.letra == "C"
  letras_11 = [
    s.letra
    for s in sesion.exec(
      select(Secciones)
      .join(Grados, Secciones.id_grado == Grados.id)
      .where(Grados.numero == 11, Secciones.periodo_lectivo == 2027)
    ).all()
  ]
  assert "A" not in letras_11  # no se creó la letra original del retenido
  assert set(letras_11) == {"B", "C"}


def test_cierre_409_si_periodo_ya_estaba_cerrado(cliente, auth, datos):
  """Si el período ya estaba cerrado al empezar, responde 409 para que el frontend recargue."""
  primera = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert primera.status_code == 200, primera.text

  segunda = cliente.post(
    "/api/gestion/cerrar-anio/liceo",
    json={"periodo_actual": 2026},
    headers=auth("admin"),
  )
  assert segunda.status_code == 409, segunda.text


def test_cierre_advierte_al_crear_seccion_de_respaldo(cliente, auth, sesion, datos):
  """El grado sin secciones propias en el origen usa la letra dada y avisa."""
  grados = datos.grados
  # 1er Grado no tiene secciones en 2026; un retenido allí fuerza crear 1U.
  seccion_1u = Secciones(id_grado=grados[1].id, letra="U", periodo_lectivo=2026)
  sesion.add(seccion_1u)
  sesion.flush()
  retenido = soporte.crear_estudiante(sesion, seccion_1u, "V-5200", "RetPrimero")
  sesion.commit()

  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    json={"periodo_actual": 2026, "estudiantes_retenidos": [retenido.id]},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert any("respaldo" in aviso.lower() for aviso in resultado["advertencias"])


def test_reinscripcion_con_cedula_de_estudiante_eliminado(cliente, auth, sesion, datos):
  # Cierra Escuela: el de 6to queda eliminado lógicamente.
  respuesta = cliente.post(
    "/api/gestion/cerrar-anio/escuela",
    headers=auth("admin"),
    json={"periodo_actual": 2026},
  )
  assert respuesta.status_code == 200
  sesion.expire_all()

  egresado = sesion.get(Estudiantes, datos.estudiantes["escuela_6a"].id)
  assert egresado.fecha_eliminacion is not None
  cedula = egresado.cedula_estudiantil

  # Debe permitir registrar una nueva ficha con la misma cédula.
  crear = cliente.post(
    "/api/estudiantes",
    headers=auth("admin"),
    json={
      "id_seccion": datos.secciones["liceo_7a"].id,
      "cedula_estudiantil": cedula,
      "primer_nombre": "Reinscrito",
      "primer_apellido": "Prueba",
      "fecha_nacimiento": "2012-01-01T00:00:00",
    },
  )
  assert crear.status_code == 201
  assert crear.json()["cedula_estudiantil"] == cedula


def test_cedula_activa_sigue_bloqueando_registro(cliente, auth, datos):
  cedula = datos.estudiantes["liceo_7a"].cedula_estudiantil
  crear = cliente.post(
    "/api/estudiantes",
    headers=auth("admin"),
    json={
      "id_seccion": datos.secciones["liceo_7b"].id,
      "cedula_estudiantil": cedula,
      "primer_nombre": "Duplicado",
      "primer_apellido": "Prueba",
      "fecha_nacimiento": "2012-01-01T00:00:00",
    },
  )
  assert crear.status_code == 400


def test_resumen_promocion_por_grado(cliente, auth):
  respuesta = cliente.get(
    "/api/gestion/promocion/escuela/resumen",
    headers=auth("admin"),
    params={"periodo": 2026},
  )
  assert respuesta.status_code == 200
  datos = respuesta.json()
  assert datos["nivel"] == "ESCUELA"
  assert datos["periodo_lectivo"] == 2026
  assert datos["total_estudiantes"] >= 2
  assert datos["grado_terminal_numero"] == 6
  assert any(g["numero"] == 6 and g["estudiantes"] >= 1 for g in datos["grados"])
