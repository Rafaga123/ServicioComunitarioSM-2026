"""Carga el catálogo fijo de grados y bloques horarios institucionales."""

from datetime import time

from sqlmodel import Session, select

from app.models.db import Articulos, BloquesHorarios, Grados
from app.models.enums import NivelEducativo, NivelGravedad, TipoBloqueHorario

# Catálogo fijo: del 1 al 6 son grados de escuela y del 7 al 11
# equivalen a primero a quinto año de liceo.
GRADOS_BASE = (
  (1, "1er Grado", NivelEducativo.escuela),
  (2, "2do Grado", NivelEducativo.escuela),
  (3, "3er Grado", NivelEducativo.escuela),
  (4, "4to Grado", NivelEducativo.escuela),
  (5, "5to Grado", NivelEducativo.escuela),
  (6, "6to Grado", NivelEducativo.escuela),
  (7, "1er Año", NivelEducativo.liceo),
  (8, "2do Año", NivelEducativo.liceo),
  (9, "3er Año", NivelEducativo.liceo),
  (10, "4to Año", NivelEducativo.liceo),
  (11, "5to Año", NivelEducativo.liceo),
)


# Jornada del liceo: 8 bloques académicos de 40 minutos (el último de
# 30) separados por dos recesos. El orden total es de 10 tramos.
BLOQUES_BASE = (
  (1, 1, "Bloque 1", TipoBloqueHorario.academico, time(7, 0), time(7, 40)),
  (2, 2, "Bloque 2", TipoBloqueHorario.academico, time(7, 40), time(8, 20)),
  (3, None, "Receso 1", TipoBloqueHorario.receso, time(8, 20), time(8, 40)),
  (4, 3, "Bloque 3", TipoBloqueHorario.academico, time(8, 40), time(9, 20)),
  (5, 4, "Bloque 4", TipoBloqueHorario.academico, time(9, 20), time(10, 0)),
  (6, None, "Receso 2", TipoBloqueHorario.receso, time(10, 0), time(10, 10)),
  (7, 5, "Bloque 5", TipoBloqueHorario.academico, time(10, 10), time(10, 50)),
  (8, 6, "Bloque 6", TipoBloqueHorario.academico, time(10, 50), time(11, 30)),
  (9, 7, "Bloque 7", TipoBloqueHorario.academico, time(11, 30), time(12, 10)),
  (10, 8, "Bloque 8", TipoBloqueHorario.academico, time(12, 10), time(12, 40)),
)


# Catálogo de faltas institucionales: el número es texto para poder combinar
# artículos (`36 y 37`, `71 y 75`) y la gravedad distingue al 68 leve del grave.
# No lleva reglamento: el operador elige ambos selects por separado.
# Estilo del texto: mayúscula inicial y sin punto final (salvo abreviaturas
# como «etc.»). El catálogo no se edita desde la API: esta tupla es la fuente
# autoritativa y `sembrar_articulos()` sincroniza los textos ya existentes.
ARTICULOS_BASE = (
  ("20", "No portar el traje escolar", NivelGravedad.leve),
  ("21", "No llevar correctamente el uniforme", NivelGravedad.leve),
  ("22", "Uso de gorras", NivelGravedad.leve),
  (
    "23",
    "Usar el uniforme fuera del horario de clase en lugares públicos",
    NivelGravedad.leve,
  ),
  ("24", "Apariencia extravagante", NivelGravedad.leve),
  ("25", "Cambiarse el uniforme dentro del plantel", NivelGravedad.leve),
  (
    "26",
    "Permanecer en la calle al inicio o final de clases prolongadamente",
    NivelGravedad.leve,
  ),
  (
    "32",
    "Acceso a la institución en compañía de extraños a la misma",
    NivelGravedad.leve,
  ),
  (
    "33",
    "Permanencia en la institución fuera del horario de clase",
    NivelGravedad.leve,
  ),
  ("36 y 37", "No justificar la inasistencia", NivelGravedad.leve),
  ("38", "Retardos", NivelGravedad.leve),
  ("39", "Ensuciar o desordenar el aula o áreas de la institución", NivelGravedad.leve),
  ("41", "Rayar mesas, sillas, paredes, etc.", NivelGravedad.leve),
  (
    "48",
    "Traer y/o usar cualquier elemento distractor del proceso educativo",
    NivelGravedad.leve,
  ),
  (
    "53",
    "Consumir chicles, alimentos o bebidas en horas de clases",
    NivelGravedad.leve,
  ),
  (
    "56",
    "Uso de vocabulario o gestos inadecuados, distractores u ofensivos",
    NivelGravedad.leve,
  ),
  ("58", "Permanecer fuera del aula de clase sin autorización", NivelGravedad.leve),
  ("66", "Vender cualquier tipo de mercancías sin autorización", NivelGravedad.leve),
  ("68", "Cualquier sanción leve no señalada en este reglamento", NivelGravedad.leve),
  (
    "70",
    "Incumplir con los deberes escolares académicos injustificadamente",
    NivelGravedad.leve,
  ),
  (
    "72",
    "Olvidar material de trabajo necesario en las actividades escolares",
    NivelGravedad.leve,
  ),
  ("74", "Obviar o falsificar información a su representante", NivelGravedad.leve),
  ("76", "Deshonestidad en la elaboración de evaluaciones", NivelGravedad.leve),
  ("79", "Incumplir con la función de semanero", NivelGravedad.leve),
  ("80", "Conversaciones ajenas a la clase en horas de clase", NivelGravedad.leve),
  ("27", "Retirarse del instituto sin autorización", NivelGravedad.grave),
  ("28", "Desorden al formarse", NivelGravedad.grave),
  ("29", "No entonar el himno o irrespetar el lunes cívico", NivelGravedad.grave),
  ("30", "Indisciplina en el aula o al esperar al docente", NivelGravedad.grave),
  ("31", "Salida del aula en desorden", NivelGravedad.grave),
  (
    "40",
    "Dañar o extraviar cualquier bien o inmueble de la institución",
    NivelGravedad.grave,
  ),
  ("42", "Forzar gabinetes o armarios de la institución", NivelGravedad.grave),
  (
    "43",
    "Dañar o darle mal uso a cualquier elemento del ambiente",
    NivelGravedad.grave,
  ),
  (
    "44",
    "Irrespetar los derechos y garantías de los demás, ya sea por medio de agresión verbal, física, gestual o escrita",
    NivelGravedad.grave,
  ),
  ("45", "Calumniar o desprestigiar la imagen de los demás", NivelGravedad.grave),
  ("49", "Introducir al plantel impresos pornográficos y afines", NivelGravedad.grave),
  (
    "50",
    "Introducir y/o consumir cigarrillos, cigarrillos electrónicos, derivados del tabaco o cualquier otro tipo de droga adictiva",
    NivelGravedad.grave,
  ),
  (
    "51",
    "Introducir y/o consumir bebidas alcohólicas o sustancias psicotrópicas",
    NivelGravedad.grave,
  ),
  (
    "52",
    "Introducir armamento de cualquier naturaleza a la institución",
    NivelGravedad.grave,
  ),
  ("54", "Hacer escenas románticas portando el uniforme", NivelGravedad.grave),
  ("55", "Apropiarse, esconder o dañar propiedad ajena", NivelGravedad.grave),
  (
    "57",
    "Insubordinación o desobediencia hacia directivos o docentes",
    NivelGravedad.grave,
  ),
  ("59", "Indisciplina cuando el profesor no ha llegado", NivelGravedad.grave),
  (
    "60",
    "Indisciplina a la hora del receso sin acatar órdenes del docente",
    NivelGravedad.grave,
  ),
  ("61", "Indisciplina en la cantina", NivelGravedad.grave),
  ("63", "Fomentar o involucrarse en peleas portando el uniforme", NivelGravedad.grave),
  (
    "65",
    "Extraviar, rayar o falsificar firmas o información en el diario de clases y/o su carpeta correspondiente",
    NivelGravedad.grave,
  ),
  ("67", "Echar pica-pica a personas o inmuebles", NivelGravedad.grave),
  ("68", "Cualquier sanción grave no señalada en este reglamento", NivelGravedad.grave),
  (
    "69",
    "Indisciplina o conductas inadecuadas en los medios de transporte portando el uniforme",
    NivelGravedad.grave,
  ),
  (
    "71 y 75",
    "Incumplir con el entrenamiento deportivo injustificadamente",
    NivelGravedad.grave,
  ),
  ("77", "Provocar desórdenes graves durante las evaluaciones", NivelGravedad.grave),
)


