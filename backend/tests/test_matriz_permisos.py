"""Matriz de permisos: la Validación de roles se comprueba en la API, no en el frontend."""

import pytest

DOCENTE = {
  "primer_nombre": "Ana",
  "primer_apellido": "Pérez",
  "cedula": "V-2001",
  "nivel": "ESCUELA",
}


@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 200),
    ("acad_escuela", 200),
    ("acad_liceo", 200),
    ("sec_escuela", 200),
    ("sec_liceo", 200),
    ("cond_escuela", 403),
    ("cond_liceo", 403),
  ],
)
def test_lectura_de_gestion(cliente, auth, alias, esperado):
  respuesta = cliente.get("/api/gestion/resumen", headers=auth(alias))
  assert respuesta.status_code == esperado


@pytest.mark.parametrize("alias", ["acad_escuela", "cond_escuela", "sec_escuela"])
def test_nivel_ajeno_esta_prohibido(cliente, auth, alias):
  respuesta = cliente.get(
    "/api/gestion/resumen?nivel=LICEO", headers=auth(alias)
  )
  assert respuesta.status_code == 403
  # El coordinador conductual se rechaza por rol, no por nivel.
  if alias != "cond_escuela":
    assert "otro nivel" in respuesta.json()["detail"]


@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 201),
    ("acad_escuela", 201),
    ("acad_liceo", 201),
    ("cond_escuela", 403),
    ("cond_liceo", 403),
    ("sec_escuela", 403),
    ("sec_liceo", 403),
  ],
)
def test_escritura_de_gestion_solo_coordinador_academico(
  cliente, auth, alias, esperado
):
  cuerpo = dict(DOCENTE)
  if alias == "acad_liceo":
    cuerpo["nivel"] = "LICEO"
    cuerpo["cedula"] = "V-2002"
  respuesta = cliente.post("/api/docentes/", json=cuerpo, headers=auth(alias))
  assert respuesta.status_code == esperado


@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 403),
    ("acad_escuela", 200),
    ("acad_liceo", 200),
    ("cond_escuela", 200),
    ("cond_liceo", 200),
    ("sec_escuela", 403),
    ("sec_liceo", 403),
  ],
)
def test_reportes_solo_coordinadores(cliente, auth, alias, esperado):
  respuesta = cliente.get("/api/reportes/", headers=auth(alias))
  assert respuesta.status_code == esperado


@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 403),
    ("acad_escuela", 403),
    ("cond_escuela", 403),
    ("sec_escuela", 200),
    ("sec_liceo", 200),
  ],
)
def test_pases_solo_secretaria(cliente, auth, alias, esperado):
  respuesta = cliente.get("/api/pases/", headers=auth(alias))
  assert respuesta.status_code == esperado


@pytest.mark.parametrize(
  "ruta",
  ["/api/auditorias/", "/api/usuarios/"],
)
@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 200),
    ("acad_escuela", 403),
    ("cond_escuela", 403),
    ("sec_escuela", 403),
  ],
)
def test_usuarios_y_auditorias_solo_admin(cliente, auth, ruta, alias, esperado):
  respuesta = cliente.get(ruta, headers=auth(alias))
  assert respuesta.status_code == esperado


@pytest.mark.parametrize(
  ("alias", "esperado"),
  [
    ("admin", 200),
    ("acad_escuela", 403),
    ("cond_escuela", 403),
    ("sec_escuela", 403),
  ],
)
def test_paquete_zip_solo_admin(cliente, auth, alias, esperado):
  respuesta = cliente.get(
    "/api/listados/documentos/paquete?tipo=nominas&periodo_lectivo=2026",
    headers=auth(alias),
  )
  assert respuesta.status_code == esperado


@pytest.mark.parametrize(
  "alias", ["admin", "acad_escuela", "cond_escuela", "sec_escuela"]
)
def test_catalogo_de_articulos_es_publico_para_autenticados(cliente, auth, alias):
  respuesta = cliente.get("/api/catalogos/articulos", headers=auth(alias))
  assert respuesta.status_code == 200
  assert respuesta.json()


def test_sin_token_devuelve_401(cliente):
  assert cliente.get("/api/gestion/resumen").status_code == 401
