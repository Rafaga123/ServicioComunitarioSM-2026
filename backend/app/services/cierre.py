"""Servicios para cerrar el año lectivo de un nivel de forma independiente.

El cierre no genera PDFs: los listados se piden bajo demanda. En una sola
transacción se crean/reutilizan las secciones del periodo siguiente, se
traspasan los estudiantes y se marca el periodo como cerrado. El cierre de
Escuela crea las secciones de 1er Año en Liceo y promueve a los alumnos de
6to Grado; el cierre de Liceo marca el egreso de 5to Año.
"""

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app.models.db import (
  Asignaturas,
  Estudiantes,
  Grados,
  PeriodosLectivos,
  Secciones,
)
from app.models.enums import ModuloAuditoria, NivelEducativo
from app.models.schemas import PeticionCierreAnio
from app.utils.auditoria import registrar_auditoria
from app.utils.fechas import ahora_caracas

GRADOS_PROMOVIDOS_MAX = 11  # 5to Año, último grado del liceo; egresa
GRADO_INICIO_LICEO = 7  # 1er Año, destino de 6to Grado
GRADO_FIN_ESCUELA = 6


def _validar_periodo_lectivo(
  session: Session,
  anio: int,
  nivel: NivelEducativo,
  *,
  bloquear: bool = False,
) -> PeriodosLectivos:
  """Devuelve el periodo del nivel; con `bloquear`, lo fija y refresca."""
  consulta = select(PeriodosLectivos).where(
    PeriodosLectivos.anio == anio,
    PeriodosLectivos.nivel == nivel,
    PeriodosLectivos.fecha_eliminacion.is_(None),
  )
  if bloquear:
    # Serializa los cierres del mismo nivel: la segunda petición espera al
    # commit de la primera y vuelve a leer el estado ya actualizado.
    consulta = consulta.with_for_update().execution_options(populate_existing=True)

  periodo = session.exec(consulta).first()
  if not periodo:
    raise HTTPException(404, "Periodo lectivo no encontrado")
  return periodo


def _obtener_o_crear_periodo_siguiente(
  session: Session, nivel: NivelEducativo, anio: int
) -> PeriodosLectivos:
  """Devuelve el periodo siguiente del nivel, creándolo si no existe."""
  periodo = session.exec(
    select(PeriodosLectivos).where(
      PeriodosLectivos.anio == anio,
      PeriodosLectivos.nivel == nivel,
      PeriodosLectivos.fecha_eliminacion.is_(None),
    )
  ).first()
  if periodo is None:
    periodo = PeriodosLectivos(anio=anio, nivel=nivel, activo=True, cerrado=False)
    session.add(periodo)
    session.flush()
  elif periodo.cerrado:
    raise HTTPException(
      status_code=400,
      detail="El periodo siguiente ya está cerrado; crea uno nuevo",
    )

  # No se exige que esté vacío: el cierre del otro nivel pudo crear secciones
  # anticipadamente (por ejemplo, 1er Año desde el cierre de Escuela).
  return periodo


def _grados_por_numero(session: Session) -> dict[int, Grados]:
  return {
    grado.numero: grado
    for grado in session.exec(select(Grados).where(Grados.fecha_eliminacion.is_(None)))
  }


def _estudiantes_activos_periodo(
  session: Session, anio: int, nivel: NivelEducativo
) -> list[Estudiantes]:
  return session.exec(
    select(Estudiantes)
    .join(Secciones, Estudiantes.id_seccion == Secciones.id)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(
      Estudiantes.fecha_eliminacion.is_(None),
      Estudiantes.fecha_egreso.is_(None),
      Secciones.fecha_eliminacion.is_(None),
      Secciones.periodo_lectivo == anio,
      Grados.nivel == nivel,
    )
    .order_by(Estudiantes.id)
  ).all()


def _validar_estudiantes_retenidos(
  session: Session,
  ids: set[int],
  anio: int,
  nivel: NivelEducativo,
) -> None:
  """Valida que los IDs retenidos estén activos en el nivel y período."""
  if not ids:
    return

  activos = {
    estudiante.id for estudiante in _estudiantes_activos_periodo(session, anio, nivel)
  }
  invalidos = ids - activos
  if not invalidos:
    return

  estudiantes = {
    estudiante.id: estudiante
    for estudiante in session.exec(
      select(Estudiantes).where(Estudiantes.id.in_(list(invalidos)))
    ).all()
  }

  motivos = []
  for estudiante_id in sorted(invalidos):
    estudiante = estudiantes.get(estudiante_id)
    if estudiante is None:
      motivo = "no existe"
    elif estudiante.fecha_eliminacion is not None:
      motivo = "está eliminado"
    elif estudiante.fecha_egreso is not None:
      motivo = "ya egresó"
    else:
      motivo = f"no pertenece a {nivel.value} {anio}"
    motivos.append(f"{estudiante_id} ({motivo})")

  raise HTTPException(
    status_code=400,
    detail="Estudiantes retenidos inválidos: " + ", ".join(motivos),
  )