def sembrar_grados(session: Session) -> int:
  """Crea los grados que falten y devuelve cuántos se insertaron.

  La comprobación incluye los grados dados de baja para no resucitar
  un catálogo que el administrador retiró deliberadamente.
  """
  creados = 0

  for numero, nombre, nivel in GRADOS_BASE:
    existente = session.exec(select(Grados).where(Grados.numero == numero)).first()

    if existente is not None:
      continue

    session.add(Grados(numero=numero, nombre=nombre, nivel=nivel))
    creados += 1

  return creados


def sembrar_bloques(session: Session) -> int:
  """Crea los tramos de la jornada que falten y devuelve cuántos insertó."""
  creados = 0

  for orden, numero, nombre, tipo, hora_inicio, hora_fin in BLOQUES_BASE:
    existente = session.exec(
      select(BloquesHorarios).where(BloquesHorarios.orden == orden)
    ).first()

    if existente is not None:
      continue

    session.add(
      BloquesHorarios(
        orden=orden,
        numero=numero,
        nombre=nombre,
        tipo=tipo,
        hora_inicio=hora_inicio,
        hora_fin=hora_fin,
      )
    )
    creados += 1

  return creados


def sembrar_articulos(session: Session) -> int:
  """Crea los artículos que falten y sincroniza el texto de los existentes.

  Como el catálogo es de solo lectura desde la API, `ARTICULOS_BASE` es la
  fuente autoritativa. Si un texto cambió (por ejemplo, una errata corregida),
  la siguiente siembra actualiza la fila en lugar de dejarla desactualizada.
  """
  existentes = {
    (articulo.numero, articulo.gravedad): articulo
    for articulo in session.exec(select(Articulos))
  }
  creados = 0

  for numero, texto, gravedad in ARTICULOS_BASE:
    articulo = existentes.get((numero, gravedad))

    if articulo is None:
      session.add(Articulos(numero=numero, texto=texto, gravedad=gravedad))
      creados += 1
      continue

    if articulo.texto != texto:
      articulo.texto = texto
      session.add(articulo)

  return creados


def sembrar_datos(session: Session) -> tuple[int, int, int]:
  """Ejecuta toda la semilla institucional y confirma la transacción.

  Devuelve (grados creados, bloques creados, artículos creados) para informar
  cuántos registros nuevos se insertaron en cada arranque.
  """
  grados = sembrar_grados(session)
  bloques = sembrar_bloques(session)
  articulos = sembrar_articulos(session)
  session.commit()
  return grados, bloques, articulos
