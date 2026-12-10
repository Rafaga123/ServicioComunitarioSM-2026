"""Catálogo de artículos y reglas de reportes académicos/conductuales."""

from sqlmodel import select

from app.core.semilla import ARTICULOS_BASE, sembrar_articulos
from app.models.db import Articulos
from app.models.enums import NivelGravedad


def _articulo(sesion, numero: str, gravedad: NivelGravedad) -> Articulos:
  return sesion.exec(
    select(Articulos).where(Articulos.numero == numero, Articulos.gravedad == gravedad)
  ).one()


def test_catalogo_tiene_articulos_combinados_y_68_duplicado(cliente, auth):
  respuesta = cliente.get("/api/catalogos/articulos", headers=auth("cond_escuela"))
  assert respuesta.status_code == 200
  articulos = respuesta.json()
  assert len(articulos) == 52

  por_numero = {}
  for articulo in articulos:
    por_numero.setdefault(articulo["numero"], []).append(articulo)

  # El value del select del frontend es el id del catálogo.
  assert all(isinstance(articulo["id"], int) for articulo in articulos)
  assert {a["gravedad"] for a in por_numero["68"]} == {"LEVE", "GRAVE"}
  assert [a["numero"] for a in por_numero["36 y 37"]] == ["36 y 37"]
  assert por_numero["71 y 75"][0]["gravedad"] == "GRAVE"


def test_textos_de_articulos_empiezan_en_mayuscula_y_sin_punto_final():
  for numero, texto, gravedad in ARTICULOS_BASE:
    assert texto[:1].isupper(), (numero, gravedad, texto)
    assert not texto.endswith(".") or texto.endswith("etc."), (numero, texto)


def test_articulos_corrigieron_erratas_conocidas():
  textos = {numero: texto for numero, texto, _ in ARTICULOS_BASE}

  assert textos["44"].endswith("gestual o escrita")
  assert textos["59"] == "Indisciplina cuando el profesor no ha llegado"
  assert textos["67"] == "Echar pica-pica a personas o inmuebles"


def test_sembrar_articulos_actualiza_textos_existentes(sesion):
  articulo = _articulo(sesion, "20", NivelGravedad.leve)
  articulo.texto = "texto viejo"
  sesion.add(articulo)
  sesion.commit()

  creados = sembrar_articulos(sesion)
  sesion.commit()

  assert creados == 0
  assert sesion.get(Articulos, articulo.id).texto == "No portar el traje escolar"


def test_reporte_academico_no_lleva_articulo_ni_reglamento(cliente, auth, datos):
  cuerpo = {
    "id_estudiante": datos.estudiantes["escuela_5a"].id,
    "incidencia": "No entregó la tarea",
    "defensa": "Alegó enfermedad",
    "nivel_gravedad": "LEVE",
    "categoria": "ACADEMICO",
    "fecha": "2026-05-20T10:00:00",
  }
  respuesta = cliente.post("/api/reportes/", json=cuerpo, headers=auth("acad_escuela"))
  assert respuesta.status_code == 201, respuesta.text
  reporte = respuesta.json()
  assert reporte["articulo"] is None
  assert reporte["reglamento"] is None
  assert reporte["articulo_numero"] is None
  assert reporte["periodo_lectivo"] == 2026
  assert reporte["nivel"] == "ESCUELA"


def test_reporte_academico_con_articulo_se_rechaza(cliente, auth, datos):
  cuerpo = {
    "id_estudiante": datos.estudiantes["escuela_5a"].id,
    "incidencia": "No entregó la tarea",
    "defensa": "Alegó enfermedad",
    "nivel_gravedad": "LEVE",
    "categoria": "ACADEMICO",
    "fecha": "2026-05-20T10:00:00",
    "articulo": 1,
  }
  assert (
    cliente.post(
      "/api/reportes/", json=cuerpo, headers=auth("acad_escuela")
    ).status_code
    == 422
  )


def test_reporte_conductual_exige_articulo_y_reglamento(cliente, auth, datos):
  cuerpo = {
    "id_estudiante": datos.estudiantes["escuela_5a"].id,
    "incidencia": "Uso de gorra en clase",
    "defensa": "Se la quitó al entrar",
    "nivel_gravedad": "LEVE",
    "categoria": "CONDUCTUAL",
    "fecha": "2026-05-20T10:00:00",
  }
  assert (
    cliente.post(
      "/api/reportes/", json=cuerpo, headers=auth("cond_escuela")
    ).status_code
    == 422
  )


def test_reporte_conductual_valida_la_gravedad_del_articulo(
  cliente, auth, datos, sesion
):
  articulo = _articulo(sesion, "20", NivelGravedad.leve)
  base = {
    "id_estudiante": datos.estudiantes["escuela_5a"].id,
    "incidencia": "Uso de gorra en clase",
    "defensa": "Se la quitó al entrar",
    "categoria": "CONDUCTUAL",
    "fecha": "2026-05-20T10:00:00",
    "articulo": articulo.id,
    "reglamento": "LOE",
  }

  grave = cliente.post(
    "/api/reportes/",
    json={**base, "nivel_gravedad": "GRAVE"},
    headers=auth("cond_escuela"),
  )
  assert grave.status_code == 400
  assert "gravedad" in grave.json()["detail"]

  leve = cliente.post(
    "/api/reportes/",
    json={**base, "nivel_gravedad": "LEVE"},
    headers=auth("cond_escuela"),
  )
  assert leve.status_code == 201, leve.text
  assert leve.json()["articulo"] == articulo.id
  assert leve.json()["articulo_numero"] == "20"

  pdf = cliente.get(
    f"/api/reportes/{leve.json()['id']}/pdf", headers=auth("cond_escuela")
  )
  assert pdf.status_code == 200
  assert pdf.content.startswith(b"%PDF-")


def test_reporte_de_otro_nivel_devuelve_403(cliente, auth, datos, sesion):
  articulo = _articulo(sesion, "20", NivelGravedad.leve)
  cuerpo = {
    "id_estudiante": datos.estudiantes["liceo_7a"].id,
    "incidencia": "Uso de gorra en clase",
    "defensa": "Se la quitó al entrar",
    "nivel_gravedad": "LEVE",
    "categoria": "CONDUCTUAL",
    "fecha": "2026-05-20T10:00:00",
    "articulo": articulo.id,
    "reglamento": "LOE",
  }
  respuesta = cliente.post("/api/reportes/", json=cuerpo, headers=auth("cond_escuela"))
  assert respuesta.status_code == 403
