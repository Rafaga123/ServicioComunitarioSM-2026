"""Cambio del nombre propio desde 'Mi cuenta'."""

from sqlmodel import select

from app.models.db import Usuarios


def test_actualizar_mis_datos_cambia_solo_el_nombre(cliente, auth, sesion, datos):
  version = datos.usuarios["admin"].version_tokens
  respuesta = cliente.put(
    "/api/usuarios/me/datos",
    json={"nombre": "  admin_principal  "},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 200, respuesta.text
  resultado = respuesta.json()
  assert resultado["nombre"] == "admin_principal"
  assert resultado["rol"] == "ADMINISTRADOR"
  assert resultado["nivel"] is None
  assert resultado["especialidad"] is None
  assert "clave" not in resultado
  assert "version_tokens" not in resultado

  sesion.expire_all()
  usuario = sesion.get(Usuarios, datos.usuarios["admin"].id)
  assert usuario.nombre == "admin_principal"
  # Cambiar el nombre no debe cerrar la sesión actual.
  assert usuario.version_tokens == version


def test_actualizar_mis_datos_rechaza_nombre_duplicado(cliente, auth, datos):
  respuesta = cliente.put(
    "/api/usuarios/me/datos",
    json={"nombre": "acad_liceo"},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 400
  assert "ya existe" in respuesta.text.lower()


def test_actualizar_mis_datos_no_acepta_campos_de_rol_o_clave(cliente, auth, datos):
  respuesta = cliente.put(
    "/api/usuarios/me/datos",
    json={
      "nombre": "otro_nombre",
      "rol": "COORDINADOR",
      "nivel": "LICEO",
      "especialidad": "ACADEMICO",
      "clave": "otra-clave-123",
    },
    headers=auth("admin"),
  )
  # Pydantic ignora los campos extra; el endpoint solo toca el nombre.
  assert respuesta.status_code == 200, respuesta.text
  assert respuesta.json()["rol"] == "ADMINISTRADOR"
  assert respuesta.json()["nivel"] is None
  assert respuesta.json()["especialidad"] is None


def test_actualizar_mis_datos_rechaza_nombre_vacio(cliente, auth, datos):
  respuesta = cliente.put(
    "/api/usuarios/me/datos",
    json={"nombre": "   "},
    headers=auth("admin"),
  )
  assert respuesta.status_code == 422


def test_actualizar_mis_datos_registra_auditoria(cliente, auth, sesion, datos):
  from app.models.db import Auditorias

  cliente.put(
    "/api/usuarios/me/datos",
    json={"nombre": "admin_aud"},
    headers=auth("admin"),
  )
  sesion.expire_all()
  auditoria = sesion.exec(select(Auditorias).order_by(Auditorias.id.desc())).first()
  assert auditoria is not None
  assert auditoria.modulo == "USUARIOS"
  assert auditoria.accion == "ACTUALIZAR"