def _obtener_o_crear_seccion(
  session: Session,
  grados: dict[int, Grados],
  numero: int,
  letra: str,
  anio: int,
) -> tuple[Secciones, bool]:
  """Reutiliza una sección existente o crea la destino; devuelve (sección, creada)."""
  seccion = session.exec(
    select(Secciones)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(
      Grados.numero == numero,
      Secciones.letra == letra,
      Secciones.periodo_lectivo == anio,
      Secciones.fecha_eliminacion.is_(None),
    )
  ).first()
  if seccion is not None:
    return seccion, False

  seccion = Secciones(
    id_grado=grados[numero].id,
    letra=letra,
    periodo_lectivo=anio,
    id_docente_titular=None,
  )
  session.add(seccion)
  session.flush()
  return seccion, True


def _crear_secciones_nuevas(
  session: Session,
  nivel: NivelEducativo,
  anio_actual: int,
  anio_siguiente: int,
  ids_retenidos: set[int] | None = None,
) -> tuple[dict[tuple[int, str], Secciones], int, list[str]]:
  """Prepara las secciones del año siguiente, reutilizando las que ya existan.

  Devuelve el mapa (grado, letra) → sección y cuántas se crearon. En Escuela
  también se crean/reutilizan las secciones de 1er Año de Liceo. Solo se crean
  los destinos requeridos por el cierre (promociones, retenciones o cruces a
  otro nivel); nunca se crean secciones de mismo grado sin motivo.
  """
  grados = _grados_por_numero(session)
  ids_retenidos = set(ids_retenidos or set())

  destinos: set[tuple[int, str]] = set()
  retenidos_por_grado: dict[int, list[str]] = {}
  for estudiante in _estudiantes_activos_periodo(session, anio_actual, nivel):
    seccion = estudiante.seccion
    grado = seccion.grado
    if estudiante.id in ids_retenidos:
      # La letra original se conserva solo si ya existe en el destino; si no,
      # el rebalanceo por carga elige entre las secciones ya creadas para el
      # grado. Si el grado no tiene ninguna sección destino, se crea respaldo.
      retenidos_por_grado.setdefault(grado.numero, [])
      if seccion.letra not in retenidos_por_grado[grado.numero]:
        retenidos_por_grado[grado.numero].append(seccion.letra)
      continue
    if grado.numero == GRADOS_PROMOVIDOS_MAX:  # 5to Año -> egreso
      continue
    destino_numero = grado.numero + 1
    if nivel == NivelEducativo.escuela and grado.numero == GRADO_FIN_ESCUELA:
      # 6to Grado → 1er Año en Liceo, con el mismo año lectivo destino.
      destino_numero = GRADO_INICIO_LICEO
    destinos.add((destino_numero, seccion.letra))

  # Los retenidos se resuelven después de las promociones: así se conoce qué
  # secciones del mismo grado existen en el período destino. Se incluyen todas
  # las secciones ya creadas para que el rebalanceo pueda comparar cargas.
  for numero, letras in sorted(retenidos_por_grado.items()):
    existentes_destino = _secciones_originales(session, anio_siguiente, numero)
    for seccion in existentes_destino:
      destinos.add((numero, seccion.letra))

    tiene_candidatas = any(n == numero for n, _ in destinos)
    if not tiene_candidatas:
      # Grado sin ninguna sección destino: se crea respaldo con la letra original.
      for letra in letras:
        destinos.add((numero, letra))
    # Si hay candidatas y la letra original no está entre ellas, el rebalanceo
    # en _seccion_destino_retentivo() elige la sección menos cargada.

  faltantes = sorted({numero for numero, _ in destinos} - grados.keys())
  if faltantes:
    raise HTTPException(
      status_code=400,
      detail=(f"No existe el grado destino {faltantes[0]} en el catálogo de grados"),
    )

  if nivel == NivelEducativo.escuela and any(
    numero == GRADO_INICIO_LICEO for numero, _ in destinos
  ):
    # Asegura el periodo de Liceo aunque ese nivel cierre después.
    periodo_liceo = session.exec(
      select(PeriodosLectivos).where(
        PeriodosLectivos.anio == anio_siguiente,
        PeriodosLectivos.nivel == NivelEducativo.liceo,
        PeriodosLectivos.fecha_eliminacion.is_(None),
      )
    ).first()
    if periodo_liceo is None:
      session.add(
        PeriodosLectivos(
          anio=anio_siguiente,
          nivel=NivelEducativo.liceo,
          activo=False,
          cerrado=False,
        )
      )
      session.flush()

  creadas: dict[tuple[int, str], Secciones] = {}
  total_creadas = 0
  advertencias: list[str] = []
  for numero, letra in sorted(destinos):
    seccion, fue_creada = _obtener_o_crear_seccion(
      session, grados, numero, letra, anio_siguiente
    )
    creadas[(numero, letra)] = seccion
    total_creadas += int(fue_creada)
    es_respaldo = letra == "U" or not _secciones_originales(
      session, anio_actual, numero
    )
    if fue_creada and es_respaldo:
      advertencias.append(
        f"Se creó la sección {numero} '{letra}' de respaldo porque el grado "
        f"no tenía secciones en {anio_actual}."
      )

  return creadas, total_creadas, advertencias


