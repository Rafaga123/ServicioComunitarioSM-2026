<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted } from 'vue'
import {
  ArrowDownTrayIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MagnifyingGlassIcon,
  PlusIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import {
  listarDocentes,
  listarTodosDocentes,
  crearDocente,
  actualizarDocente,
  eliminarDocente,
} from '../services/docentes'
import {
  listarRepresentantes,
  listarTodosRepresentantes,
  crearRepresentante,
  actualizarRepresentante,
  eliminarRepresentante,
} from '../services/representantes'
import {
  listarEstudiantes,
  listarTodosEstudiantes,
  crearEstudiante,
  actualizarEstudiante,
  eliminarEstudiante,
} from '../services/estudiantes'
import { listarTodosGrados } from '../services/grados'
import {
  listarAsignaturas,
  listarTodasAsignaturas,
  crearAsignatura,
  actualizarAsignatura,
  eliminarAsignatura,
  vincularDocente,
  desvincularDocente,
} from '../services/asignaturas'
import {
  listarSecciones,
  listarTodasSecciones,
  actualizarSeccion,
  LETRAS_POR_FORMATO,
  formatoSecciones,
  crearFormatoSecciones,
  eliminarFormatoSecciones,
} from '../services/secciones'
import { clasificarDependenciasSecciones } from '../services/dependencias'
import { listarPeriodos, obtenerPeriodoActivo } from '../services/periodos'
import { obtenerResumenGestion } from '../services/gestion'
import {
  listarHorarios,
  listarTodosHorarios,
  crearHorario,
  actualizarHorario,
  eliminarHorario,
  listarBloquesAcademicos,
  listarBloquesHorarios,
  listarHorarioSemana,
} from '../services/horarios'
import { useRecursoPaginado } from '@/composables/useRecursoPaginado'
import SeccionesTabla from '@/components/gestion-academica/SeccionesTabla.vue'
import RepresentantesTabla from '@/components/gestion-academica/RepresentantesTabla.vue'
import EstudiantesTabla from '@/components/gestion-academica/EstudiantesTabla.vue'
import AsignaturasTabla from '@/components/gestion-academica/AsignaturasTabla.vue'
import DocentesTabla from '@/components/gestion-academica/DocentesTabla.vue'
import HorarioGrilla from '@/components/gestion-academica/HorarioGrilla.vue'
import PeriodosPanel from '@/components/gestion-academica/PeriodosPanel.vue'
import {
  exportarListadoGeneral,
  exportarListadoHorarios,
} from '@/services/listados'
import {
  dias,
  norm,
  nomPersona,
  nomEst,
  nomDocente,
  diaNombre,
} from '@/components/gestion-academica/helpers'
import {
  esAdministrador,
  nivelActual,
  etiquetaNivel,
  puedeEditarGestion,
  NIVELES,
} from '@/services/auth'
import {
  card,
  inp,
  lbl,
  btnP,
  btnS,
  tag,
  nada,
  aviso2,
  btnPag,
  sinRes,
} from '@/components/gestion-academica/estilos'

// Uso en el layout:  <GestionAcademicaView tab-inicial="estudiantes" />
// Valores de tab-inicial: secciones | representantes | estudiantes | asignaturas | docentes | horarios
const props = defineProps({
  tabInicial: { type: String, default: 'secciones' },
})

// Secretaría y Coordinador entran en modo consulta: ven los listados, pero no
// pueden crear, editar ni eliminar. Es el mismo criterio que aplica el backend.
const puedeGestionar = puedeEditarGestion
const soloLectura = computed(() => !puedeGestionar.value)

// ───────────── Catálogos ─────────────
// Registros por página (el backend acepta size de 1 a 100)
const POR_PAGINA = 10

// El orden respeta la jerarquía de datos: las secciones son la base de
// estudiantes y horarios; el resto se muestra por relevancia.
const tabs = [
  { id: 'secciones', label: 'Secciones', nuevo: 'Nueva sección', singular: 'sección', plural: 'secciones' },
  { id: 'estudiantes', label: 'Estudiantes', nuevo: 'Nuevo estudiante', singular: 'estudiante' },
  { id: 'representantes', label: 'Representantes', nuevo: 'Nuevo representante', singular: 'representante' },
  { id: 'asignaturas', label: 'Asignaturas', nuevo: 'Nueva asignatura', singular: 'asignatura' },
  { id: 'docentes', label: 'Docentes', nuevo: 'Nuevo docente', singular: 'docente' },
  { id: 'horarios', label: 'Horarios', nuevo: 'Nuevo horario', singular: 'horario' },,
  { id: 'periodos', label: 'Períodos', nuevo: 'Nuevo período', singular: 'período', soloAdmin: true },
]

// Asignaturas y horarios son datos de Liceo. Cualquier cuenta de Escuela
// (Secretaría o Coordinador, edite o no) no debe ver esas pestañas; el
// administrador, sin nivel propio, sigue viéndolas todas.
const esNivelEscuela = computed(
  () => !esAdministrador.value && nivelActual.value === NIVELES.ESCUELA,
)
const tabsVisibles = computed(() => {
  let lista = tabs
  if (esNivelEscuela.value) {
    lista = lista.filter((t) => t.id !== 'asignaturas' && t.id !== 'horarios')
  }
  if (!esAdministrador.value) {
    lista = lista.filter((t) => !t.soloAdmin)
  }
  return lista
})

// Navegación con flechas/Home/End entre pestañas (patrón ARIA de tablist).
const moverTab = (evento, id) => {
  const teclas = ['ArrowLeft', 'ArrowRight', 'Home', 'End']
  if (!teclas.includes(evento.key)) return
  evento.preventDefault()
  const lista = tabsVisibles.value
  const indice = lista.findIndex((t) => t.id === id)
  if (indice < 0) return
  let destino = indice
  if (evento.key === 'ArrowLeft') destino = (indice - 1 + lista.length) % lista.length
  else if (evento.key === 'ArrowRight') destino = (indice + 1) % lista.length
  else if (evento.key === 'Home') destino = 0
  else if (evento.key === 'End') destino = lista.length - 1
  const nuevo = lista[destino]?.id
  if (!nuevo) return
  tab.value = nuevo
  nextTick(() => document.getElementById(`tab-${nuevo}`)?.focus())
}

const placeholders = {
  secciones: 'Buscar por grado, letra, nivel o docente titular',
  representantes: 'Buscar por nombre o apellido',
  estudiantes: 'Buscar por nombre, apellido o cédula',
  asignaturas: 'Buscar por nombre de la asignatura',
  docentes: 'Buscar por nombre o cédula',
  horarios: 'Buscar por sección, día, bloque o asignatura',
}
const vacios = {
  secciones: { titulo: 'Aún no hay secciones registradas', texto: 'Crea las secciones por grado/año y letra para poder registrar estudiantes y armar los horarios.', boton: 'Registrar sección' },
  representantes: { titulo: 'Aún no hay representantes registrados', texto: 'Registra a los representantes para poder vincularlos con sus estudiantes.', boton: 'Registrar representante' },
  estudiantes: { titulo: 'Aún no hay estudiantes registrados', texto: 'Cuando registres estudiantes aparecerán aquí con su grado, sección y representantes.', boton: 'Registrar estudiante' },
  asignaturas: { titulo: 'Aún no hay asignaturas registradas', texto: 'Crea las asignaturas para poder asignarlas a docentes y armar los horarios.', boton: 'Registrar asignatura' },
  docentes: { titulo: 'Aún no hay docentes registrados', texto: 'Registra a los docentes con su cédula para poder asignarles asignaturas y horarios.', boton: 'Registrar docente' },
  horarios: { titulo: 'Aún no hay horarios registrados', texto: 'Necesitas secciones de Liceo, asignaturas y bloques académicos para armar el horario por bloques.', boton: 'Registrar horario' },
}

const tab = ref(
  tabsVisibles.value.some((t) => t.id === props.tabInicial) ? props.tabInicial : 'secciones',
)
const tabActual = computed(() => tabsVisibles.value.find((t) => t.id === tab.value))

// Docentes y representantes son directorios generales que no se filtran por
// período lectivo en el backend. Se deshabilita el selector superior en ambas
// pestañas manteniendo el período seleccionado en memoria para las insignias.
const periodoDeshabilitado = computed(
  () => tab.value === 'docentes' || tab.value === 'representantes' || tab.value === 'periodos',
)

// ───────────── Datos ─────────────
const datos = reactive({ secciones: [], representantes: [], estudiantes: [], asignaturas: [], docentes: [], horarios: [] })

const nivelFiltro = ref(esAdministrador.value ? '' : (nivelActual.value ?? ''))
const periodoSeleccionado = ref('')
const filtroAnio = ref('')
const filtroSeccion = ref('')

let ajustandoFiltros = false
const reiniciarFiltrosEstudiantes = () => {
  ajustandoFiltros = true
  filtroAnio.value = ''
  filtroSeccion.value = ''
  nextTick(() => { ajustandoFiltros = false })
}
const nivelConsulta = computed(() =>
  esAdministrador.value ? nivelFiltro.value : (nivelActual.value ?? ''),
)
const alcanceNivel = computed(() =>
  nivelConsulta.value ? etiquetaNivel(nivelConsulta.value) : 'todos los niveles',
)

const vacioTitulo = computed(() => {
  if (tab.value === 'secciones' && periodoSeleccionado.value) {
    return `No hay secciones en ${alcanceNivel.value} · ${periodoSeleccionado.value}`
  }
  if (tab.value === 'asignaturas' && periodoSeleccionado.value) {
    return `No hay asignaturas en ${alcanceNivel.value} · ${periodoSeleccionado.value}`
  }
  if (!nivelConsulta.value) return vacios[tab.value].titulo
  if (tab.value === 'representantes') return `No hay representantes en ${alcanceNivel.value}`
  if (tab.value === 'estudiantes') return `No hay estudiantes en ${alcanceNivel.value}`
  if (tab.value === 'secciones') return `No hay secciones en ${alcanceNivel.value}`
  return vacios[tab.value].titulo
})
const vacioTexto = computed(() => {
  if (soloLectura.value) {
    return `No hay ${tabActual.value.label.toLowerCase()} disponibles para tu nivel.`
  }
  if (tab.value === 'secciones' && periodoSeleccionado.value) {
    return `Registra una sección para el período ${periodoSeleccionado.value} en ese nivel o cambia los filtros.`
  }
  if (tab.value === 'asignaturas' && periodoSeleccionado.value) {
    return `Las asignaturas solo se registran en grados de Liceo para el período ${periodoSeleccionado.value}. Cambia el filtro de nivel o de período.`
  }
  if (!nivelConsulta.value) return vacios[tab.value].texto
  if (tab.value === 'representantes') {
    return 'Solo aparecen representantes con estudiantes activos en ese nivel.'
  }
  if (tab.value === 'estudiantes') {
    if (filtroAnio.value || filtroSeccion.value) {
      return 'No hay estudiantes para el año o sección seleccionados. Cambia los filtros.'
    }
    return 'Registra un estudiante en ese nivel o cambia el filtro de nivel.'
  }
  return vacios[tab.value].texto
})

const sustantivo = computed(() => {
  const { singular, plural } = tabActual.value
  return { uno: singular, varios: plural ?? `${singular}s` }
})

const docentes = useRecursoPaginado({
  listar: listarDocentes,
  listarTodos: listarTodosDocentes,
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.docentes = items },
  porDefecto: POR_PAGINA,
})
const secciones = useRecursoPaginado({
  listar: (args) => listarSecciones({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  listarTodos: (args) => listarTodasSecciones({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.secciones = items },
  porDefecto: 100,
})
const representantes = useRecursoPaginado({
  listar: listarRepresentantes,
  listarTodos: listarTodosRepresentantes,
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.representantes = items },
  porDefecto: POR_PAGINA,
})
const estudiantes = useRecursoPaginado({
  listar: (args) => listarEstudiantes({
    ...args,
    idGrado: filtroSeccion.value ? undefined : (filtroAnio.value || undefined),
    idSeccion: filtroSeccion.value || undefined,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  listarTodos: (args) => listarTodosEstudiantes({
    ...args,
    idGrado: filtroSeccion.value ? undefined : (filtroAnio.value || undefined),
    idSeccion: filtroSeccion.value || undefined,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.estudiantes = items },
  porDefecto: POR_PAGINA,
})
const asignaturas = useRecursoPaginado({
  listar: (args) => listarAsignaturas({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  listarTodos: (args) => listarTodasAsignaturas({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.asignaturas = items },
  porDefecto: POR_PAGINA,
})
const horarios = useRecursoPaginado({
  listar: (args) => listarHorarios({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  listarTodos: (args) => listarTodosHorarios({
    ...args,
    periodoLectivo: periodoSeleccionado.value || undefined,
  }),
  getNivel: () => nivelConsulta.value,
  asignar: (items) => { datos.horarios = items },
  porDefecto: POR_PAGINA,
})

const docentesApi = docentes.estado
const seccionesApi = secciones.estado
const representantesApi = representantes.estado
const estudiantesApi = estudiantes.estado
const asignaturasApi = asignaturas.estado
const horariosApi = horarios.estado
const cargarDocentes = docentes.cargar
const cargarTodosDocentes = docentes.cargarTodos
const cargarSecciones = secciones.cargar
const cargarTodosSecciones = secciones.cargarTodos
const cargarRepresentantes = representantes.cargar
const cargarTodosRepresentantes = representantes.cargarTodos
const cargarEstudiantes = estudiantes.cargar
const cargarTodosEstudiantes = estudiantes.cargarTodos
const cargarAsignaturas = asignaturas.cargar
const cargarTodosAsignaturas = asignaturas.cargarTodos
const cargarHorarios = horarios.cargar
const cargarTodosHorariosApi = horarios.cargarTodos

// Conteos globales para las insignias de las pestañas.
const resumen = reactive({ datos: null, liceo: null, cargando: false, error: '' })
let resumenSolicitud = 0
const cargarResumen = async () => {
  const solicitud = ++resumenSolicitud
  resumen.cargando = true
  resumen.error = ''
  const nivel = nivelConsulta.value || undefined
  const periodoLectivo = periodoSeleccionado.value || undefined
  try {
    const [datos, liceo] = await Promise.all([
      obtenerResumenGestion({ nivel, periodoLectivo }),
      esAdministrador.value && nivel === NIVELES.ESCUELA
        ? obtenerResumenGestion({ nivel: NIVELES.LICEO, periodoLectivo })
        : Promise.resolve(null),
    ])
    if (solicitud === resumenSolicitud) {
      resumen.datos = datos
      resumen.liceo = liceo
    }
  } catch (error) {
    if (solicitud !== resumenSolicitud) return
    resumen.datos = null
    resumen.liceo = null
    resumen.error = error?.message || 'No se pudo cargar el resumen de gestión.'
  } finally {
    if (solicitud === resumenSolicitud) resumen.cargando = false
  }
}
watch(nivelConsulta, () => {
  resumen.datos = null
  resumen.liceo = null
  cargarResumen()
})
watch(
  () => [
    seccionesApi.total,
    docentesApi.total,
    representantesApi.total,
    estudiantesApi.total,
    asignaturasApi.total,
    horariosApi.total,
  ],
  () => { cargarResumen() },
)

watch(periodoSeleccionado, () => {
  reiniciarFiltrosEstudiantes()
  cargarResumen()
  invalidarCatalogoHorarios()
  if (catalogos.periodoCargado !== periodoSeleccionado.value) cargarCatalogos()
  if (tab.value === 'estudiantes' && estudiantesApi.cargado) {
    recargarEstudiantesPorFiltro()
  }
  if (tab.value === 'representantes') {
    cargarEstudiantesReps()
  }
  if (tab.value === 'secciones' && seccionesApi.cargado) {
    pagina.secciones = 1
    secciones.reiniciar()
    recargarTab()
  }
  if (tab.value === 'asignaturas' && asignaturasApi.cargado) {
    pagina.asignaturas = 1
    asignaturas.reiniciar()
    recargarTab()
  }
  if (tab.value === 'horarios' && horariosApi.cargado) {
    pagina.horarios = 1
    horarios.reiniciar()
    recargarTab()
  }
})

// ───────────── Catálogos del formulario ─────────────
const catalogos = reactive({
  grados: [],
  secciones: [],
  periodos: [],
  periodoActivo: null,
  periodoCargado: '',
  cargando: false,
  error: '',
})

const cargarCatalogos = async () => {
  catalogos.cargando = true
  catalogos.error = ''
  const periodoPedido = periodoSeleccionado.value || undefined
  try {
    const nivel = nivelConsulta.value || undefined
    const [grados, secciones, periodo] = await Promise.all([
      listarTodosGrados({ nivel }),
      listarTodasSecciones({ nivel, periodoLectivo: periodoPedido }),
      obtenerPeriodoActivo({ nivel }),
    ])
    catalogos.grados = grados.items
    catalogos.secciones = secciones.items
    catalogos.periodos = periodo ? [periodo] : []
    if (puedeGestionar.value) {
      try {
        catalogos.periodos = await listarPeriodos({ nivel })
      } catch {
        // El backend todavía no autoriza el listado completo al coordinador.
      }
    }
    catalogos.periodoActivo = periodo
    if (periodo && !periodoSeleccionado.value) periodoSeleccionado.value = periodo.anio
    catalogos.periodoCargado = periodoSeleccionado.value
  } catch (error) {
    catalogos.error = error?.message || 'No se pudieron cargar los grados, las secciones o los períodos.'
  } finally {
    catalogos.cargando = false
  }
}

const seccionesDelPeriodo = computed(() => {
  const anio = Number(periodoSeleccionado.value)
  return catalogos.secciones.filter(
    (s) => !anio || Number(s.periodoLectivo) === anio,
  )
})
const gradosFiltro = computed(() => {
  const ids = new Set(seccionesDelPeriodo.value.map((s) => Number(s.idGrado)))
  return catalogos.grados.filter((g) => {
    const nivelOk = !nivelConsulta.value || g.nivel === nivelConsulta.value
    return nivelOk && ids.has(Number(g.id))
  })
})
const seccionesFiltro = computed(() => {
  const anio = Number(filtroAnio.value)
  return seccionesDelPeriodo.value.filter((s) => {
    const nivelOk = !nivelConsulta.value || s.nivel === nivelConsulta.value
    return nivelOk && (!anio || Number(s.idGrado) === anio)
  })
})
const resumenFiltrosEstudiantes = computed(() => {
  if (tab.value !== 'estudiantes') return alcanceNivel.value
  const partes = []
  const seccion = filtroSeccion.value
    ? seccionesFiltro.value.find((s) => s.id === Number(filtroSeccion.value))
    : null
  const grado = filtroAnio.value
    ? gradosFiltro.value.find((g) => g.id === Number(filtroAnio.value))
    : null
  const nivelInferido = seccion?.nivel || grado?.nivel || ''
  const alcance = nivelConsulta.value || !nivelInferido
    ? alcanceNivel.value
    : etiquetaNivel(nivelInferido)
  if (seccion) {
    partes.push(etiquetaSeccionGrilla(seccion))
  } else if (grado) {
    partes.push(grado.nombre)
  }
  return partes.length ? `${alcance} · ${partes.join(' · ')}` : alcance
})

const repsFormulario = reactive({ items: [], listo: false, cargando: false, error: '' })
const cargarRepsFormulario = async () => {
  if (repsFormulario.cargando) return
  repsFormulario.cargando = true
  repsFormulario.error = ''
  try {
    const { items } = await listarTodosRepresentantes()
    repsFormulario.items = items
    repsFormulario.listo = true
  } catch (error) {
    repsFormulario.error = error?.message || 'No se pudieron cargar los representantes.'
  } finally {
    repsFormulario.cargando = false
  }
}
const invalidarRepsFormulario = () => {
  repsFormulario.items = []
  repsFormulario.listo = false
}

const estudiantesReps = reactive({ items: [], cargando: false, error: '' })
let solicitudEstudiantesReps = 0
const cargarEstudiantesReps = async () => {
  const solicitud = ++solicitudEstudiantesReps
  estudiantesReps.cargando = true
  estudiantesReps.error = ''
  try {
    const { items } = await listarTodosEstudiantes({
      nivel: nivelConsulta.value || undefined,
    })
    if (solicitud !== solicitudEstudiantesReps) return
    estudiantesReps.items = items
  } catch (error) {
    if (solicitud !== solicitudEstudiantesReps) return
    estudiantesReps.items = []
    estudiantesReps.error =
      error?.message || 'No se pudieron cargar los estudiantes de los representantes.'
  } finally {
    if (solicitud === solicitudEstudiantesReps) estudiantesReps.cargando = false
  }
}

const titulares = reactive({ items: [], listo: false, cargando: false, error: '' })
const cargarTitulares = async () => {
  if (titulares.cargando) return
  titulares.cargando = true
  titulares.error = ''
  try {
    const { items } = await listarTodosDocentes({ nivel: 'ESCUELA' })
    titulares.items = items
    titulares.listo = true
  } catch (error) {
    titulares.error = error?.message || 'No se pudieron cargar los docentes de Escuela.'
  } finally {
    titulares.cargando = false
  }
}
const invalidarTitulares = () => {
  titulares.items = []
  titulares.listo = false
}

const catalogoAsignaturas = reactive({
  docentes: [],
  grados: [],
  listo: false,
  cargando: false,
  error: '',
})
const cargarCatalogoAsignaturas = async () => {
  if (catalogoAsignaturas.cargando) return
  catalogoAsignaturas.cargando = true
  catalogoAsignaturas.error = ''
  try {
    const [docentes, grados] = await Promise.all([
      listarTodosDocentes({ nivel: 'LICEO' }),
      listarTodosGrados({ nivel: 'LICEO' }),
    ])
    catalogoAsignaturas.docentes = docentes.items
    catalogoAsignaturas.grados = grados.items
    catalogoAsignaturas.listo = true
  } catch (error) {
    catalogoAsignaturas.error = error?.message || 'No se pudo cargar el catálogo de Liceo.'
  } finally {
    catalogoAsignaturas.cargando = false
  }
}
const invalidarCatalogoAsignaturas = () => {
  catalogoAsignaturas.docentes = []
  catalogoAsignaturas.grados = []
  catalogoAsignaturas.listo = false
}

// ───────────── Vista de Horarios: grilla semanal ─────────────
const seccionGrilla = ref(null)
const bloquesGrilla = reactive({ items: [], listo: false, cargando: false, error: '' })
const semanaGrilla = reactive({ items: [], seccionId: null, cargando: false, error: '' })
let solicitudSemana = 0

const seccionesLiceo = ref([])
const seccionesGrillaCargadas = ref(false)
const seccionesGrillaCargando = ref(false)
const seccionesGrillaError = ref('')
let solicitudSeccionesGrilla = 0
const seccionesGrilla = computed(() =>
  seccionesLiceo.value
    .filter(
      (s) =>
        !periodoSeleccionado.value ||
        Number(s.periodoLectivo) === Number(periodoSeleccionado.value),
    )
    .sort(
      (a, b) =>
        (Number(a.gradoNumero) || 0) - (Number(b.gradoNumero) || 0) ||
        String(a.letra ?? '').localeCompare(String(b.letra ?? '')),
    ),
)

const cargarSeccionesGrilla = async () => {
  const solicitud = ++solicitudSeccionesGrilla
  seccionesGrillaCargando.value = true
  seccionesGrillaError.value = ''
  try {
    const { items } = await listarTodasSecciones({
      nivel: 'LICEO',
      periodoLectivo: periodoSeleccionado.value || undefined,
    })
    if (solicitud !== solicitudSeccionesGrilla) return
    seccionesLiceo.value = items
    seccionesGrillaCargadas.value = true
  } catch (error) {
    if (solicitud !== solicitudSeccionesGrilla) return
    seccionesLiceo.value = []
    seccionesGrillaError.value =
      error?.message || 'No se pudieron cargar las secciones de Liceo.'
  } finally {
    if (solicitud === solicitudSeccionesGrilla) seccionesGrillaCargando.value = false
  }
}

const etiquetaSeccionGrilla = (s) =>
  `${s.gradoNombre || (s.gradoNumero ? `${s.gradoNumero}° Año` : 'Grado')} · Sección ${s.letra}`

const elegirSeccionGrilla = (valor) => {
  seccionGrilla.value =
    seccionesGrilla.value.find((s) => s.id === Number(valor)) ?? null
}

const cargarBloquesGrilla = async () => {
  if (bloquesGrilla.cargando) return
  bloquesGrilla.cargando = true
  bloquesGrilla.error = ''
  try {
    bloquesGrilla.items = await listarBloquesHorarios()
    bloquesGrilla.listo = true
  } catch (error) {
    bloquesGrilla.error = error?.message || 'No se pudieron cargar los bloques horarios.'
  } finally {
    bloquesGrilla.cargando = false
  }
}

const cargarSemanaGrilla = async () => {
  const seccion = seccionGrilla.value
  if (!seccion) {
    solicitudSemana += 1
    semanaGrilla.items = []
    semanaGrilla.seccionId = null
    semanaGrilla.cargando = false
    semanaGrilla.error = ''
    return
  }

  const solicitud = ++solicitudSemana
  semanaGrilla.cargando = true
  semanaGrilla.error = ''
  try {
    const { items } = await listarHorarioSemana({
      idSeccion: seccion.id,
      periodoLectivo: seccion.periodoLectivo || periodoSeleccionado.value || undefined,
    })
    if (solicitud !== solicitudSemana) return
    semanaGrilla.items = items
    semanaGrilla.seccionId = seccion.id
  } catch (error) {
    if (solicitud !== solicitudSemana) return
    semanaGrilla.items = []
    semanaGrilla.error = error?.message || 'No se pudo cargar el horario de la sección.'
  } finally {
    if (solicitud === solicitudSemana) semanaGrilla.cargando = false
  }
}

const recargarGrilla = () => {
  cargarSeccionesGrilla()
  cargarBloquesGrilla()
  if (seccionGrilla.value) cargarSemanaGrilla()
}

watch(seccionesGrilla, (lista) => {
  if (!seccionesGrillaCargadas.value) return
  if (seccionGrilla.value && !lista.some((s) => s.id === seccionGrilla.value.id)) {
    seccionGrilla.value = null
  }
})

watch(seccionGrilla, () => {
  if (tab.value === 'horarios') cargarSemanaGrilla()
})

watch(periodoSeleccionado, () => {
  if (tab.value !== 'horarios') return
  if (
    seccionGrilla.value &&
    Number(seccionGrilla.value.periodoLectivo) !== Number(periodoSeleccionado.value)
  ) {
    seccionGrilla.value = null
  }
  cargarSeccionesGrilla()
  if (seccionGrilla.value) cargarSemanaGrilla()
})

const catalogoHorarios = reactive({
  secciones: [],
  asignaturas: [],
  bloques: [],
  horarios: [],
  listo: false,
  cargando: false,
  error: '',
})
let promesaCatalogoHorarios = null
let versionCatalogoHorarios = 0
const cargarCatalogoHorarios = () => {
  if (!puedeGestionar.value) return Promise.resolve()
  if (catalogoHorarios.listo) return Promise.resolve()
  if (promesaCatalogoHorarios) return promesaCatalogoHorarios

  const version = versionCatalogoHorarios
  catalogoHorarios.cargando = true
  catalogoHorarios.error = ''
  promesaCatalogoHorarios = (async () => {
    try {
      const [secciones, asignaturas, bloques, todos] = await Promise.all([
        listarTodasSecciones({
          nivel: 'LICEO',
          periodoLectivo: periodoSeleccionado.value || undefined,
        }),
        listarTodasAsignaturas({
          nivel: 'LICEO',
          periodoLectivo: periodoSeleccionado.value || undefined,
        }),
        listarBloquesAcademicos(),
        listarTodosHorarios({
          periodoLectivo: periodoSeleccionado.value || undefined,
        }),
      ])
      if (version !== versionCatalogoHorarios) return
      catalogoHorarios.secciones = secciones.items
      catalogoHorarios.asignaturas = asignaturas.items
      catalogoHorarios.bloques = bloques
      catalogoHorarios.horarios = todos.items
      catalogoHorarios.listo = true
    } catch (error) {
      if (version === versionCatalogoHorarios) {
        catalogoHorarios.error = error?.message || 'No se pudo cargar el catálogo de horarios.'
      }
    } finally {
      catalogoHorarios.cargando = false
      promesaCatalogoHorarios = null
    }
  })()
  return promesaCatalogoHorarios
}
const invalidarCatalogoHorarios = () => {
  versionCatalogoHorarios += 1
  catalogoHorarios.secciones = []
  catalogoHorarios.asignaturas = []
  catalogoHorarios.bloques = []
  catalogoHorarios.horarios = []
  catalogoHorarios.listo = false
}

const apiTab = computed(() =>
  ({
    secciones: seccionesApi,
    docentes: docentesApi,
    representantes: representantesApi,
    estudiantes: estudiantesApi,
    asignaturas: asignaturasApi,
    horarios: horariosApi,
  }[tab.value] ?? null),
)

const cargarTab = (paginaSolicitada) => {
  if (tab.value === 'secciones') return cargarSecciones(paginaSolicitada)
  if (tab.value === 'docentes') return cargarDocentes(paginaSolicitada)
  if (tab.value === 'representantes') return cargarRepresentantes(paginaSolicitada)
  if (tab.value === 'estudiantes') return cargarEstudiantes(paginaSolicitada)
  if (tab.value === 'asignaturas') return cargarAsignaturas(paginaSolicitada)
  if (tab.value === 'horarios') return cargarHorarios(paginaSolicitada)
}
const cargarTodosTab = () => {
  if (tab.value === 'secciones') return cargarTodosSecciones()
  if (tab.value === 'docentes') return cargarTodosDocentes()
  if (tab.value === 'representantes') return cargarTodosRepresentantes()
  if (tab.value === 'estudiantes') return cargarTodosEstudiantes()
  if (tab.value === 'asignaturas') return cargarTodosAsignaturas()
  if (tab.value === 'horarios') return cargarTodosHorariosApi()
}
const recargarTab = () =>
  filtrando.value ? cargarTodosTab() : cargarTab(apiTab.value?.page ?? 1)

const refrescarAsignaturas = () => {
  invalidarCatalogoHorarios()
  return asignaturas.refrescar({ conTodos: filtrando.value })
}
const refrescarDocentes = () => {
  invalidarTitulares()
  invalidarCatalogoAsignaturas()
  invalidarCatalogoHorarios()
  return docentes.refrescar({ conTodos: filtrando.value })
}
const refrescarSecciones = async () => {
  invalidarCatalogoHorarios()
  await Promise.all([
    cargarCatalogos(),
    secciones.refrescar({ conTodos: filtrando.value }),
  ])
}
const refrescarRepresentantes = () => {
  invalidarRepsFormulario()
  return representantes.refrescar({ conTodos: filtrando.value })
}
const refrescarEstudiantes = () =>
  estudiantes.refrescar({ conTodos: filtrando.value })
const refrescarHorarios = () => {
  invalidarCatalogoHorarios()
  const tareas = [horarios.refrescar({ conTodos: filtrando.value })]
  if (tab.value === 'horarios' && seccionGrilla.value) {
    tareas.push(cargarSemanaGrilla())
  }
  return Promise.all(tareas)
}

onMounted(async () => {
  cargarResumen()
  await cargarCatalogos()
  const enHorarios = tab.value === 'horarios'
  if (apiTab.value && !enHorarios) cargarTab(1)
  if (enHorarios) {
    cargarSeccionesGrilla()
    cargarBloquesGrilla()
    if (seccionGrilla.value) cargarSemanaGrilla()
  }
  if (puedeGestionar.value) {
    if (tab.value === 'estudiantes') cargarRepsFormulario()
    if (tab.value === 'secciones') cargarTitulares()
    if (tab.value === 'asignaturas') cargarCatalogoAsignaturas()
  }
  if (tab.value === 'representantes') cargarEstudiantesReps()
})

// ───────────── Helpers ─────────────
const etiqueta = (t, x) =>
  t === 'secciones'
    ? `${x.gradoNombre || 'Grado'} · Sección ${x.letra || '—'}`
    : t === 'estudiantes'
      ? `${nomEst(x)}${x.cedula ? ` (${x.cedula})` : ''}`
      : t === 'asignaturas'
      ? x.nombre
      : t === 'docentes'
        ? nomDocente(x)
        : t === 'horarios'
          ? `${x.seccion || x.grado || 'Horario'} · ${diaNombre(x.diaSemana)} ${x.bloque || ''}`
          : nomPersona(x)

// ───────────── Búsqueda ─────────────
const busq = reactive({ secciones: '', representantes: '', estudiantes: '', asignaturas: '', docentes: '', horarios: '' })

const listaAsignaturas = computed(() => {
  const q = norm(busq.asignaturas)
  return datos.asignaturas.filter((a) => !q || norm(a.nombre).includes(q))
})

const textoBusqueda = (t, x) => {
  if (t === 'secciones') {
    return `${x.gradoNombre ?? ''} ${x.letra ?? ''} ${x.nivel ?? ''} ${x.periodoLectivo ?? ''} ${x.docenteTitular ?? ''}`
  }
  if (t === 'docentes') return `${nomDocente(x)} ${x.cedula ?? ''}`
  if (t === 'estudiantes') return `${nomEst(x)} ${x.cedula ?? ''}`
  if (t === 'asignaturas') {
    const docentes = (x.docentes ?? []).map(nomDocente).join(' ')
    return `${x.nombre ?? ''} ${x.gradoNombre ?? ''} ${x.periodoLectivo ?? ''} ${docentes}`
  }
  if (t === 'horarios') {
    return `${x.seccion ?? ''} ${x.grado ?? ''} ${x.nivel ?? ''} ${diaNombre(x.diaSemana)} ${x.bloque ?? ''} ${x.asignatura ?? ''} ${x.docente ?? ''} ${x.periodoLectivo ?? ''}`
  }
  return etiqueta(t, x)
}

const busqTab = computed(() => norm(busq[tab.value]).trim())
const filtrando = computed(() => Boolean(apiTab.value) && busqTab.value !== '')
const filtrados = computed(() => {
  if (!apiTab.value || !busqTab.value) return []
  return apiTab.value.todos.filter((x) =>
    norm(textoBusqueda(tab.value, x)).includes(busqTab.value),
  )
})
const buscandoTab = computed(() => filtrando.value && !apiTab.value?.todosListo)
const cargandoTab = computed(
  () => Boolean(apiTab.value && (apiTab.value.loading || apiTab.value.cargandoTodos)),
)

const hayFiltrosTab = computed(() => {
  if (tab.value === 'horarios') return false
  if (busq[tab.value]?.trim()) return true
  if (tab.value === 'estudiantes' && (filtroAnio.value || filtroSeccion.value)) return true
  return false
})

const limpiarFiltrosTab = () => {
  busq[tab.value] = ''
  if (tab.value === 'estudiantes' && (filtroAnio.value || filtroSeccion.value)) {
    reiniciarFiltrosEstudiantes()
    recargarEstudiantesPorFiltro()
  }
}

// ───────────── Paginación ─────────────
const pagina = reactive({ secciones: 1, representantes: 1, estudiantes: 1, asignaturas: 1, docentes: 1, horarios: 1 })
Object.keys(busq).forEach((k) => watch(() => busq[k], () => { pagina[k] = 1 }))

watch(() => [tab.value, busq[tab.value]], () => {
  pagina[tab.value] = 1
  const api = apiTab.value
  if (!api) return
  if (busqTab.value && !api.todosListo && !api.cargandoTodos) cargarTodosTab()
})

const listaTab = computed(() => {
  if (apiTab.value) return filtrando.value ? filtrados.value : datos[tab.value]
  return listaAsignaturas.value
})

const tamanoPagina = computed(() => apiTab.value?.size ?? POR_PAGINA)
const totalFiltrado = computed(() => {
  const api = apiTab.value
  if (!api) return listaTab.value.length
  return filtrando.value ? filtrados.value.length : api.total
})
const totalPaginas = computed(() => Math.max(1, Math.ceil(totalFiltrado.value / tamanoPagina.value)))
const pg = computed(() => {
  const api = apiTab.value
  if (!api) return Math.min(pagina[tab.value], totalPaginas.value)
  return Math.min(
    filtrando.value ? pagina[tab.value] : api.page,
    totalPaginas.value,
  )
})
const filasPagina = computed(() => {
  const api = apiTab.value
  if (!api) {
    return listaTab.value.slice((pg.value - 1) * tamanoPagina.value, pg.value * tamanoPagina.value)
  }
  if (!filtrando.value) return datos[tab.value]
  const inicio = (pg.value - 1) * tamanoPagina.value
  return filtrados.value.slice(inicio, inicio + tamanoPagina.value)
})
const desde = computed(() => (totalFiltrado.value ? (pg.value - 1) * tamanoPagina.value + 1 : 0))
const hasta = computed(() => Math.min(pg.value * tamanoPagina.value, totalFiltrado.value))
const irPagina = (n) => {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  const api = apiTab.value

  if (!api || filtrando.value) {
    pagina[tab.value] = destino
    return
  }
  if (destino === api.page) return
  api.page = destino
  cargarTab(destino)
}

const vigilarTamano = (nombre, api, recargar) =>
  watch(() => api.size, () => {
    pagina[nombre] = 1
    if (tab.value !== nombre || filtrando.value) return
    api.page = 1
    recargar(1)
  })
vigilarTamano('docentes', docentesApi, cargarDocentes)
vigilarTamano('representantes', representantesApi, cargarRepresentantes)
vigilarTamano('estudiantes', estudiantesApi, cargarEstudiantes)
vigilarTamano('asignaturas', asignaturasApi, cargarAsignaturas)
vigilarTamano('horarios', horariosApi, cargarHorarios)

const recargarEstudiantesPorFiltro = () => {
  pagina.estudiantes = 1
  estudiantes.reiniciar()
  if (tab.value !== 'estudiantes') return
  if (filtrando.value) return cargarTodosEstudiantes()
  return cargarEstudiantes(1)
}
watch(filtroAnio, () => {
  if (ajustandoFiltros) return
  if (
    filtroSeccion.value &&
    !seccionesFiltro.value.some((s) => s.id === Number(filtroSeccion.value))
  ) {
    filtroSeccion.value = ''
    return
  }
  recargarEstudiantesPorFiltro()
})
watch(filtroSeccion, () => {
  if (ajustandoFiltros) return
  recargarEstudiantesPorFiltro()
})

watch(nivelFiltro, () => {
  if (!esAdministrador.value) return
  reiniciarFiltrosEstudiantes()
  pagina.secciones = 1
  pagina.docentes = 1
  pagina.representantes = 1
  pagina.estudiantes = 1
  pagina.asignaturas = 1
  pagina.horarios = 1
  secciones.reiniciar()
  docentes.reiniciar()
  representantes.reiniciar()
  estudiantes.reiniciar()
  asignaturas.reiniciar()
  horarios.reiniciar()
  if (apiTab.value) recargarTab()
  cargarCatalogos()
  if (tab.value === 'representantes') cargarEstudiantesReps()
})

const totalTab = (id) => {
  if (id === 'periodos') return 0
  const conteo = id === 'horarios' && resumen.liceo ? resumen.liceo : resumen.datos
  if (conteo && Object.prototype.hasOwnProperty.call(conteo, id)) return conteo[id]
  if (id === 'secciones') return seccionesApi.total
  if (id === 'docentes') return docentesApi.total
  if (id === 'representantes') return representantesApi.total
  if (id === 'estudiantes') return estudiantesApi.total
  if (id === 'asignaturas') return asignaturasApi.total
  if (id === 'horarios') return horariosApi.total
  return datos[id].length
}
const botonesPagina = computed(() => {
  const total = totalPaginas.value, p = pg.value
  const nums = [...new Set([1, total, p - 1, p, p + 1].filter((n) => n >= 1 && n <= total))].sort((a, b) => a - b)
  const out = []
  nums.forEach((n, i) => { if (i && n - nums[i - 1] > 1) out.push('…'); out.push(n) })
  return out
})

// ───────────── Panel lateral (crear / editar) ─────────────
const panel = reactive({ abierto: false, modo: 'crear' })
const form = ref({})
const errorForm = ref('')
const panelRef = ref(null)
let focoAntesDelPanel = null

watch(
  () => panel.abierto,
  (abierto) => {
    if (abierto) {
      focoAntesDelPanel = document.activeElement
      return
    }
    const anterior = focoAntesDelPanel
    focoAntesDelPanel = null
    if (anterior instanceof HTMLElement && document.contains(anterior)) {
      nextTick(() => anterior.focus())
    }
  },
)
const repBusq = ref('')
let prefijandoHorario = false

const formVacio = {
  secciones: () => ({
    idGrado: '',
    formato: '',
    periodoLectivo: periodoSeleccionado.value || '',
    titulares: { U: null, A: null, B: null },
    letra: '',
    idDocenteTitular: null,
  }),
  representantes: () => ({
    primerNombre: '', segundoNombre: '', primerApellido: '', segundoApellido: '', telefono: '',
    nivel: nivelFiltro.value || '',
  }),
  estudiantes: () => ({
    cedula: '',
    primerNombre: '',
    segundoNombre: '',
    primerApellido: '',
    segundoApellido: '',
    fechaNacimiento: '',
    idGrado: '',
    idSeccion: null,
    idRepresentante: null,
    representanteNombre: '',
  }),
  asignaturas: () => ({
    nombre: '',
    idGrado: '',
    periodoLectivo: periodoSeleccionado.value || '',
    docenteIds: [],
  }),
  docentes: () => ({ primerNombre: '', segundoNombre: '', primerApellido: '', segundoApellido: '', cedula: '', nivel: nivelFiltro.value || '' }),
  horarios: () => ({
    idSeccion: null,
    idBloque: null,
    idAsignatura: null,
    idDocente: null,
    periodoLectivo: periodoSeleccionado.value || '',
    diaSemana: '',
  }),
}

const repInline = reactive({
  abierto: false,
  guardando: false,
  error: '',
  form: formVacio.representantes(),
})
const reiniciarRepInline = () => {
  repInline.abierto = false
  repInline.guardando = false
  repInline.error = ''
  repInline.form = formVacio.representantes()
}
const tituloPanel = computed(() => (panel.modo === 'crear' ? tabActual.value.nuevo : `Editar ${tabActual.value.singular}`))

const gradoDelFormulario = computed(() =>
  catalogos.grados.find((g) => g.id === Number(form.value.idGrado)),
)
const esSeccionEscuela = computed(
  () => (gradoDelFormulario.value?.nivel ?? form.value?.nivel) === 'ESCUELA',
)
const formatoDelFormulario = computed(
  () => form.value.formato || (form.value.letra === 'U' ? 'unica' : form.value.letra ? 'dividida' : ''),
)
const letrasDelFormulario = computed(() => LETRAS_POR_FORMATO[formatoDelFormulario.value] ?? [])
const fijarTitular = (letra, valor) => {
  form.value.titulares ??= { U: null, A: null, B: null }
  form.value.titulares[letra] = valor === '' || valor === null ? null : Number(valor)
}

// Etiquetas legibles para las fichas de solo lectura en modo edición.
const gradoAsignaturaTexto = computed(() => {
  const g = catalogoAsignaturas.grados.find((x) => x.id === Number(form.value.idGrado))
  return g?.nombre || form.value.gradoNombre || '—'
})
const seccionHorarioTexto = computed(() => {
  const s = seccionDelHorario.value
  if (s) {
    return `${s.gradoNombre || `Grado ${s.gradoNumero ?? ''}`} · Sección ${s.letra}`
  }
  return form.value.seccion || form.value.grado || '—'
})

const enfocarPrimerCampo = async () => {
  await nextTick()
  const campo = panelRef.value?.querySelector(
    'input:not([disabled]), select:not([disabled]), textarea:not([disabled])',
  )
  ;(campo || panelRef.value)?.focus()
}
const abrirNuevo = () => {
  if (!puedeGestionar.value) return
  form.value = formVacio[tab.value]()
  panel.modo = 'crear'
  errorForm.value = ''
  repBusq.value = ''
  reiniciarRepInline()
  if (tab.value === 'estudiantes') cargarRepsFormulario()
  if (tab.value === 'secciones') cargarTitulares()
  if (tab.value === 'asignaturas') cargarCatalogoAsignaturas()
  if (tab.value === 'horarios') cargarCatalogoHorarios()
  panel.abierto = true
  enfocarPrimerCampo()
}
const abrirEditar = async (item) => {
  if (!puedeGestionar.value) return
  if (tab.value === 'horarios') await cargarCatalogoHorarios()
  const copia = JSON.parse(JSON.stringify(item))
  if (tab.value === 'secciones') {
    copia.idGrado = item.idGrado ?? ''
    copia.letra = item.letra ?? ''
    copia.formato = item.letra === 'U' ? 'unica' : 'dividida'
    copia.titulares = { ...formVacio.secciones().titulares }
  } else if (tab.value === 'estudiantes') {
    copia.idGrado = item.idGrado ?? ''
    copia.idSeccion = item.idSeccion ?? null
    copia.gradoActual = {
      id: item.idGrado,
      nombre: item.gradoNombre,
      numero: item.gradoNumero,
      nivel: item.nivel,
    }
    copia.seccionActual = {
      id: item.idSeccion,
      idGrado: item.idGrado,
      letra: item.seccionLetra,
      periodoLectivo: item.periodoLectivo,
    }
  } else if (tab.value === 'asignaturas') {
    copia.idGrado = item.idGrado ?? ''
    copia.periodoLectivo = item.periodoLectivo ?? ''
    copia.docentesAnteriores = (item.docentes ?? []).map((d) => d.id)
    copia.docenteIds = [...copia.docentesAnteriores]
  } else if (tab.value === 'horarios') {
    const seccionCatalogo = catalogoHorarios.secciones.find(
      (s) => s.id === item.idSeccion,
    )
    const docenteActual = item.docente
      ? { id: item.idDocente, nombre: item.docente }
      : null
    copia.idSeccion = item.idSeccion ?? null
    copia.idBloque = item.idBloque ?? null
    copia.idAsignatura = item.idAsignatura ?? null
    copia.idDocente = item.idDocente ?? null
    copia.periodoLectivo = item.periodoLectivo ?? ''
    copia.diaSemana = item.diaSemana ?? ''
    copia.seccionActual = seccionCatalogo
      ? { ...seccionCatalogo }
      : {
          id: item.idSeccion,
          idGrado: null,
          letra: String(item.seccion ?? '').split(' ').pop() ?? '',
          gradoNombre: item.grado ?? '',
          periodoLectivo: item.periodoLectivo,
          nivel: 'LICEO',
        }
    copia.asignaturaActual = {
      id: item.idAsignatura,
      nombre: item.asignatura ?? '',
      idGrado: seccionCatalogo?.idGrado ?? null,
      periodoLectivo: item.periodoLectivo,
      nivel: 'LICEO',
      docentes: docenteActual ? [docenteActual] : [],
    }
    copia.docenteActual = docenteActual
  }
  form.value = copia
  panel.modo = 'editar'
  errorForm.value = ''
  repBusq.value = ''
  reiniciarRepInline()
  if (tab.value === 'estudiantes') cargarRepsFormulario()
  if (tab.value === 'secciones') cargarTitulares()
  if (tab.value === 'asignaturas') cargarCatalogoAsignaturas()
  if (tab.value === 'horarios') cargarCatalogoHorarios()
  panel.abierto = true
  enfocarPrimerCampo()
}
const cerrarPanel = () => {
  panel.abierto = false
  reiniciarRepInline()
}
const irA = (id) => { cerrarPanel(); tab.value = id }

const crearSeccionEn = ({ idGrado, formato, periodoLectivo }) => {
  if (!puedeGestionar.value) return
  form.value = {
    ...formVacio.secciones(),
    idGrado,
    formato,
    periodoLectivo: periodoLectivo || periodoSeleccionado.value,
  }
  panel.modo = 'crear'
  errorForm.value = ''
  cargarTitulares()
  panel.abierto = true
  enfocarPrimerCampo()
}

const verHorario = (seccion) => {
  if (!tabsVisibles.value.some((t) => t.id === 'horarios')) return
  seccionGrilla.value = seccion
  tab.value = 'horarios'
}

const crearHorarioEn = async ({ idSeccion, idBloque, diaSemana } = {}) => {
  if (!puedeGestionar.value) return
  const seccion =
    seccionesGrilla.value.find((s) => s.id === Number(idSeccion)) ?? seccionGrilla.value
  prefijandoHorario = true
  form.value = {
    ...formVacio.horarios(),
    idSeccion: idSeccion ?? null,
    idBloque: idBloque ?? null,
    diaSemana: diaSemana ?? '',
    periodoLectivo: seccion?.periodoLectivo || periodoSeleccionado.value || '',
  }
  if (seccion) form.value.seccionActual = { ...seccion }
  panel.modo = 'crear'
  errorForm.value = ''
  repBusq.value = ''
  reiniciarRepInline()
  cargarCatalogoHorarios()
  panel.abierto = true
  await nextTick()
  prefijandoHorario = false
  enfocarPrimerCampo()
}

// Exportación PDF
const guardarArchivoDescargado = ({ blob, nombre }) => {
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre || 'listado.pdf'
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}

const exportandoHorario = ref(false)
const exportarHorario = async () => {
  const seccion = seccionGrilla.value
  if (!seccion || exportandoHorario.value) return

  exportandoHorario.value = true
  try {
    guardarArchivoDescargado(
      await exportarListadoHorarios({
        idSeccion: seccion.id,
        periodoLectivo: seccion.periodoLectivo || periodoSeleccionado.value,
      }),
    )
    avisar('El horario se descargó en PDF.')
  } catch (error) {
    avisar(error?.message || 'No se pudo exportar el horario.')
  } finally {
    exportandoHorario.value = false
  }
}

const EXPORTACIONES_TAB = {
  estudiantes: {
    tipo: 'nominas',
    etiqueta: 'Exportar PDF',
    ayuda: 'Nómina del año/sección seleccionados (o del nivel y período elegidos); la búsqueda por texto no se incluye.',
  },
  representantes: {
    tipo: 'representantes',
    etiqueta: 'Exportar PDF',
    ayuda: 'Representantes con estudiantes activos en el nivel seleccionado; la búsqueda por texto no se incluye.',
  },
  docentes: {
    tipo: 'docentes',
    etiqueta: 'Exportar PDF',
    ayuda: 'Docentes del nivel seleccionado; la búsqueda por texto no se incluye.',
  },
}
const exportacionTab = computed(() => EXPORTACIONES_TAB[tab.value] ?? null)
const nivelExportacion = computed(() => {
  if (nivelConsulta.value) return nivelConsulta.value
  if (tab.value !== 'estudiantes') return ''
  const seccion = catalogos.secciones.find(
    (s) => s.id === Number(filtroSeccion.value),
  )
  const grado = catalogos.grados.find((g) => g.id === Number(filtroAnio.value))
  return seccion?.nivel || grado?.nivel || ''
})
const exportandoListado = ref(false)
const exportarListadoDeTab = async () => {
  const configuracion = exportacionTab.value
  if (!configuracion || exportandoListado.value) return
  const nivel = configuracion.tipo === 'nominas'
    ? nivelExportacion.value
    : nivelConsulta.value
  if (!nivel) {
    avisar('Elige Liceo o Escuela en el selector de nivel para exportar.')
    return
  }

  exportandoListado.value = true
  try {
    guardarArchivoDescargado(
      await exportarListadoGeneral(configuracion.tipo, {
        nivel,
        periodoLectivo: periodoSeleccionado.value,
        ...(configuracion.tipo === 'nominas'
          ? {
              idGrado: filtroAnio.value || undefined,
              idSeccion: filtroSeccion.value || undefined,
            }
          : {}),
      }),
    )
    avisar('El listado se descargó en PDF.')
  } catch (error) {
    avisar(error?.message || 'No se pudo exportar el listado.')
  } finally {
    exportandoListado.value = false
  }
}

watch(tab, (valor) => {
  cerrarPanel()
  if (apiTab.value && !apiTab.value.cargado && !apiTab.value.loading && valor !== 'horarios') {
    cargarTab(1)
  }
  if (valor === 'horarios') {
    cargarSeccionesGrilla()
    cargarBloquesGrilla()
    if (seccionGrilla.value) cargarSemanaGrilla()
  }
  if (valor === 'representantes') cargarEstudiantesReps()
  if (!puedeGestionar.value) return
  if (valor === 'estudiantes') cargarRepsFormulario()
  if (valor === 'secciones') cargarTitulares()
  if (valor === 'asignaturas') cargarCatalogoAsignaturas()
})

// Selector de representantes del formulario de estudiantes.
const repOpciones = computed(() =>
  repsFormulario.listo ? repsFormulario.items : datos.representantes,
)
const repPorId = (id) =>
  repsFormulario.items.find((r) => r.id === id) ??
  datos.representantes.find((r) => r.id === id)
const representanteNombre = computed(() => {
  const rep = repPorId(form.value.idRepresentante)
  return rep ? nomPersona(rep) : form.value.representanteNombre || '—'
})
const repCoincidencias = computed(() => {
  const q = norm(repBusq.value.trim())
  if (!q) return []
  return repOpciones.value
    .filter((r) => r.id !== form.value.idRepresentante && norm(nomPersona(r)).includes(q))
    .slice(0, 6)
})
const agregarRep = (rep) => {
  form.value.idRepresentante = rep.id
  form.value.representanteNombre = nomPersona(rep)
  repBusq.value = ''
}
const quitarRep = () => {
  form.value.idRepresentante = null
  form.value.representanteNombre = ''
}

const abrirRepInline = () => {
  if (!puedeGestionar.value) return
  repInline.form.nivel =
    catalogos.grados.find((g) => g.id === Number(form.value.idGrado))?.nivel ||
    nivelFiltro.value ||
    ''
  repInline.form.inline = true
  repInline.error = ''
  repInline.abierto = true
}
const cerrarRepInline = () => {
  repInline.abierto = false
  repInline.error = ''
  repInline.form = formVacio.representantes()
}
const guardarRepInline = async () => {
  if (!puedeGestionar.value) return
  for (const k in repInline.form) {
    if (typeof repInline.form[k] === 'string') repInline.form[k] = repInline.form[k].trim()
  }
  const err = validar('representantes', repInline.form)
  if (err) { repInline.error = err; return }

  repInline.guardando = true
  repInline.error = ''
  try {
    const creado = await crearRepresentante(repInline.form)
    if (!repsFormulario.listo) {
      repsFormulario.items = [creado]
      repsFormulario.listo = true
    } else if (!repsFormulario.items.some((r) => r.id === creado.id)) {
      repsFormulario.items.push(creado)
    }
    agregarRep(creado)
    cerrarRepInline()
    await representantes.refrescar()
    avisar('Representante registrado y vinculado al estudiante.')
  } catch (error) {
    repInline.error = error?.message || 'No se pudo registrar el representante.'
  } finally {
    repInline.guardando = false
  }
}

const gradosDelFormulario = computed(() => {
  const idsConSeccion = new Set(catalogos.secciones.map((s) => Number(s.idGrado)))
  const grados = catalogos.grados.filter((g) => idsConSeccion.has(Number(g.id)))
  const actual = form.value?.gradoActual
  if (actual && !grados.some((g) => g.id === actual.id)) grados.push(actual)
  return grados
})
const seccionesDelFormulario = computed(() => {
  const idGrado = Number(form.value?.idGrado)
  if (!idGrado) return []
  const periodo = Number(periodoSeleccionado.value) || null
  const seleccionada = Number(form.value?.idSeccion)
  const secciones = [...catalogos.secciones]
  const actual = form.value?.seccionActual
  if (actual && !secciones.some((s) => s.id === actual.id)) secciones.push(actual)
  return secciones.filter(
    (s) =>
      (Number(s.idGrado) === idGrado &&
        (!periodo || Number(s.periodoLectivo) === periodo)) ||
      s.id === seleccionada,
  )
})
watch(() => form.value?.idGrado, (id, anterior) => {
  if (!panel.abierto || tab.value !== 'estudiantes' || anterior === id) return
  const seccion = seccionesDelFormulario.value.find(
    (s) => s.id === Number(form.value.idSeccion),
  )
  if (form.value.idSeccion && Number(seccion?.idGrado) !== Number(id)) {
    form.value.idSeccion = null
  }
})
watch(() => form.value?.idSeccion, (valor, anterior) => {
  if (
    panel.abierto &&
    tab.value === 'estudiantes' &&
    valor &&
    valor !== anterior &&
    errorForm.value.includes('sección')
  ) {
    errorForm.value = ''
  }
})

// ───────────── Catálogos dependientes del formulario de horarios ─────────────
const seccionesDelHorario = computed(() => {
  const periodo = Number(form.value?.periodoLectivo)
  const seleccionada = Number(form.value?.idSeccion)
  const secciones = [...catalogoHorarios.secciones]
  const actual = form.value?.seccionActual
  if (actual && !secciones.some((s) => s.id === actual.id)) secciones.push(actual)
  return secciones.filter(
    (s) =>
      (s.nivel === 'LICEO' && Number(s.periodoLectivo) === periodo) ||
      s.id === seleccionada,
  )
})
const seccionDelHorario = computed(() =>
  seccionesDelHorario.value.find((s) => s.id === Number(form.value?.idSeccion)),
)
const asignaturasDelHorario = computed(() => {
  const seccion = seccionDelHorario.value
  const actual = form.value?.asignaturaActual
  if (!seccion) return actual ? [actual] : []
  const asignaturas = [...catalogoHorarios.asignaturas]
  if (actual && !asignaturas.some((a) => a.id === actual.id)) asignaturas.push(actual)
  return asignaturas.filter(
    (a) =>
      a.nivel === 'LICEO' &&
      Number(a.periodoLectivo) === Number(form.value?.periodoLectivo) &&
      Number(a.idGrado) === Number(seccion.idGrado),
  )
})
const docentesDelHorario = computed(() => {
  const asignatura = asignaturasDelHorario.value.find(
    (a) => a.id === Number(form.value?.idAsignatura),
  )
  const docentes = [...(asignatura?.docentes ?? [])]
  const actual = form.value?.docenteActual
  if (actual && !docentes.some((d) => d.id === actual.id)) docentes.push(actual)
  return docentes
})
watch(
  () => form.value?.periodoLectivo,
  (valor, anterior) => {
    if (prefijandoHorario) return
    if (!panel.abierto || panel.modo !== 'crear' || tab.value !== 'horarios' || valor === anterior) return
    form.value.idSeccion = null
    form.value.idAsignatura = null
    form.value.idDocente = null
  },
)
watch(
  () => form.value?.idSeccion,
  (valor, anterior) => {
    if (prefijandoHorario) return
    if (!panel.abierto || panel.modo !== 'crear' || tab.value !== 'horarios' || valor === anterior) return
    form.value.idAsignatura = null
    form.value.idDocente = null
  },
)
watch(
  () => form.value?.idAsignatura,
  (valor, anterior) => {
    if (prefijandoHorario) return
    if (!panel.abierto || panel.modo !== 'crear' || tab.value !== 'horarios' || valor === anterior) return
    form.value.idDocente = null
  },
)

const validar = (t, f) => {
  const otros = datos[t].filter((x) => x.id !== f.id)
  if (t === 'secciones') {
    if (!f.idGrado) return 'Selecciona el grado de la sección.'
    if (!f.periodoLectivo) return 'Selecciona el período lectivo.'
    if (panel.modo === 'crear') {
      if (!LETRAS_POR_FORMATO[f.formato]) {
        return 'Selecciona el formato: sección única (U) o secciones A y B.'
      }
      const actual = formatoSecciones(catalogos.secciones, f.idGrado, f.periodoLectivo)
      if (actual === 'unica') return 'Este grado ya tiene la sección única U. Dala de baja para crear A y B.'
      if (actual === 'dividida') return 'Este grado ya tiene las secciones A y B. Dales de baja para crear la sección única U.'
      if (actual === 'inconsistente') return 'Las secciones de este grado están inconsistentes. Dales de baja antes de crear otras.'
    } else if (!f.letra) {
      return 'Selecciona la sección que vas a editar.'
    }
  }
  if (t === 'representantes') {
    if (!f.primerNombre || !f.primerApellido) return 'El primer nombre y el primer apellido son obligatorios.'
    if (!f.telefono) return 'El número telefónico es obligatorio.'
    if (!f.inline && panel.modo === 'crear' && !nivelFiltro.value && !f.nivel) {
      return 'Selecciona el nivel del estudiante que representará.'
    }
  }
  if (t === 'estudiantes') {
    if (!f.cedula) return 'La cédula del estudiante es obligatoria.'
    if (!f.primerNombre || !f.primerApellido) return 'El primer nombre y el primer apellido son obligatorios.'
    if (!f.fechaNacimiento) return 'La fecha de nacimiento es obligatoria.'
    if (f.fechaNacimiento > new Date().toISOString().slice(0, 10)) return 'La fecha de nacimiento no puede ser futura.'
    if (!f.idGrado) return 'Selecciona el grado del estudiante.'
    if (!f.idSeccion) return 'Selecciona una sección registrada para el estudiante.'
    const seccion = seccionesDelFormulario.value.find(
      (s) => s.id === Number(f.idSeccion),
    )
    if (!seccion) return 'La sección elegida no está registrada.'
    if (Number(seccion.idGrado) !== Number(f.idGrado)) {
      return 'La sección elegida no corresponde al grado seleccionado.'
    }
    if (
      periodoSeleccionado.value &&
      Number(seccion.periodoLectivo) !== Number(periodoSeleccionado.value)
    ) {
      return 'La sección elegida pertenece a otro período lectivo.'
    }
  }
  if (t === 'docentes' && !f.nivel) return 'Selecciona el nivel educativo del docente.'
  if (t === 'asignaturas') {
    if (!String(f.nombre ?? '').trim()) return 'Escribe el nombre de la asignatura.'
    if (!f.idGrado) return 'Selecciona el grado de Liceo.'
    const grado = catalogoAsignaturas.grados.find((g) => g.id === Number(f.idGrado))
    if (!grado || grado.nivel !== 'LICEO') {
      return 'Las asignaturas solo se registran en grados de Liceo.'
    }
    if (panel.modo === 'crear' && !f.periodoLectivo) {
      return 'Selecciona el período lectivo.'
    }
    const todas = asignaturasApi.todos.length ? asignaturasApi.todos : datos.asignaturas
    const duplicada = todas.some(
      (x) =>
        x.id !== f.id &&
        Number(x.idGrado) === Number(f.idGrado) &&
        Number(x.periodoLectivo) === Number(f.periodoLectivo) &&
        norm(x.nombre) === norm(f.nombre),
    )
    if (duplicada) return 'Ya existe esa asignatura en ese grado y período.'
  }
  if (t === 'horarios') {
    if (!f.periodoLectivo) return 'Selecciona el período lectivo.'
    if (!f.idSeccion) return 'Selecciona la sección de Liceo.'
    const seccion = seccionesDelHorario.value.find((s) => s.id === Number(f.idSeccion))
    if (!seccion) return 'La sección elegida no está registrada para ese período.'
    if (Number(seccion.periodoLectivo) !== Number(f.periodoLectivo)) {
      return 'La sección pertenece a otro período lectivo.'
    }
    if (!f.idBloque) return 'Selecciona el bloque horario.'
    if (!f.diaSemana) return 'Selecciona el día de la semana.'
    if (!f.idAsignatura) return 'Selecciona la asignatura.'
    const asignatura = asignaturasDelHorario.value.find((a) => a.id === Number(f.idAsignatura))
    if (!asignatura) return 'La asignatura no corresponde al grado y período de la sección.'
    if (!f.idDocente) return 'Selecciona el docente.'
    const docente = docentesDelHorario.value.find((d) => d.id === Number(f.idDocente))
    if (!docente) return 'El docente no está vinculado a la asignatura.'

    const conocidos = catalogoHorarios.horarios.length
      ? catalogoHorarios.horarios
      : horariosApi.todos.length ? horariosApi.todos : otros
    const mismoBloqueDia = conocidos.filter(
      (h) =>
        h.id !== f.id &&
        Number(h.periodoLectivo) === Number(f.periodoLectivo) &&
        Number(h.idBloque) === Number(f.idBloque) &&
        Number(h.diaSemana) === Number(f.diaSemana),
    )
    if (mismoBloqueDia.some((h) => Number(h.idSeccion) === Number(f.idSeccion))) {
      return 'La sección ya tiene una clase en ese bloque y día.'
    }
    if (mismoBloqueDia.some((h) => Number(h.idDocente) === Number(f.idDocente))) {
      return 'El docente ya tiene una clase en ese bloque y día.'
    }
  }
  return ''
}

const sincronizarDocentesAsignatura = async (
  idAsignatura,
  seleccionados = [],
  anteriores = [],
) => {
  const antes = new Set((anteriores ?? []).map(Number))
  const ahora = new Set((seleccionados ?? []).map(Number))
  const quitar = [...antes].filter((id) => !ahora.has(id))
  const agregar = [...ahora].filter((id) => !antes.has(id))

  try {
    for (const id of quitar) await desvincularDocente(idAsignatura, id)
    for (const id of agregar) await vincularDocente(idAsignatura, id)
  } catch (error) {
    throw new Error(
      `${error.message} La asignatura se guardó, pero no se pudo completar la vinculación de docentes. Revisa los docentes desde Editar.`,
      { cause: error },
    )
  }
}

const guardando = ref(false)

const guardar = async () => {
  if (!puedeGestionar.value) return
  const t = tab.value, f = form.value
  for (const k in f) if (typeof f[k] === 'string') f[k] = f[k].trim()
  const err = validar(t, f)
  if (err) { errorForm.value = err; return }

  if (t === 'secciones' || t === 'docentes' || t === 'representantes' || t === 'estudiantes' || t === 'asignaturas' || t === 'horarios') {
    const creando = panel.modo === 'crear'
    const recurso =
      t === 'asignaturas'
        ? {
            crear: async () => {
              const creada = await crearAsignatura(f)
              await sincronizarDocentesAsignatura(creada.id, f.docenteIds ?? [], [])
              return creada
            },
            actualizar: async () => {
              const actualizada = await actualizarAsignatura(f.id, f)
              await sincronizarDocentesAsignatura(
                f.id,
                f.docenteIds ?? [],
                f.docentesAnteriores ?? [],
              )
              return actualizada
            },
            recargar: refrescarAsignaturas,
          }
        : t === 'secciones'
        ? {
            crear: () => crearFormatoSecciones({
              idGrado: f.idGrado,
              periodoLectivo: f.periodoLectivo,
              formato: f.formato,
              titulares: f.titulares ?? {},
            }),
            actualizar: actualizarSeccion,
            recargar: refrescarSecciones,
          }
        : t === 'horarios'
          ? { crear: crearHorario, actualizar: actualizarHorario, recargar: refrescarHorarios }
          : t === 'docentes'
            ? { crear: crearDocente, actualizar: actualizarDocente, recargar: refrescarDocentes }
            : t === 'representantes'
              ? { crear: crearRepresentante, actualizar: actualizarRepresentante, recargar: refrescarRepresentantes }
              : { crear: crearEstudiante, actualizar: actualizarEstudiante, recargar: refrescarEstudiantes }
    errorForm.value = ''
    guardando.value = true
    try {
      if (creando) await recurso.crear(f)
      else await recurso.actualizar(f.id, f)
      cerrarPanel()
      avisar(creando ? 'Registro creado correctamente.' : 'Cambios guardados.')
      await recurso.recargar()
    } catch (error) {
      errorForm.value = error?.message || `No se pudo guardar el ${tabActual.value.singular}.`
    } finally {
      guardando.value = false
    }
    return
  }
}

// ───────────── Eliminar, confirmaciones y avisos ─────────────
const confirmacion = ref(null)
const confirmRef = ref(null)
const pedirConfirmacion = (titulo, texto, boton, accion) => { confirmacion.value = { titulo, texto, boton, accion } }
watch(confirmacion, async (valor) => {
  if (!valor) return
  await nextTick()
  confirmRef.value?.querySelector('button')?.focus()
})
const confirmar = async () => {
  const accion = confirmacion.value?.accion
  confirmacion.value = null
  if (accion) await accion()
}

const aviso = ref('')
let temporizador = null
const avisar = (msg) => {
  aviso.value = msg
  clearTimeout(temporizador)
  temporizador = setTimeout(() => (aviso.value = ''), 4000)
}

const consecuencias = {
  secciones: ' No se podrá dar de baja si tiene estudiantes asignados. Si solo tiene horarios, se pedirán confirmación antes de eliminarlos.',
  representantes: ' Solo se puede eliminar si no tiene estudiantes asignados.',
  asignaturas: ' El servidor no permitirá darla de baja si tiene horarios o docentes vinculados.',
  docentes: '',
  estudiantes: '',
  horarios: '',
}
const seccionesABorrar = (item) => {
  const delCatalogo = catalogos.secciones.filter(
    (s) => s.idGrado === item.idGrado && s.periodoLectivo === item.periodoLectivo,
  )
  const formato = formatoSecciones(catalogos.secciones, item.idGrado, item.periodoLectivo)
  return formato === 'dividida' && delCatalogo.length === 2 ? delCatalogo : [item]
}

const bajasSecciones = async (secciones, mensaje) => {
  guardando.value = true
  try {
    await eliminarFormatoSecciones(secciones)
    avisar(mensaje)
    await refrescarSecciones()
  } catch (error) {
    seccionesApi.error = error?.message || 'No se pudieron dar de baja las secciones.'
    avisar(seccionesApi.error)
  } finally {
    guardando.value = false
  }
}

const detalleDependenciasSecciones = (items, campo, etiqueta) =>
  items
    .map(({ seccion, [campo]: total }) => `${seccion.letra}: ${total} ${etiqueta}`)
    .join('; ')

const solicitarBajaSecciones = async ({ secciones, titulo, textoBase, boton, mensajeOk }) => {
  if (!puedeGestionar.value) return
  const objetivo = secciones ?? []
  if (!objetivo.length) return

  try {
    const { bloqueadasPorEstudiantes, conHorarios } =
      await clasificarDependenciasSecciones(objetivo)

    if (bloqueadasPorEstudiantes.length) {
      const detalle = detalleDependenciasSecciones(
        bloqueadasPorEstudiantes,
        'estudiantes',
        'estudiante(s)',
      )
      const msg = `No se puede dar de baja la sección (${detalle}). Traslada a los estudiantes antes de eliminarla.`
      seccionesApi.error = msg
      avisar(msg)
      return
    }

    const letras = objetivo.map((s) => s.letra).sort().join(' y ')
    let texto = textoBase(letras)
    let tituloConfirmacion = titulo
    let botonConfirmacion = boton

    if (conHorarios.length) {
      const detalle = detalleDependenciasSecciones(conHorarios, 'horarios', 'bloque(s) de horario')
      texto = `${textoBase(letras)} Tiene horarios asignados (${detalle}). Si continúas, también se eliminarán esos horarios. Esta acción no se puede deshacer.`
      tituloConfirmacion = 'Eliminar sección con horario asignado'
      botonConfirmacion = 'Eliminar de todos modos'
    }

    pedirConfirmacion(tituloConfirmacion, texto, botonConfirmacion, () =>
      bajasSecciones(objetivo, mensajeOk),
    )
  } catch (error) {
    const msg = error?.message || 'No se pudo comprobar las dependencias de la sección.'
    seccionesApi.error = msg
    avisar(msg)
  }
}

const reiniciarSecciones = (secciones) => {
  solicitarBajaSecciones({
    secciones,
    titulo: 'Dar de baja secciones',
    textoBase: (letras) =>
      `¿Dar de baja ${letras}? Quedarán sin secciones y podrás crear el formato correcto (U sola, o A y B juntas).`,
    boton: 'Dar de baja',
    mensajeOk: 'Secciones dadas de baja.',
  })
}

const eliminar = (item) => {
  if (!puedeGestionar.value) return
  const t = tab.value

  if (t === 'secciones') {
    const objetivo = seccionesABorrar(item)
    solicitarBajaSecciones({
      secciones: objetivo,
      titulo: 'Eliminar sección',
      textoBase: (letras) =>
        `¿Dar de baja ${objetivo.length > 1 ? 'las secciones' : 'la sección'} ${letras} de ${item.gradoNombre || 'ese grado'}? Esta acción no se puede deshacer.${objetivo.length > 1 ? ' Se darán de baja A y B juntas.' : ''}`,
      boton: 'Eliminar',
      mensajeOk: 'Registro eliminado.',
    })
    return
  }

  pedirConfirmacion(`Eliminar ${tabActual.value.singular}`, `¿Eliminar "${etiqueta(t, item)}"? Esta acción no se puede deshacer.${consecuencias[t]}`, 'Eliminar', async () => {
    if (t === 'docentes' || t === 'representantes' || t === 'estudiantes' || t === 'asignaturas' || t === 'horarios') {
      const recurso =
        t === 'docentes'
          ? { eliminar: eliminarDocente, api: docentesApi, recargar: refrescarDocentes, nombre: 'docente' }
          : t === 'representantes'
            ? { eliminar: eliminarRepresentante, api: representantesApi, recargar: refrescarRepresentantes, nombre: 'representante' }
            : t === 'estudiantes'
              ? { eliminar: eliminarEstudiante, api: estudiantesApi, recargar: refrescarEstudiantes, nombre: 'estudiante' }
              : t === 'asignaturas'
                ? { eliminar: eliminarAsignatura, api: asignaturasApi, recargar: refrescarAsignaturas, nombre: 'asignatura' }
                : { eliminar: eliminarHorario, api: horariosApi, recargar: refrescarHorarios, nombre: 'horario' }
      try {
        await recurso.eliminar(item.id)
        avisar('Registro eliminado.')
        await recurso.recargar()
      } catch (error) {
        recurso.api.error = error?.message || `No se pudo eliminar el ${recurso.nombre}.`
        avisar(recurso.api.error)
      }
      return
    }
  })
}

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <div
    class="gestion-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <!-- Cabecera institucional + Contexto global (Nivel y Período) + Acciones -->
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Gestión académica
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            {{ tabActual?.label || 'Gestión académica' }}
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <span>
              <span class="font-data tabular-nums text-ink-soft">
                {{ resumen.cargando && !resumen.datos ? '…' : totalTab(tab) }}
              </span>
              {{ totalTab(tab) === 1 ? sustantivo.uno : sustantivo.varios }}
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span>
              {{ tab === 'horarios' ? 'Liceo' : resumenFiltrosEstudiantes }}
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span v-if="periodoDeshabilitado">
              Catálogo general (no depende del período)
            </span>
            <span v-else-if="periodoSeleccionado">
              Período <span class="font-data tabular-nums text-ink-soft">{{ periodoSeleccionado }}</span>
            </span>
            <span v-else>Sin período seleccionado</span>
          </p>
        </div>

        <!-- Selectores contextuales globales + Botones de acción -->
        <div class="flex flex-wrap items-end gap-2.5">
          <div v-if="esAdministrador" class="min-w-[144px]">
            <label
              for="nivel-filtro"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
            >
              Nivel
            </label>
            <div class="relative">
              <select
                id="nivel-filtro"
                :value="tab === 'horarios' ? 'LICEO' : nivelFiltro"
                :disabled="tab === 'horarios'"
                :title="tab === 'horarios' ? 'Los horarios son exclusivos de Liceo.' : undefined"
                class="appearance-none pr-9"
                :class="inp"
                @change="nivelFiltro = $event.target.value"
              >
                <option value="">Todos</option>
                <option value="LICEO">Liceo</option>
                <option value="ESCUELA">Escuela</option>
              </select>
              <ChevronDownIcon
                class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
            </div>
          </div>

          <div class="min-w-[164px]">
            <label
              for="periodo-filtro"
              class="mb-1 block text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
            >
              Período lectivo
            </label>
            <div class="relative">
              <select
                id="periodo-filtro"
                v-model.number="periodoSeleccionado"
                :disabled="periodoDeshabilitado || !catalogos.periodos.length"
                :title="
                  periodoDeshabilitado
                    ? 'Docentes y representantes son catálogos generales y no dependen del período lectivo.'
                    : undefined
                "
                class="appearance-none pr-9 font-data tabular-nums"
                :class="inp"
              >
                <option v-if="!catalogos.periodos.length" value="">Sin períodos</option>
                <option v-for="p in catalogos.periodos" :key="p.id ?? p.anio" :value="p.anio">
                  {{ p.anio }}{{ p.activo ? ' · activo' : '' }}{{ p.cerrado ? ' · cerrado' : '' }}
                </option>
              </select>
              <ChevronDownIcon
                class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
            </div>
          </div>

          <button
            v-if="exportacionTab"
            type="button"
            :title="!nivelExportacion ? 'Elige Liceo o Escuela en el selector de nivel para exportar.' : exportacionTab.ayuda"
            :class="btnS"
            :disabled="!nivelExportacion || exportandoListado"
            @click="exportarListadoDeTab"
          >
            <ArrowDownTrayIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>{{ exportandoListado ? 'Exportando…' : exportacionTab.etiqueta }}</span>
          </button>

          <button
            v-if="tab === 'horarios'"
            type="button"
            :class="btnS"
            :disabled="!seccionGrilla || exportandoHorario"
            @click="exportarHorario"
          >
            <ArrowDownTrayIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>{{ exportandoHorario ? 'Exportando…' : 'Exportar PDF' }}</span>
          </button>

          <button
            v-if="puedeGestionar && tab !== 'horarios' && tab !== 'periodos'"
            type="button"
            :class="btnP"
            @click="abrirNuevo"
          >
            <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>{{ tabActual.nuevo }}</span>
          </button>
        </div>
      </header>

      <!-- Pestañas de entidad (subrayado limpio alineado con ReportesView) -->
      <nav
        role="tablist"
        aria-label="Secciones de gestión académica"
        class="mt-5 flex items-center gap-6 overflow-x-auto border-b border-line"
      >
        <button
          v-for="t in tabsVisibles"
          :id="'tab-' + t.id"
          :key="t.id"
          role="tab"
          type="button"
          :aria-selected="tab === t.id ? 'true' : 'false'"
          aria-controls="panel-gestion"
          :tabindex="tab === t.id ? 0 : -1"
          class="inline-flex h-11 shrink-0 items-center gap-2 whitespace-nowrap border-b-2 px-1 text-[14px] transition-colors"
          :class="[
            focoAnillo,
            tab === t.id
              ? 'border-accent font-semibold text-accent'
              : 'border-transparent font-medium text-ink-muted hover:text-ink',
          ]"
          @click="tab = t.id"
          @keydown="moverTab($event, t.id)"
        >
          <span>{{ t.label }}</span>
          <span
            class="rounded-tag px-1.5 py-0.5 font-data text-[12px] font-medium tabular-nums"
            :class="
              tab === t.id
                ? 'bg-accent-soft text-accent'
                : 'bg-surface-head text-ink-soft'
            "
          >
            {{ resumen.cargando && !resumen.datos ? '…' : totalTab(t.id) }}
          </span>
        </button>
      </nav>

      <!-- Error global de resumen -->
      <div
        v-if="resumen.error"
        role="alert"
        class="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error"
      >
        <p><span class="font-semibold">Error de carga.</span> {{ resumen.error }}</p>
        <button
          type="button"
          class="text-[13px] font-semibold underline underline-offset-2"
          @click="cargarResumen"
        >
          Reintentar
        </button>
      </div>

      <!-- Superficie principal de trabajo -->
      <section
        id="panel-gestion"
        role="tabpanel"
        :aria-labelledby="'tab-' + tab"
        :class="[card, 'mt-5 overflow-hidden']"
      >
        <!-- Barra de filtros local (despejada gracias a la cabecera contextual) -->
        <div class="p-4 md:p-5">
          <div
            v-if="tab !== 'horarios'"
            class="grid grid-cols-1 gap-3"
            :class="
              tab === 'estudiantes'
                ? 'md:grid-cols-[minmax(240px,1.5fr)_190px_220px_auto]'
                : 'sm:grid-cols-[minmax(260px,1fr)_auto]'
            "
          >
            <div class="min-w-0">
              <label
                for="busq"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Buscar {{ tabActual.label.toLowerCase() }}
              </label>
              <div class="relative">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="busq"
                  v-model="busq[tab]"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  :placeholder="placeholders[tab]"
                  class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                  :class="inp"
                />
                <button
                  v-if="busq[tab]"
                  type="button"
                  class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                  aria-label="Limpiar búsqueda"
                  @click="busq[tab] = ''"
                >
                  <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>

            <div v-if="tab === 'estudiantes'" class="min-w-0">
              <label
                for="filtro-anio"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Año / grado
              </label>
              <div class="relative">
                <select
                  id="filtro-anio"
                  v-model.number="filtroAnio"
                  class="appearance-none pr-9"
                  :class="inp"
                >
                  <option value="">Todos los años</option>
                  <option v-for="g in gradosFiltro" :key="g.id" :value="g.id">
                    {{ g.nombre }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div v-if="tab === 'estudiantes'" class="min-w-0">
              <label
                for="filtro-seccion"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Sección
              </label>
              <div class="relative">
                <select
                  id="filtro-seccion"
                  v-model.number="filtroSeccion"
                  class="appearance-none pr-9"
                  :class="inp"
                >
                  <option value="">Todas las secciones</option>
                  <option v-for="s in seccionesFiltro" :key="s.id" :value="s.id">
                    {{ etiquetaSeccionGrilla(s) }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div v-if="hayFiltrosTab" class="flex items-end">
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2.5 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
                :class="focoAnillo"
                @click="limpiarFiltrosTab"
              >
                Limpiar filtros
              </button>
            </div>
          </div>

          <!-- Selector de sección exclusivo para la grilla semanal de Horarios -->
          <div
            v-else
            class="flex flex-wrap items-end justify-between gap-4"
          >
            <div class="w-full max-w-[360px]">
              <label
                for="seccion-grilla"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Sección de Liceo
              </label>
              <div class="relative">
                <select
                  id="seccion-grilla"
                  :value="seccionGrilla?.id ?? ''"
                  class="appearance-none pr-9"
                  :class="inp"
                  @change="elegirSeccionGrilla($event.target.value)"
                >
                  <option value="">Elige una sección…</option>
                  <option v-for="s in seccionesGrilla" :key="s.id" :value="s.id">
                    {{ etiquetaSeccionGrilla(s) }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <p class="text-[12px] text-ink-muted">
              Horario semanal por bloques académicos · exclusivo de Liceo.
            </p>
          </div>
        </div>

        <!-- Franja de conteo, notas de alcance y selector único de filas por página -->
        <div
          v-if="tab !== 'horarios'"
          class="flex flex-wrap items-center justify-between gap-2 border-y border-line-soft bg-surface-inset px-4 py-2 md:px-5"
        >
          <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
            <span v-if="buscandoTab" class="font-medium text-ink">
              Buscando en la lista completa…
            </span>
            <span v-else-if="cargandoTab && !datos[tab].length" class="font-medium text-ink">
              Cargando {{ tabActual.label.toLowerCase() }}…
            </span>
            <span v-else-if="filtrando">
              <span class="font-data font-semibold tabular-nums text-ink">{{ totalFiltrado }}</span>
              {{ totalFiltrado === 1 ? 'coincidencia' : 'coincidencias' }} de
              <span class="font-data tabular-nums text-ink-soft">{{ apiTab?.total ?? 0 }}</span>
              {{ (apiTab?.total ?? 0) === 1 ? sustantivo.uno : sustantivo.varios }}
            </span>
            <span v-else-if="totalFiltrado">
              Mostrando
              <span class="font-data tabular-nums text-ink-soft">{{ desde }}–{{ hasta }}</span>
              de
              <span class="font-data tabular-nums text-ink-soft">{{ totalFiltrado }}</span>
              {{ totalFiltrado === 1 ? sustantivo.uno : sustantivo.varios }}
              <template v-if="tab === 'representantes' && nivelConsulta">
                · con estudiantes activos en {{ alcanceNivel }}
              </template>
            </span>
            <span v-else>Sin registros</span>
          </p>

          <label
            v-if="apiTab && tab !== 'secciones'"
            class="flex items-center gap-2 text-[12px] text-ink-muted"
          >
            Filas por página
            <span class="relative inline-flex">
              <select
                v-model.number="apiTab.size"
                class="h-10 appearance-none rounded-tag border border-line-field bg-surface pl-2.5 pr-8 font-data text-[13px] tabular-nums text-ink transition-colors focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus"
              >
                <option :value="10">10</option>
                <option :value="25">25</option>
                <option :value="50">50</option>
                <option :value="100">100</option>
              </select>
              <ChevronDownIcon
                class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
            </span>
          </label>
        </div>

        <!-- Error de carga de la pestaña -->
        <div
          v-if="apiTab && apiTab.error && tab !== 'horarios'"
          role="alert"
          class="m-4 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error md:m-5"
        >
          <p><span class="font-semibold">Error de carga.</span> {{ apiTab.error }}</p>
          <button
            type="button"
            class="text-[13px] font-semibold underline underline-offset-2"
            @click="recargarTab"
          >
            Reintentar
          </button>
        </div>

        <!-- Cargando la primera página -->
        <p
          v-if="apiTab && apiTab.loading && !datos[tab].length && tab !== 'horarios'"
          :class="sinRes"
        >
          Cargando {{ tabActual.label.toLowerCase() }}…
        </p>

        <!-- Aviso en Secciones cuando aún no hay ninguna registrada -->
        <div
          v-if="tab === 'secciones' && !datos.secciones.length && !apiTab.loading && !apiTab.cargandoTodos && !apiTab.error && !filtrando"
          class="px-4 pt-4 md:px-5"
        >
          <p :class="aviso2">
            {{
              puedeGestionar
                ? 'Aún no hay secciones registradas en este período. Usa las acciones de cada grado para crear la sección única (U) o dividida (A y B).'
                : 'Aún no hay secciones registradas para tu nivel.'
            }}
          </p>
        </div>

        <!-- Estado vacío general -->
        <div
          v-if="tab !== 'secciones' && tab !== 'horarios' && !listaTab.length && !(apiTab && (apiTab.loading || apiTab.cargandoTodos || apiTab.error))"
          class="px-4 py-14"
        >
          <div class="mx-auto max-w-[480px] text-center">
            <p class="text-[15px] font-semibold text-ink">{{ vacioTitulo }}</p>
            <p class="mt-1 text-[13px] leading-5 text-ink-muted">{{ vacioTexto }}</p>
            <button
              v-if="puedeGestionar"
              type="button"
              :class="[btnP, 'mt-4']"
              @click="abrirNuevo"
            >
              <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
              <span>{{ vacios[tab].boton }}</span>
            </button>
          </div>
        </div>

        <!-- Vista principal de Horarios: grilla semanal por sección -->
        <div v-if="tab === 'horarios'" class="border-t border-line-soft p-4 md:p-5">
          <HorarioGrilla
            :seccion="seccionGrilla"
            :hay-secciones="seccionesGrilla.length > 0"
            :bloques="bloquesGrilla.items"
            :horarios="semanaGrilla.items"
            :cargando="semanaGrilla.cargando"
            :cargando-bloques="bloquesGrilla.cargando"
            :cargando-secciones="seccionesGrillaCargando"
            :error="semanaGrilla.error"
            :error-bloques="bloquesGrilla.error"
            :error-secciones="seccionesGrillaError"
            :puede-gestionar="puedeGestionar"
            @crear="crearHorarioEn"
            @editar="abrirEditar"
            @eliminar="eliminar"
            @reintentar="recargarGrilla"
            @ir-secciones="tab = 'secciones'"
          />
        </div>

        <template v-else-if="listaTab.length || tab === 'secciones'">
          <div :class="tab === 'secciones' ? 'p-4 md:p-5' : ''">
            <SeccionesTabla
              v-if="tab === 'secciones'"
              :filas="filasPagina"
              :catalogo="catalogos.secciones"
              :grados="catalogos.grados"
              :periodo="periodoSeleccionado"
              :buscando="buscandoTab"
              :cargando="apiTab.cargandoTodos"
              :filtrando="filtrando"
              :puede-gestionar="puedeGestionar"
              @editar="abrirEditar"
              @eliminar="eliminar"
              @crear="crearSeccionEn"
              @ver-horario="verHorario"
              @reiniciar="reiniciarSecciones"
            />

            <RepresentantesTabla
              v-else-if="tab === 'representantes'"
              :filas="filasPagina"
              :estudiantes="estudiantesReps.items"
              :cargando-estudiantes="estudiantesReps.cargando"
              :buscando="buscandoTab"
              :cargando="apiTab.cargandoTodos"
              :filtrando="filtrando"
              :puede-gestionar="puedeGestionar"
              @editar="abrirEditar"
              @eliminar="eliminar"
            />

            <EstudiantesTabla
              v-else-if="tab === 'estudiantes'"
              :filas="filasPagina"
              :buscando="buscandoTab"
              :cargando="apiTab.cargandoTodos"
              :filtrando="filtrando"
              :puede-gestionar="puedeGestionar"
              @editar="abrirEditar"
              @eliminar="eliminar"
            />

            <AsignaturasTabla
              v-else-if="tab === 'asignaturas'"
              :filas="filasPagina"
              :buscando="buscandoTab"
              :cargando="apiTab.cargandoTodos"
              :filtrando="filtrando"
              :puede-gestionar="puedeGestionar"
              @editar="abrirEditar"
              @eliminar="eliminar"
            />

            <DocentesTabla
              v-else-if="tab === 'docentes'"
              :filas="filasPagina"
              :buscando="buscandoTab"
              :cargando="apiTab.cargandoTodos"
              :filtrando="filtrando"
              :puede-gestionar="puedeGestionar"
              @editar="abrirEditar"
              @eliminar="eliminar"
            />
          </div>

          <!-- Paginación -->
          <footer
            v-if="totalFiltrado > 0 && tab !== 'secciones'"
            class="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-4 py-3 md:px-5"
          >
            <p class="font-data text-[12px] tabular-nums text-ink-muted">
              Página {{ pg }} de {{ totalPaginas }}
              <span v-if="cargandoTab" class="ml-2 text-ink-soft">· actualizando…</span>
            </p>

            <nav class="flex items-center gap-1" aria-label="Paginación">
              <button
                type="button"
                class="w-10 px-0"
                :class="btnPag"
                :disabled="pg === 1 || cargandoTab"
                aria-label="Página anterior"
                @click="irPagina(pg - 1)"
              >
                <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
              </button>

              <template v-for="(b, i) in botonesPagina" :key="i">
                <span
                  v-if="b === '…'"
                  class="hidden h-10 w-6 items-center justify-center text-[12px] text-ink-muted sm:inline-flex"
                  aria-hidden="true"
                >
                  …
                </span>
                <button
                  v-else
                  type="button"
                  :aria-current="b === pg ? 'page' : undefined"
                  :aria-label="'Página ' + b"
                  class="hidden sm:inline-flex"
                  :class="[
                    btnPag,
                    b === pg
                      ? '!border-shell !bg-shell font-semibold !text-surface'
                      : '',
                  ]"
                  @click="irPagina(b)"
                >
                  {{ b }}
                </button>
              </template>

              <button
                type="button"
                class="w-10 px-0"
                :class="btnPag"
                :disabled="pg === totalPaginas || cargandoTab"
                aria-label="Página siguiente"
                @click="irPagina(pg + 1)"
              >
                <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </nav>
          </footer>
        </template>
      </section>
    </div>

    <!-- ═══════════ Panel lateral, confirmación y aviso ═══════════ -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-200"
        enter-from-class="opacity-0"
        leave-active-class="transition-opacity duration-150"
        leave-to-class="opacity-0"
      >
        <div
          v-if="panel.abierto"
          class="fixed inset-0 z-40 bg-ink/50"
          aria-hidden="true"
          @click="cerrarPanel"
        ></div>
      </Transition>

      <Transition
        enter-active-class="transition-transform duration-300 ease-out"
        enter-from-class="translate-x-full"
        leave-active-class="transition-transform duration-200 ease-in"
        leave-to-class="translate-x-full"
      >
        <aside
          v-if="panel.abierto"
          ref="panelRef"
          role="dialog"
          aria-modal="true"
          tabindex="-1"
          :aria-label="tituloPanel"
          class="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l border-line bg-surface font-ui text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] sm:max-w-[500px]"
          @keydown.esc="cerrarPanel"
        >
          <header class="flex shrink-0 items-center justify-between border-b border-line bg-surface px-6 py-4">
            <div>
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                {{ tabActual?.label }}
              </p>
              <h2 class="mt-0.5 text-[18px] font-semibold text-ink">{{ tituloPanel }}</h2>
            </div>
            <button
              type="button"
              aria-label="Cerrar panel"
              class="inline-flex h-9 w-9 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
              :class="focoAnillo"
              @click="cerrarPanel"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </header>

          <form class="flex min-h-0 flex-1 flex-col" @submit.prevent="guardar">
            <div class="relative flex-1 space-y-4 overflow-y-auto px-6 py-5">
              <p
                v-if="errorForm"
                role="alert"
                class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium leading-5 text-error"
              >
                {{ errorForm }}
              </p>

              <!-- Sección -->
              <template v-if="tab === 'secciones'">
                <!-- En edición: ficha en texto plano sin <select disabled> -->
                <div
                  v-if="panel.modo === 'editar'"
                  class="rounded-ctl border border-line bg-surface-inset p-3.5"
                >
                  <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Datos fijos de la sección
                  </p>
                  <dl class="mt-2.5 grid grid-cols-3 gap-3">
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Grado / año</dt>
                      <dd class="mt-0.5 text-[14px] font-medium text-ink">
                        {{ form.gradoNombre || gradoDelFormulario?.nombre || '—' }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Sección</dt>
                      <dd class="mt-0.5 font-data text-[14px] font-semibold text-ink">
                        {{ form.letra || '—' }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Período</dt>
                      <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                        {{ form.periodoLectivo || '—' }}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div v-else class="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label for="f-s-grado" :class="lbl">Grado / año</label>
                    <div class="relative mt-1.5">
                      <select id="f-s-grado" v-model="form.idGrado" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="g in catalogos.grados" :key="g.id" :value="g.id">
                          {{ g.nombre }} ({{ etiquetaNivel(g.nivel) }})
                        </option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>

                  <div>
                    <label for="f-s-formato" :class="lbl">Formato</label>
                    <div class="relative mt-1.5">
                      <select id="f-s-formato" v-model="form.formato" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option value="unica">Sección única (U)</option>
                        <option value="dividida">Secciones A y B</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>

                  <div>
                    <span :class="lbl">Secciones a crear</span>
                    <p :class="[nada, 'mt-2']">
                      {{
                        form.formato === 'unica'
                          ? 'Se creará la sección U.'
                          : form.formato === 'dividida'
                            ? 'Se crearán las secciones A y B.'
                            : 'Elige el formato para confirmar.'
                      }}
                    </p>
                  </div>

                  <div>
                    <label for="f-s-periodo" :class="lbl">Período lectivo</label>
                    <div class="relative mt-1.5">
                      <select id="f-s-periodo" v-model.number="form.periodoLectivo" required class="appearance-none pr-9 font-data tabular-nums" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="p in catalogos.periodos" :key="p.id ?? p.anio" :value="p.anio">
                          {{ p.anio }}{{ p.activo ? ' · activo' : '' }}{{ p.cerrado ? ' · cerrado' : '' }}
                        </option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                </div>

                <p v-if="catalogos.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[13px] font-medium text-error">
                  {{ catalogos.error }}
                  <button type="button" class="ml-2 font-semibold underline" @click="cargarCatalogos">Reintentar</button>
                </p>
                <p v-else-if="catalogos.cargando" :class="aviso2">Cargando catálogos…</p>
                <p v-else-if="!catalogos.grados.length || !catalogos.periodos.length" :class="aviso2">
                  No hay grados o períodos disponibles. Revisa la configuración del backend.
                </p>

                <div v-if="esSeccionEscuela" class="space-y-3 border-t border-line-soft pt-3">
                  <template v-if="panel.modo === 'crear'">
                    <div v-for="letra in letrasDelFormulario" :key="letra">
                      <label :for="`f-s-titular-${letra}`" :class="lbl">
                        Docente titular · Sección {{ letra }}
                        <span class="font-normal text-ink-muted">(opcional)</span>
                      </label>
                      <div class="relative mt-1.5">
                        <select
                          :id="`f-s-titular-${letra}`"
                          :value="form.titulares?.[letra] ?? null"
                          class="appearance-none pr-9"
                          :class="inp"
                          @change="fijarTitular(letra, $event.target.value)"
                        >
                          <option :value="null">Sin titular</option>
                          <option v-for="d in titulares.items" :key="d.id" :value="d.id">{{ nomDocente(d) }}</option>
                        </select>
                        <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                      </div>
                    </div>
                  </template>
                  <div v-else>
                    <label for="f-s-titular" :class="lbl">
                      Docente titular · Sección {{ form.letra }}
                      <span class="font-normal text-ink-muted">(opcional)</span>
                    </label>
                    <div class="relative mt-1.5">
                      <select id="f-s-titular" v-model.number="form.idDocenteTitular" class="appearance-none pr-9" :class="inp">
                        <option :value="null">Sin titular</option>
                        <option v-for="d in titulares.items" :key="d.id" :value="d.id">{{ nomDocente(d) }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <p v-if="titulares.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[13px] font-medium text-error">
                    {{ titulares.error }}
                    <button type="button" class="ml-2 font-semibold underline" @click="cargarTitulares">Reintentar</button>
                  </p>
                  <p v-else-if="titulares.cargando && !titulares.listo" :class="nada">Cargando docentes de Escuela…</p>
                  <p v-else-if="!titulares.items.length" :class="nada">Todavía no hay docentes de Escuela; puedes dejar las secciones sin titular.</p>
                </div>
                <p v-else class="rounded-ctl bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
                  El docente titular solo se asigna en secciones de Escuela. El horario de Liceo se organiza por bloques de materia.
                </p>

                <p v-if="panel.modo === 'editar'" class="text-[13px] leading-5 text-ink-muted">
                  El grado, la letra y el período no se pueden modificar. Para cambiar de formato (U frente a A y B) o de año lectivo, da de baja la sección actual y crea el otro formato.
                </p>
              </template>

              <!-- Representante -->
              <template v-else-if="tab === 'representantes'">
                <div class="grid gap-3 sm:grid-cols-2">
                  <div><label for="f-r-pn" :class="lbl">Primer nombre</label><input id="f-r-pn" v-model="form.primerNombre" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-r-sn" :class="lbl">Segundo nombre</label><input id="f-r-sn" v-model="form.segundoNombre" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-r-pa" :class="lbl">Primer apellido</label><input id="f-r-pa" v-model="form.primerApellido" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-r-sa" :class="lbl">Segundo apellido</label><input id="f-r-sa" v-model="form.segundoApellido" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                </div>
                <div><label for="f-tel" :class="lbl">Número telefónico</label><input id="f-tel" v-model="form.telefono" type="tel" maxlength="50" required class="font-data tabular-nums" :class="[inp, 'mt-1.5']"></div>
                <template v-if="!nivelFiltro && panel.modo === 'crear'">
                  <div>
                    <label for="f-r-nivel" :class="lbl">Nivel del estudiante que representará</label>
                    <div class="relative mt-1.5">
                      <select id="f-r-nivel" v-model="form.nivel" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="n in [NIVELES.LICEO, NIVELES.ESCUELA]" :key="n" :value="n">{{ etiquetaNivel(n) }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <p class="text-[13px] leading-5 text-ink-muted">
                    El nivel no se guarda en el representante: vincúlalo con un estudiante de {{ etiquetaNivel(form.nivel) || 'ese nivel' }} desde la pestaña Estudiantes.
                  </p>
                </template>
              </template>

              <!-- Estudiante -->
              <template v-else-if="tab === 'estudiantes'">
                <div class="grid gap-3 sm:grid-cols-2">
                  <div><label for="f-e-ced" :class="lbl">Cédula estudiantil</label><input id="f-e-ced" v-model="form.cedula" maxlength="20" required class="font-data tabular-nums" :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-e-fn" :class="lbl">Fecha de nacimiento</label><input id="f-e-fn" v-model="form.fechaNacimiento" type="date" required class="font-data tabular-nums [color-scheme:light]" :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-e-pn" :class="lbl">Primer nombre</label><input id="f-e-pn" v-model="form.primerNombre" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-e-sn" :class="lbl">Segundo nombre</label><input id="f-e-sn" v-model="form.segundoNombre" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-e-pa" :class="lbl">Primer apellido</label><input id="f-e-pa" v-model="form.primerApellido" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-e-sa" :class="lbl">Segundo apellido</label><input id="f-e-sa" v-model="form.segundoApellido" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                  <div>
                    <label for="f-e-grado" :class="lbl">Grado</label>
                    <div class="relative mt-1.5">
                      <select id="f-e-grado" v-model="form.idGrado" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="g in gradosDelFormulario" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <div>
                    <label for="f-e-seccion" :class="lbl">Sección registrada</label>
                    <div class="relative mt-1.5">
                      <select id="f-e-seccion" v-model.number="form.idSeccion" required class="appearance-none pr-9" :class="inp">
                        <option :value="null" disabled>Selecciona</option>
                        <option v-for="s in seccionesDelFormulario" :key="s.id" :value="s.id">
                          Sección {{ s.letra }} · {{ s.periodoLectivo }}
                        </option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                </div>

                <p v-if="catalogos.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[13px] font-medium text-error">
                  {{ catalogos.error }}
                  <button type="button" class="ml-2 font-semibold underline" @click="cargarCatalogos">Reintentar</button>
                </p>
                <p v-else-if="catalogos.cargando" :class="aviso2">Cargando grados y secciones…</p>
                <p v-else-if="!catalogos.secciones.length" :class="aviso2">
                  No hay secciones registradas. Créalas desde la pestaña Secciones antes de registrar estudiantes.
                </p>
                <p v-else class="text-[13px] text-ink-muted">
                  El estudiante se registra en una sección existente. No se crean secciones automáticamente.
                </p>

                <div class="border-t border-line-soft pt-3">
                  <label for="f-rep" :class="lbl">Representante</label>
                  <div v-if="form.idRepresentante" class="mt-2 flex flex-wrap gap-1.5">
                    <span :class="[tag, 'gap-1.5 bg-accent-soft text-accent border-accent/30']">
                      <span class="font-semibold">{{ representanteNombre }}</span>
                      <button type="button" class="font-bold hover:text-ink" aria-label="Quitar representante" @click="quitarRep">✕</button>
                    </span>
                  </div>
                  <p v-else :class="[nada, 'mt-1.5']">Sin representante vinculado</p>
                  <input id="f-rep" v-model="repBusq" type="search" placeholder="Buscar representante por nombre o apellido" autocomplete="off" :class="[inp, 'mt-2']">
                  <p v-if="repsFormulario.error" role="alert" class="mt-2 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[13px] font-medium text-error">
                    {{ repsFormulario.error }}
                    <button type="button" class="ml-2 font-semibold underline" @click="cargarRepsFormulario">Reintentar</button>
                  </p>
                  <p v-else-if="repsFormulario.cargando && !repsFormulario.listo" :class="[nada, 'mt-2']">Cargando representantes…</p>
                  <p v-else-if="!repOpciones.length" :class="aviso2">
                    Aún no hay representantes registrados. Puedes registrar uno aquí mismo sin salir del formulario.
                  </p>
                  <ul v-else-if="repBusq.trim() && !repInline.abierto" class="mt-1.5 overflow-hidden rounded-ctl border border-line bg-surface">
                    <li v-for="r in repCoincidencias" :key="r.id" class="border-b border-line-soft last:border-b-0">
                      <button type="button" class="flex min-h-10 w-full items-center justify-between gap-3 px-3 py-2 text-left text-[13px] transition-colors hover:bg-accent-soft" @click="agregarRep(r)">
                        <span class="font-medium text-ink">{{ nomPersona(r) }}</span>
                        <span class="font-data tabular-nums text-ink-muted">{{ r.telefono }}</span>
                      </button>
                    </li>
                    <li v-if="!repCoincidencias.length" class="px-3 py-2.5 text-[13px] text-ink-muted">Ningún representante coincide con la búsqueda.</li>
                  </ul>

                  <button v-if="!repInline.abierto" type="button" class="mt-2.5 text-[13px] font-semibold text-accent underline-offset-2 hover:underline" @click="abrirRepInline">
                    {{ repOpciones.length ? '+ Registrar un representante nuevo aquí' : '+ Registrar uno aquí' }}
                  </button>

                  <div v-if="repInline.abierto" class="mt-3 space-y-3 rounded-ctl border border-line bg-surface-inset p-3.5">
                    <p class="text-[13px] font-semibold text-ink">Registro rápido de representante</p>
                    <p v-if="repInline.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-3 py-2 text-[13px] font-medium text-error">{{ repInline.error }}</p>
                    <div class="grid gap-2.5 sm:grid-cols-2">
                      <div><label for="f-er-pn" :class="lbl">Primer nombre</label><input id="f-er-pn" v-model="repInline.form.primerNombre" maxlength="50" required :class="[inp, 'mt-1']"></div>
                      <div><label for="f-er-sn" :class="lbl">Segundo nombre</label><input id="f-er-sn" v-model="repInline.form.segundoNombre" maxlength="50" :class="[inp, 'mt-1']"></div>
                      <div><label for="f-er-pa" :class="lbl">Primer apellido</label><input id="f-er-pa" v-model="repInline.form.primerApellido" maxlength="50" required :class="[inp, 'mt-1']"></div>
                      <div><label for="f-er-sa" :class="lbl">Segundo apellido</label><input id="f-er-sa" v-model="repInline.form.segundoApellido" maxlength="50" :class="[inp, 'mt-1']"></div>
                    </div>
                    <div><label for="f-er-tel" :class="lbl">Número telefónico</label><input id="f-er-tel" v-model="repInline.form.telefono" type="tel" maxlength="50" required class="font-data tabular-nums" :class="[inp, 'mt-1']"></div>
                    <div class="flex gap-2">
                      <button type="button" :class="[btnS, 'flex-1']" @click="cerrarRepInline">Cancelar</button>
                      <button type="button" :class="[btnP, 'flex-1']" :disabled="repInline.guardando" @click="guardarRepInline">{{ repInline.guardando ? 'Guardando…' : 'Guardar representante' }}</button>
                    </div>
                    <p class="text-[12px] text-ink-muted">Los datos del estudiante se conservan y el representante quedará seleccionado automáticamente.</p>
                  </div>
                </div>
              </template>

              <!-- Asignatura -->
              <template v-else-if="tab === 'asignaturas'">
                <!-- En edición: ficha en texto plano para Grado y Período -->
                <div
                  v-if="panel.modo === 'editar'"
                  class="rounded-ctl border border-line bg-surface-inset p-3.5"
                >
                  <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Ubicación académica fija
                  </p>
                  <dl class="mt-2.5 grid grid-cols-2 gap-3">
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Grado / año (Liceo)</dt>
                      <dd class="mt-0.5 text-[14px] font-medium text-ink">
                        {{ gradoAsignaturaTexto }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Período lectivo</dt>
                      <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                        {{ form.periodoLectivo || '—' }}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div>
                  <label for="f-a-nom" :class="lbl">Nombre de la asignatura</label>
                  <input id="f-a-nom" v-model="form.nombre" maxlength="100" required :class="[inp, 'mt-1.5']">
                </div>

                <div v-if="panel.modo === 'crear'" class="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label for="f-a-grado" :class="lbl">Grado / año (Liceo)</label>
                    <div class="relative mt-1.5">
                      <select id="f-a-grado" v-model="form.idGrado" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="g in catalogoAsignaturas.grados" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <div>
                    <label for="f-a-periodo" :class="lbl">Período lectivo</label>
                    <div class="relative mt-1.5">
                      <select id="f-a-periodo" v-model.number="form.periodoLectivo" required class="appearance-none pr-9 font-data tabular-nums" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="p in catalogos.periodos" :key="p.id ?? p.anio" :value="p.anio">
                          {{ p.anio }}{{ p.activo ? ' · activo' : '' }}{{ p.cerrado ? ' · cerrado' : '' }}
                        </option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                </div>

                <p v-if="catalogoAsignaturas.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[13px] font-medium text-error">
                  {{ catalogoAsignaturas.error }}
                  <button type="button" class="ml-2 font-semibold underline" @click="cargarCatalogoAsignaturas">Reintentar</button>
                </p>
                <p v-else-if="catalogoAsignaturas.cargando && !catalogoAsignaturas.listo" :class="aviso2">Cargando grados y docentes de Liceo…</p>
                <p v-else-if="!catalogoAsignaturas.grados.length" :class="aviso2">
                  No hay grados de Liceo disponibles. Revisa la configuración del backend.
                </p>

                <div class="border-t border-line-soft pt-3">
                  <span :class="lbl">Docentes que dictan la asignatura</span>
                  <p :class="[nada, 'mt-1']">Solo docentes de Liceo. Puedes dejarla sin docentes y vincularlos después desde Editar.</p>
                  <div v-if="catalogoAsignaturas.docentes.length" class="mt-2 max-h-48 space-y-1 overflow-y-auto rounded-ctl border border-line bg-surface-inset p-2">
                    <label v-for="d in catalogoAsignaturas.docentes" :key="d.id" class="flex min-h-9 cursor-pointer items-center gap-2.5 rounded-tag px-2.5 py-1.5 text-[14px] text-ink transition-colors hover:bg-surface">
                      <input v-model="form.docenteIds" type="checkbox" :value="d.id" class="h-4 w-4 rounded-tag border-line-field text-accent focus:ring-accent-focus">
                      <span>{{ nomDocente(d) }}</span>
                    </label>
                  </div>
                  <p v-else-if="catalogoAsignaturas.listo" :class="[nada, 'mt-2']">Todavía no hay docentes de Liceo registrados.</p>
                </div>

                <p v-if="panel.modo === 'editar'" class="text-[13px] leading-5 text-ink-muted">
                  El grado y el período se definen al registrar. Para cambiarlos, da de baja la asignatura y créala de nuevo.
                </p>
              </template>

              <!-- Docente -->
              <template v-else-if="tab === 'docentes'">
                <div class="grid gap-3 sm:grid-cols-2">
                  <div><label for="f-d-pn" :class="lbl">Primer nombre</label><input id="f-d-pn" v-model="form.primerNombre" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-d-sn" :class="lbl">Segundo nombre</label><input id="f-d-sn" v-model="form.segundoNombre" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-d-pa" :class="lbl">Primer apellido</label><input id="f-d-pa" v-model="form.primerApellido" maxlength="50" required :class="[inp, 'mt-1.5']"></div>
                  <div><label for="f-d-sa" :class="lbl">Segundo apellido</label><input id="f-d-sa" v-model="form.segundoApellido" maxlength="50" :class="[inp, 'mt-1.5']"></div>
                </div>
                <div>
                  <label for="f-d-ced" :class="lbl">Cédula</label>
                  <input id="f-d-ced" v-model="form.cedula" maxlength="20" required inputmode="numeric" class="font-data tabular-nums" :class="[inp, 'mt-1.5']">
                </div>
                <div>
                  <label for="f-d-nivel" :class="lbl">Nivel educativo</label>
                  <div class="relative mt-1.5">
                    <select id="f-d-nivel" v-model="form.nivel" required class="appearance-none pr-9" :class="inp">
                      <option value="" disabled>Selecciona</option>
                      <option value="LICEO">Liceo</option>
                      <option value="ESCUELA">Escuela</option>
                    </select>
                    <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                  </div>
                </div>
                <p class="text-[13px] text-ink-muted">Las asignaturas que dicta se gestionan aparte, desde la pestaña Asignaturas.</p>
              </template>

              <!-- Horario -->
              <template v-else-if="tab === 'horarios'">
                <p v-if="catalogoHorarios.error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-3.5 py-2.5 text-[13px] font-medium text-error">
                  {{ catalogoHorarios.error }}
                </p>

                <!-- En edición: ficha en texto plano para Período y Sección -->
                <div
                  v-if="panel.modo === 'editar'"
                  class="rounded-ctl border border-line bg-surface-inset p-3.5"
                >
                  <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Sección y período del horario
                  </p>
                  <dl class="mt-2.5 grid grid-cols-2 gap-3">
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Sección de Liceo</dt>
                      <dd class="mt-0.5 text-[14px] font-medium text-ink">
                        {{ seccionHorarioTexto }}
                      </dd>
                    </div>
                    <div>
                      <dt class="text-[11px] font-semibold text-ink-muted">Período lectivo</dt>
                      <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                        {{ form.periodoLectivo || '—' }}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div class="grid gap-3 sm:grid-cols-2">
                  <template v-if="panel.modo === 'crear'">
                    <div>
                      <label for="f-h-periodo" :class="lbl">Período lectivo</label>
                      <div class="relative mt-1.5">
                        <select id="f-h-periodo" v-model.number="form.periodoLectivo" required class="appearance-none pr-9 font-data tabular-nums" :class="inp">
                          <option value="" disabled>Selecciona</option>
                          <option v-for="p in catalogos.periodos" :key="p.id ?? p.anio" :value="p.anio">
                            {{ p.anio }}{{ p.activo ? ' · activo' : '' }}
                          </option>
                        </select>
                        <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                      </div>
                    </div>
                    <div>
                      <label for="f-h-seccion" :class="lbl">Sección de Liceo</label>
                      <div class="relative mt-1.5">
                        <select id="f-h-seccion" v-model="form.idSeccion" required class="appearance-none pr-9" :class="inp">
                          <option value="" disabled>Selecciona</option>
                          <option v-for="s in seccionesDelHorario" :key="s.id" :value="s.id">
                            {{ s.gradoNombre || `Grado ${s.gradoNumero}` }} · {{ s.letra }} · {{ s.periodoLectivo }}
                          </option>
                        </select>
                        <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                      </div>
                    </div>
                  </template>

                  <div>
                    <label for="f-h-dia" :class="lbl">Día de la semana</label>
                    <div class="relative mt-1.5">
                      <select id="f-h-dia" v-model="form.diaSemana" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="d in dias" :key="d.v" :value="d.v">{{ d.l }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <div>
                    <label for="f-h-bloque" :class="lbl">Bloque</label>
                    <div class="relative mt-1.5">
                      <select id="f-h-bloque" v-model="form.idBloque" required class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>Selecciona</option>
                        <option v-for="b in catalogoHorarios.bloques" :key="b.id" :value="b.id">
                          {{ b.nombre || `Bloque ${b.numero ?? b.orden}` }} · {{ b.horaInicio.slice(0, 5) }}–{{ b.horaFin.slice(0, 5) }}
                        </option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                  </div>
                  <div>
                    <label for="f-h-asig" :class="lbl">Asignatura</label>
                    <div class="relative mt-1.5">
                      <select id="f-h-asig" v-model="form.idAsignatura" required :disabled="!seccionDelHorario" class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>{{ seccionDelHorario ? 'Selecciona' : 'Primero elige la sección' }}</option>
                        <option v-for="a in asignaturasDelHorario" :key="a.id" :value="a.id">{{ a.nombre }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                    <p v-if="seccionDelHorario && !asignaturasDelHorario.length" :class="aviso2">
                      No hay asignaturas para esa sección y período.
                      <button type="button" class="font-semibold underline" @click="irA('asignaturas')">Ir a Asignaturas</button>
                    </p>
                  </div>
                  <div>
                    <label for="f-h-doc" :class="lbl">Docente</label>
                    <div class="relative mt-1.5">
                      <select id="f-h-doc" v-model="form.idDocente" required :disabled="!form.idAsignatura" class="appearance-none pr-9" :class="inp">
                        <option value="" disabled>{{ form.idAsignatura ? 'Selecciona' : 'Primero elige la asignatura' }}</option>
                        <option v-for="d in docentesDelHorario" :key="d.id" :value="d.id">{{ nomDocente(d) }}</option>
                      </select>
                      <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    </div>
                    <p v-if="form.idAsignatura && !docentesDelHorario.length" class="mt-1 text-[12px] font-medium text-error">Esa asignatura aún no tiene docentes vinculados.</p>
                  </div>
                </div>
                <p class="text-[12px] text-ink-muted">Los horarios son por bloques académicos de Liceo; no se programan en Escuela.</p>
              </template>
            </div>

            <footer class="flex shrink-0 gap-3 border-t border-line bg-surface-inset px-6 py-4">
              <button type="button" :class="[btnS, 'flex-1']" @click="cerrarPanel">Cancelar</button>
              <button type="submit" :class="[btnP, 'flex-1']" :disabled="guardando">{{ guardando ? 'Guardando…' : 'Guardar' }}</button>
            </footer>
          </form>
        </aside>
      </Transition>

      <!-- Confirmación -->
      <div
        v-if="confirmacion"
        class="fixed inset-0 z-[70] grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="confirmacion = null"
        @keydown.esc="confirmacion = null"
      >
        <div
          ref="confirmRef"
          role="alertdialog"
          aria-modal="true"
          tabindex="-1"
          :aria-label="confirmacion.titulo"
          class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
          @keydown.esc="confirmacion = null"
        >
          <h2 class="text-[16px] font-semibold text-ink">{{ confirmacion.titulo }}</h2>
          <p class="mt-2 text-[14px] leading-5 text-ink-soft">{{ confirmacion.texto }}</p>
          <div class="mt-5 flex justify-end gap-2">
            <button type="button" :class="btnS" @click="confirmacion = null">Cancelar</button>
            <button
              type="button"
              class="inline-flex h-10 items-center justify-center rounded-ctl bg-error px-4 text-[15px] font-medium text-surface transition-opacity hover:opacity-90"
              :class="focoAnillo"
              @click="confirmar"
            >
              {{ confirmacion.boton }}
            </button>
          </div>
        </div>
      </div>

      <!-- Aviso -->
      <p
        v-if="aviso"
        role="status"
        class="fixed bottom-6 right-6 z-[80] rounded-ctl border border-line border-l-[3px] border-l-ok bg-surface px-4 py-3 font-ui text-[14px] font-medium text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
      >
        {{ aviso }}
      </p>
    </Teleport>
  </div>
</template>

<style scoped>
.gestion-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.gestion-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.gestion-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.gestion-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.gestion-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.gestion-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>