def _secciones_originales(session: Session, anio: int, numero: int) -> list[Secciones]:
  """Devuelve las secciones del grado en el año indicado."""
  return session.exec(
    select(Secciones)
    .join(Grados, Secciones.id_grado == Grados.id)
    .where(
      Grados.numero == numero,
      Secciones.periodo_lectivo == anio,
      Secciones.fecha_eliminacion.is_(None),
    )
  ).all()


def _clonar_asignaturas(session: Session, anio_actual: int, anio_siguiente: int) -> int:
  """Copia las asignaturas de liceo al nuevo periodo sin docentes."""
  asignaturas = session.exec(
    select(Asignaturas)
    .join(Grados, Asignaturas.id_grado == Grados.id)
    .where(
      Asignaturas.periodo_lectivo == anio_actual,
      Asignaturas.fecha_eliminacion.is_(None),
      Grados.nivel == NivelEducativo.liceo,
      Grados.fecha_eliminacion.is_(None),
    )
  ).all()

  for asignatura in asignaturas:
    session.add(
      Asignaturas(
        id_grado=asignatura.id_grado,
        nombre=asignatura.nombre,
        periodo_lectivo=anio_siguiente,
      )
    )
  session.flush()
  return len(asignaturas)


def _seccion_destino_retentivo(
  session: Session,
  secciones_nuevas: dict[tuple[int, str], Secciones],
  seccion: Secciones,
) -> Secciones:
  """Conserva el grado; reutiliza la letra original o rebalancea la carga.

  Si la combinación (grado, letra) ya existe en el período destino se reutiliza.
  Si no, se asigna la sección del mismo grado con menos estudiantes ya ubicados
  en el destino; en empate, la primera alfabética para que sea determinista.
  """
  clave = (seccion.grado.numero, seccion.letra)
  destino = secciones_nuevas.get(clave)
  if destino is not None:
    return destino

  ids = [item.id for item in secciones_nuevas.values() if item.id is not None]
  cargas = {
    fila[0]: fila[1]
    for fila in session.exec(
      select(Estudiantes.id_seccion, func.count(Estudiantes.id))
      .where(
        Estudiantes.id_seccion.in_(ids),
        Estudiantes.fecha_eliminacion.is_(None),
        Estudiantes.fecha_egreso.is_(None),
      )
      .group_by(Estudiantes.id_seccion)
    ).all()
  }
  candidatas = sorted(
    (
      (letra, destino)
      for (numero, letra), destino in secciones_nuevas.items()
      if numero == seccion.grado.numero
    ),
    key=lambda item: (cargas.get(item[1].id, 0), item[0]),
  )
  if not candidatas:
    raise HTTPException(
      status_code=500,
      detail="No se encontró la sección destino para retener un estudiante",
    )
  return candidatas[0][1]


def _traspasar_estudiantes(
  session: Session,
  nivel: NivelEducativo,
  anio_actual: int,
  secciones_nuevas: dict[tuple[int, str], Secciones],
  ids_retenidos: set[int] | None = None,
) -> tuple[int, int, int, int]:
  """Promueve a los alumnos activos; devuelve (promovidos, egresados, cruzados, retenidos)."""
  promovidos = 0
  egresados = 0
  cruzados = 0
  retenidos = 0
  ids_retenidos = ids_retenidos or set()

  estudiantes = _estudiantes_activos_periodo(session, anio_actual, nivel)

  # Primero se ubica a quienes promueven o egresan; así las cargas de las
  # secciones destino ya están listas cuando se rebalancea a los repitientes.
  for estudiante in estudiantes:
    if estudiante.id in ids_retenidos:
      continue

    seccion = estudiante.seccion
    grado = seccion.grado
    if grado.numero == GRADOS_PROMOVIDOS_MAX:  # 5to Año -> egreso
      estudiante.fecha_egreso = ahora_caracas()
      egresados += 1
      continue

    destino_numero = grado.numero + 1
    if nivel == NivelEducativo.escuela and grado.numero == GRADO_FIN_ESCUELA:
      destino_numero = GRADO_INICIO_LICEO
    nueva_seccion = secciones_nuevas.get((destino_numero, seccion.letra))
    if nueva_seccion is None:
      raise HTTPException(
        status_code=500,
        detail="No se encontró la sección destino para promover un estudiante",
      )
    if nueva_seccion.grado.nivel != nivel:
      cruzados += 1
    estudiante.id_seccion = nueva_seccion.id
    promovidos += 1

  for estudiante in estudiantes:
    if estudiante.id not in ids_retenidos:
      continue
    seccion = estudiante.seccion
    # La sección original se conserva si existe; si no, se elige por menor carga.
    nueva_seccion = _seccion_destino_retentivo(session, secciones_nuevas, seccion)
    estudiante.id_seccion = nueva_seccion.id
    retenidos += 1
    session.flush()

  return promovidos, egresados, cruzados, retenidos


def cerrar_anio(
  session: Session,
  usuario,
  nivel: NivelEducativo,
  periodo_actual: int,
  periodo_siguiente: int | None = None,
  estudiantes_retenidos: list[int] | None = None,
) -> PeticionCierreAnio:
  """Cierra el año de un nivel, activa el siguiente y traspasa estudiantes."""
  anio_siguiente = (
    periodo_siguiente if periodo_siguiente is not None else periodo_actual + 1
  )

  pa = _validar_periodo_lectivo(session, periodo_actual, nivel)
  if pa.cerrado:
    raise HTTPException(status_code=409, detail="El periodo actual ya está cerrado")
  if not pa.activo:
    raise HTTPException(status_code=400, detail="El periodo actual no está activo")
  if anio_siguiente <= periodo_actual:
    raise HTTPException(
      status_code=400,
      detail="El periodo siguiente debe ser mayor al actual",
    )

  pa = _validar_periodo_lectivo(session, periodo_actual, nivel, bloquear=True)
  if pa.cerrado or not pa.activo:
    raise HTTPException(
      status_code=409,
      detail="El periodo ya fue cerrado por otra solicitud",
    )

  ids_retenidos = set(estudiantes_retenidos or [])

  try:
    _validar_estudiantes_retenidos(session, ids_retenidos, pa.anio, nivel)
    ps = _obtener_o_crear_periodo_siguiente(session, nivel, anio_siguiente)
    secciones_nuevas, secciones_creadas, advertencias = _crear_secciones_nuevas(
      session, nivel, pa.anio, ps.anio, ids_retenidos
    )
    promovidos, egresados, cruzados, retenidos = _traspasar_estudiantes(
      session, nivel, pa.anio, secciones_nuevas, ids_retenidos
    )
    asignaturas_creadas = (
      _clonar_asignaturas(session, pa.anio, ps.anio)
      if nivel == NivelEducativo.liceo
      else 0
    )

    pa.cerrado = True
    pa.activo = False
    pa.fecha_cierre = ahora_caracas()
    for otro in session.exec(
      select(PeriodosLectivos).where(
        PeriodosLectivos.id != ps.id,
        PeriodosLectivos.nivel == nivel,
        PeriodosLectivos.activo.is_(True),
        PeriodosLectivos.fecha_eliminacion.is_(None),
      )
    ).all():
      otro.activo = False
    ps.activo = True

    registrar_auditoria(
      session,
      usuario.id,
      ModuloAuditoria.cierre_anio,
      "CIERRE AÑO",
      f"Se cerró el periodo {nivel.value} {pa.anio} y se activó {ps.anio}. "
      f"Estudiantes retenidos: {retenidos}.",
    )

    session.flush()
    session.commit()

    return PeticionCierreAnio(
      nivel=nivel,
      periodo_cerrado=pa.anio,
      periodo_activado=ps.anio,
      documentos_generados=0,
      estudiantes_promovidos=promovidos,
      egresados=egresados,
      estudiantes_retenidos=retenidos,
      secciones_creadas=secciones_creadas,
      asignaturas_creadas=asignaturas_creadas,
      estudiantes_que_entran_desde_otro_nivel=cruzados,
      advertencias=advertencias,
    )

  except Exception:
    session.rollback()
    raise
