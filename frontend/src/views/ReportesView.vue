<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  onBeforeRouteLeave,
  onBeforeRouteUpdate,
  useRoute,
  useRouter,
} from 'vue-router'
import ReporteFicha from '@/components/reportes/ReporteFicha.vue'
import ReporteIncidente from '@/components/reportes/ReporteIncidente.vue'
import { nomEst } from '@/components/gestion-academica/helpers'
import { esAdministrador, etiquetaNivel } from '@/services/auth'
import { buscarEstudiantes, obtenerEstudiante } from '@/services/estudiantes'
import {
  actualizarReporte,
  crearReporte,
  descargarArchivoReporte,
  descargarPdfReporte,
  eliminarReporte,
  etiquetaCategoria,
  etiquetaGravedad,
  listarReportes,
  obtenerReporte,
  quitarArchivoReporte,
  subirArchivoReporte,
} from '@/services/reportes'

const route = useRoute()
const router = useRouter()

const reportes = ref([])
const cargando = ref(true)
const guardando = ref(false)
const error = ref('')
const exito = ref('')
const paginaActual = ref(1)
const reportesPorPagina = 10
const totalReportes = ref(0)

const filtros = ref({
  idEstudiante: null,
  gravedad: '',
  categoria: '',
  nivel: '',
})

const hayFiltros = computed(() =>
  Boolean(
    filtros.value.idEstudiante
      || filtros.value.gravedad
      || filtros.value.categoria
      || filtros.value.nivel,
  ),
)

// Buscador on-demand: el backend no filtra reportes por texto de estudiante,
// así que se resuelve el id con /estudiantes/buscar y se filtra por id en el
// servidor. Nunca se carga el catálogo completo de estudiantes.
const terminoEstudiante = ref('')
const resultadosEstudiante = ref([])
const estudianteSeleccionado = ref(null)
const buscandoEstudiante = ref(false)
const errorBusquedaEstudiante = ref('')

// La vista se controla por query para no crear rutas nuevas: el guard de
// permisos y el menú siguen usando únicamente el nombre `reportes`.
const vista = computed(() =>
  ['nuevo', 'editar'].includes(route.query.vista) ? 'formulario' : 'listado',
)
const idEdicion = computed(() =>
  route.query.vista === 'editar' && route.query.id ? Number(route.query.id) : null,
)
const verId = computed(() => (route.query.ver ? Number(route.query.ver) : null))

const reporteFicha = ref(null)
const estudianteFicha = ref(null)
const cargandoFicha = ref(false)
const errorFicha = ref('')
const exportandoPdf = ref(false)

const reporteEdicion = ref(null)
const cargandoEdicion = ref(false)
const errorEdicion = ref('')
const idEliminando = ref(null)

const formularioRef = ref(null)
const fichaEstado = ref(null)
const modalEliminar = ref(null)
let permitirNavegacion = false

const claseCelda = 'cell'
const claseEncabezado = 'cell cell-head'

let solicitudCarga = 0
let temporizadorFiltros = null
let temporizadorEstudiante = null
let solicitudEstudiante = 0
let temporizadorToast = null
let toastPausado = false

function programarCierreToast() {
  clearTimeout(temporizadorToast)
  if (!exito.value || toastPausado) return
  temporizadorToast = setTimeout(() => {
    exito.value = ''
  }, 4500)
}

function pausarToast() {
  toastPausado = true
  clearTimeout(temporizadorToast)
}

function reanudarToast() {
  toastPausado = false
  programarCierreToast()
}

watch(exito, (mensaje) => {
  clearTimeout(temporizadorToast)
  if (mensaje) programarCierreToast()
})

// El formulario avisa cuando tiene cambios sin guardar. Se usa tanto en los
// botones de la vista como en los guards de vue-router para no perder ediciones
// al navegar por el menú o al cerrar la pestaña.
function confirmarSalidaFormulario() {
  if (permitirNavegacion || !formularioRef.value?.hayCambiosSinGuardar) return true
  return window.confirm(
    'Tienes cambios sin guardar en el reporte. ¿Deseas salir de todos modos?',
  )
}

onBeforeRouteUpdate(() => confirmarSalidaFormulario())
onBeforeRouteLeave(() => confirmarSalidaFormulario())

watch(idEliminando, async (id) => {
  if (!id) return
  await nextTick()
  modalEliminar.value?.focus()
})

async function cargarReportes() {
  const solicitud = ++solicitudCarga
  cargando.value = true
  error.value = ''

  try {
    const respuesta = await listarReportes({
      page: paginaActual.value,
      size: reportesPorPagina,
      idEstudiante: filtros.value.idEstudiante || undefined,
      gravedad: filtros.value.gravedad || undefined,
      categoria: filtros.value.categoria || undefined,
      nivel: filtros.value.nivel || undefined,
    })
    if (solicitud !== solicitudCarga) return
    reportes.value = respuesta.items
    totalReportes.value = respuesta.total
    const paginas = Math.max(1, Math.ceil(respuesta.total / reportesPorPagina))
    if (paginaActual.value > paginas) {
      paginaActual.value = paginas
      cargarReportes()
      return
    }
  } catch (e) {
    if (solicitud !== solicitudCarga) return
    reportes.value = []
    totalReportes.value = 0
    error.value = e?.message || 'No se pudieron cargar los reportes.'
  } finally {
    if (solicitud === solicitudCarga) cargando.value = false
  }
}

const totalPaginas = computed(() =>
  Math.max(1, Math.ceil(totalReportes.value / reportesPorPagina)),
)

const reportesPaginados = computed(() => reportes.value)

// Métricas presentacionales de la página actual para el panel de resumen.
// Se calculan sobre los reportes ya cargados; no cambian la consulta al backend.
const totalEnPagina = computed(() => reportes.value.length)
const gravesEnPagina = computed(
  () => reportes.value.filter((reporte) => reporte.gravedad === 'GRAVE').length,
)
const conductualesEnPagina = computed(
  () => reportes.value.filter((reporte) => reporte.categoria === 'CONDUCTUAL').length,
)
const academicosEnPagina = computed(
  () => reportes.value.filter((reporte) => reporte.categoria === 'ACADEMICO').length,
)
const conAdjuntoEnPagina = computed(
  () => reportes.value.filter((reporte) => Boolean(reporte.archivoNombre)).length,
)
const porcentajeConductual = computed(() =>
  totalEnPagina.value
    ? Math.round((conductualesEnPagina.value / totalEnPagina.value) * 100)
    : 0,
)
const porcentajeAcademico = computed(() =>
  totalEnPagina.value ? 100 - porcentajeConductual.value : 0,
)

function irPagina(n) {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  if (destino === paginaActual.value) return
  paginaActual.value = destino
  cargarReportes()
}

watch(
  () => [filtros.value.gravedad, filtros.value.categoria, filtros.value.nivel],
  () => {
    paginaActual.value = 1
    clearTimeout(temporizadorFiltros)
    temporizadorFiltros = setTimeout(() => {
      temporizadorFiltros = null
      cargarReportes()
    }, 300)
  },
)

async function buscarEstudianteFiltro() {
  clearTimeout(temporizadorEstudiante)
  const texto = terminoEstudiante.value.trim()
  if (texto.length < 2) {
    resultadosEstudiante.value = []
    errorBusquedaEstudiante.value = ''
    return
  }

  const solicitud = ++solicitudEstudiante
  buscandoEstudiante.value = true
  errorBusquedaEstudiante.value = ''
  resultadosEstudiante.value = []

  try {
    const { items } = await buscarEstudiantes(texto, { size: 8 })
    if (solicitud !== solicitudEstudiante) return
    if (!items.length) {
      errorBusquedaEstudiante.value = 'No se encontró ningún estudiante con ese dato.'
      return
    }
    resultadosEstudiante.value = items
  } catch (e) {
    if (solicitud !== solicitudEstudiante) return
    errorBusquedaEstudiante.value = e?.message || 'No se pudo buscar al estudiante.'
  } finally {
    if (solicitud === solicitudEstudiante) buscandoEstudiante.value = false
  }
}

watch(terminoEstudiante, () => {
  clearTimeout(temporizadorEstudiante)
  resultadosEstudiante.value = []
  errorBusquedaEstudiante.value = ''

  if (
    estudianteSeleccionado.value
    && terminoEstudiante.value.trim() === estudianteSeleccionado.value.cedula
  ) {
    return
  }

  if (filtros.value.idEstudiante != null) {
    filtros.value.idEstudiante = null
    estudianteSeleccionado.value = null
    paginaActual.value = 1
    cargarReportes()
  } else {
    estudianteSeleccionado.value = null
  }

  if (terminoEstudiante.value.trim().length >= 2) {
    temporizadorEstudiante = setTimeout(() => {
      temporizadorEstudiante = null
      buscarEstudianteFiltro()
    }, 350)
  }
})

function seleccionarEstudianteFiltro(estudiante) {
  estudianteSeleccionado.value = estudiante
  terminoEstudiante.value = estudiante.cedula || estudiante.nombre || ''
  resultadosEstudiante.value = []
  errorBusquedaEstudiante.value = ''
  filtros.value.idEstudiante = estudiante.id
  paginaActual.value = 1
  cargarReportes()
}

function limpiarEstudianteFiltro() {
  clearTimeout(temporizadorEstudiante)
  solicitudEstudiante += 1
  terminoEstudiante.value = ''
  resultadosEstudiante.value = []
  errorBusquedaEstudiante.value = ''
  estudianteSeleccionado.value = null
  if (filtros.value.idEstudiante != null) {
    filtros.value.idEstudiante = null
    paginaActual.value = 1
    cargarReportes()
  }
}

function limpiarFiltros() {
  clearTimeout(temporizadorEstudiante)
  solicitudEstudiante += 1
  terminoEstudiante.value = ''
  resultadosEstudiante.value = []
  estudianteSeleccionado.value = null
  errorBusquedaEstudiante.value = ''
  filtros.value = { idEstudiante: null, gravedad: '', categoria: '', nivel: '' }
  paginaActual.value = 1
  cargarReportes()
}

async function cargarFicha(id) {
  reporteFicha.value = null
  estudianteFicha.value = null
  errorFicha.value = ''
  if (!id) return

  cargandoFicha.value = true
  await nextTick()
  fichaEstado.value?.focus()
  try {
    const reporte = await obtenerReporte(id)
    reporteFicha.value = reporte
    try {
      estudianteFicha.value = await obtenerEstudiante(reporte.idEstudiante)
    } catch {
      // El DTO ya trae nombre, cédula y nivel; grado/sección quedan como "—".
      estudianteFicha.value = null
    }
  } catch (e) {
    errorFicha.value = e?.message || 'No se pudo cargar la ficha del reporte.'
  } finally {
    cargandoFicha.value = false
  }
}

watch(verId, cargarFicha, { immediate: true })

watch(
  [vista, idEdicion],
  async ([modo, id]) => {
    reporteEdicion.value = null
    errorEdicion.value = ''
    if (modo !== 'formulario' || !id) return

    cargandoEdicion.value = true
    try {
      reporteEdicion.value = await obtenerReporte(id)
    } catch (e) {
      errorEdicion.value = e?.message || 'No se pudo cargar el reporte a editar.'
    } finally {
      cargandoEdicion.value = false
    }
  },
  { immediate: true },
)

onMounted(cargarReportes)
onBeforeUnmount(() => {
  clearTimeout(temporizadorFiltros)
  clearTimeout(temporizadorEstudiante)
  clearTimeout(temporizadorToast)
  solicitudCarga += 1
  solicitudEstudiante += 1
})

function irNuevo() {
  error.value = ''
  exito.value = ''
  router.push({ name: 'reportes', query: { vista: 'nuevo' } })
}

function irEditar(id) {
  error.value = ''
  exito.value = ''
  router.push({ name: 'reportes', query: { vista: 'editar', id: String(id) } })
}

function volverListado() {
  if (!confirmarSalidaFormulario()) return
  permitirNavegacion = true
  router.push({ name: 'reportes' }).finally(() => {
    permitirNavegacion = false
  })
}

function cerrarExito() {
  clearTimeout(temporizadorToast)
  exito.value = ''
}

function abrirFicha(id) {
  router.push({ name: 'reportes', query: { ...route.query, ver: String(id) } })
}

function cerrarFicha() {
  const consulta = { ...route.query }
  delete consulta.ver
  router.push({ name: 'reportes', query: consulta })
}

function formatearFecha(fecha) {
  const dia = String(fecha ?? '').slice(0, 10)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dia)) return '—'
  const meses = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
  const [anio, mes, numeroDia] = dia.split('-')
  return `${Number(numeroDia)} ${meses[Number(mes) - 1] || mes} ${anio}`
}

// Iniciales seguras ante caracteres compuestos; es puramente presentacional.
function iniciales(nombre) {
  const partes = String(nombre || '').trim().split(/\s+/).filter(Boolean)
  if (!partes.length) return '—'
  const primera = [...partes[0]][0] || ''
  const segunda = partes.length > 1 ? ([...partes[1]][0] || '') : ''
  return `${primera}${segunda}`.toUpperCase() || '—'
}

const claseTipo = (categoria) =>
  categoria === 'ACADEMICO'
    ? 'pill pill-academic'
    : 'pill pill-conductual'

function claseGravedad(gravedad) {
  return gravedad === 'GRAVE'
    ? 'pill pill-grave'
    : 'pill pill-mild'
}

function guardarDescarga({ blob, nombre }, nombrePorDefecto) {
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')

  enlace.href = url
  enlace.download = nombre || nombrePorDefecto
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  // Revocar de inmediato puede cancelar la descarga en algunos navegadores.
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}

async function descargarAdjunto(reporte) {
  try {
    guardarDescarga(
      await descargarArchivoReporte(reporte.id),
      `reporte-${reporte.id}`,
    )
  } catch (e) {
    error.value = e?.message || 'No se pudo descargar el adjunto.'
  }
}

async function descargarPdf(reporte) {
  if (exportandoPdf.value) return
  exportandoPdf.value = true
  errorFicha.value = ''
  try {
    guardarDescarga(
      await descargarPdfReporte(reporte.id),
      `reporte-${reporte.id}.pdf`,
    )
  } catch (e) {
    errorFicha.value = e?.message || 'No se pudo generar el PDF del reporte.'
  } finally {
    exportandoPdf.value = false
  }
}

async function guardarReporte(datos) {
  guardando.value = true
  error.value = ''
  exito.value = ''

  try {
    const id = idEdicion.value
    const guardado = id
      ? await actualizarReporte(id, datos)
      : await crearReporte(datos)

    let avisoAdjunto = ''
    try {
      if (datos.quitarAdjunto && guardado.archivoNombre) {
        await quitarArchivoReporte(guardado.id)
      }
      if (datos.archivo) {
        await subirArchivoReporte(guardado.id, datos.archivo)
      }
    } catch (e) {
      avisoAdjunto = ` El reporte se guardó, pero el adjunto no pudo actualizarse: ${
        e?.message || 'inténtalo de nuevo desde la ficha.'
      }`
    }

    await cargarReportes()
    exito.value = `Reporte #${guardado.id} ${id ? 'actualizado' : 'registrado'}.${avisoAdjunto}`
    permitirNavegacion = true
    router.push({ name: 'reportes', query: { ver: String(guardado.id) } }).finally(() => {
      permitirNavegacion = false
    })
  } catch (e) {
    error.value = e?.message || 'No se pudo guardar el reporte.'
  } finally {
    guardando.value = false
  }
}

async function eliminarReporteConfirmado() {
  const id = idEliminando.value
  if (!id) return

  idEliminando.value = null
  error.value = ''
  try {
    await eliminarReporte(id)
    await cargarReportes()
    router.push({ name: 'reportes' })
    exito.value = `Reporte #${id} eliminado.`
  } catch (e) {
    error.value = e?.message || 'No se pudo eliminar el reporte.'
  }
}
</script>

<template>
  <main class="reportes-view">
    <div v-if="error" role="alert" class="alert alert-error">
      <span>{{ error }}</span>
      <button type="button" class="btn btn-secondary btn-sm" @click="cargarReportes">
        Reintentar
      </button>
    </div>

    <div
      v-if="exito && vista === 'listado' && !verId"
      class="toast"
      role="status"
      @mouseenter="pausarToast"
      @mouseleave="reanudarToast"
      @focusin="pausarToast"
      @focusout="reanudarToast"
    >
      <span class="toast-text">{{ exito }}</span>
      <button type="button" class="toast-close" aria-label="Cerrar notificación" @click="cerrarExito">
        ×
      </button>
    </div>

    <div v-if="vista === 'listado'" class="view-stack">
      <header class="page-head">
        <div class="page-head-text">
          <p class="eyebrow">Reportes</p>
          <h1 class="page-title">Historial de reportes</h1>
          <p class="page-meta">
            Incidencias conductuales y académicas ·
            {{ totalReportes }} {{ totalReportes === 1 ? 'registro' : 'registros' }}
          </p>
        </div>
        <button type="button" class="btn btn-primary" @click="irNuevo">
          <svg aria-hidden="true" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Nuevo reporte
        </button>
      </header>

      <section class="kpi-strip" aria-label="Métricas del historial">
        <div class="kpi">
          <span class="kpi-label">
            <span class="kpi-dot kpi-dot--brand" aria-hidden="true"></span>
            Total
          </span>
          <span class="kpi-value">{{ totalReportes }}</span>
          <span class="kpi-hint">{{ hayFiltros ? 'coincidencias' : 'en el historial' }}</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">
            <span class="kpi-dot kpi-dot--neutral" aria-hidden="true"></span>
            En página
          </span>
          <span class="kpi-value">{{ totalEnPagina }}</span>
          <span class="kpi-hint">de {{ reportesPorPagina }} por página</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">
            <span class="kpi-dot kpi-dot--warn" aria-hidden="true"></span>
            Graves
          </span>
          <span class="kpi-value">{{ gravesEnPagina }}</span>
          <span class="kpi-hint">en esta página</span>
        </div>
        <div class="kpi">
          <span class="kpi-label">
            <span class="kpi-dot kpi-dot--success" aria-hidden="true"></span>
            Adjuntos
          </span>
          <span class="kpi-value">{{ conAdjuntoEnPagina }}</span>
          <span class="kpi-hint">en esta página</span>
        </div>
        <div class="kpi-composition">
          <div class="composition-head">
            <span class="kpi-label">Composición</span>
            <span class="composition-counts">
              {{ conductualesEnPagina }} conductuales · {{ academicosEnPagina }} académicas
            </span>
          </div>
          <div
            class="composition-bar"
            role="img"
            :aria-label="`Distribución de esta página: ${conductualesEnPagina} conductuales y ${academicosEnPagina} académicas`"
          >
            <span
              class="composition-segment composition-segment--conductual"
              :style="{ width: `${porcentajeConductual}%` }"
            ></span>
            <span
              class="composition-segment composition-segment--academico"
              :style="{ width: `${porcentajeAcademico}%` }"
            ></span>
          </div>
          <div class="composition-legend">
            <span>
              <i class="dot dot-conductual" aria-hidden="true"></i>
              Conductual <strong>{{ porcentajeConductual }}%</strong>
            </span>
            <span>
              <i class="dot dot-academico" aria-hidden="true"></i>
              Académica <strong>{{ porcentajeAcademico }}%</strong>
            </span>
          </div>
        </div>
      </section>

      <section class="panel table-panel" aria-label="Lista de reportes">
        <div class="toolbar">
          <div class="field field-student">
            <label for="filtro-estudiante">Buscar estudiante</label>
            <div class="search-shell">
              <svg
                aria-hidden="true"
                class="search-icon"
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
              >
                <circle cx="11" cy="11" r="7" />
                <path d="M20 20l-3.5-3.5" />
              </svg>
              <input
                id="filtro-estudiante"
                v-model="terminoEstudiante"
                type="search"
                autocomplete="off"
                placeholder="Cédula, nombre o apellido"
                class="control control--search"
              />
              <button
                v-if="terminoEstudiante || estudianteSeleccionado"
                type="button"
                class="field-clear"
                @click="limpiarEstudianteFiltro"
              >
                Limpiar
              </button>
              <ul v-if="resultadosEstudiante.length" class="suggestions">
                <li v-for="est in resultadosEstudiante" :key="est.id">
                  <button
                    type="button"
                    class="suggestion-item"
                    @click="seleccionarEstudianteFiltro(est)"
                  >
                    <span class="suggestion-title">{{ nomEst(est) }}</span>
                    <span class="suggestion-meta">
                      V-{{ est.cedula }} · {{ etiquetaNivel(est.nivel) }}
                    </span>
                  </button>
                </li>
              </ul>
            </div>
            <p v-if="errorBusquedaEstudiante" role="alert" class="field-note field-note-error">
              {{ errorBusquedaEstudiante }}
            </p>
            <p v-else-if="buscandoEstudiante" role="status" class="field-note">
              Buscando…
            </p>
            <p v-else-if="estudianteSeleccionado" role="status" class="field-note field-note-ok">
              Filtrando por {{ nomEst(estudianteSeleccionado) }}
            </p>
          </div>

          <div class="segmented" role="group" aria-label="Gravedad del reporte">
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': !filtros.gravedad }"
              :aria-pressed="!filtros.gravedad ? 'true' : 'false'"
              @click="filtros.gravedad = ''"
            >
              Todas
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.gravedad === 'LEVE' }"
              :aria-pressed="filtros.gravedad === 'LEVE' ? 'true' : 'false'"
              @click="filtros.gravedad = 'LEVE'"
            >
              Leve
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.gravedad === 'GRAVE' }"
              :aria-pressed="filtros.gravedad === 'GRAVE' ? 'true' : 'false'"
              @click="filtros.gravedad = 'GRAVE'"
            >
              Grave
            </button>
          </div>

          <div class="segmented" role="group" aria-label="Tipo de reporte">
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': !filtros.categoria }"
              :aria-pressed="!filtros.categoria ? 'true' : 'false'"
              @click="filtros.categoria = ''"
            >
              Todos
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.categoria === 'CONDUCTUAL' }"
              :aria-pressed="filtros.categoria === 'CONDUCTUAL' ? 'true' : 'false'"
              @click="filtros.categoria = 'CONDUCTUAL'"
            >
              Conductual
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.categoria === 'ACADEMICO' }"
              :aria-pressed="filtros.categoria === 'ACADEMICO' ? 'true' : 'false'"
              @click="filtros.categoria = 'ACADEMICO'"
            >
              Académico
            </button>
          </div>

          <div v-if="esAdministrador" class="segmented" role="group" aria-label="Nivel educativo">
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': !filtros.nivel }"
              :aria-pressed="!filtros.nivel ? 'true' : 'false'"
              @click="filtros.nivel = ''"
            >
              Todos
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.nivel === 'ESCUELA' }"
              :aria-pressed="filtros.nivel === 'ESCUELA' ? 'true' : 'false'"
              @click="filtros.nivel = 'ESCUELA'"
            >
              Escuela
            </button>
            <button
              type="button"
              class="segmented-btn"
              :class="{ 'is-active': filtros.nivel === 'LICEO' }"
              :aria-pressed="filtros.nivel === 'LICEO' ? 'true' : 'false'"
              @click="filtros.nivel = 'LICEO'"
            >
              Liceo
            </button>
          </div>

          <button
            v-if="hayFiltros"
            type="button"
            class="btn btn-ghost btn-sm toolbar-clear"
            @click="limpiarFiltros"
          >
            Limpiar todo
          </button>
        </div>

        <div v-if="!cargando && totalReportes === 0" class="empty-state">
          <span class="empty-icon-frame" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
              <path d="M14 3v5h5M9 13h6M9 17h4" />
            </svg>
          </span>
          <p class="empty-title">No hay reportes para mostrar</p>
          <p class="empty-text">
            {{ hayFiltros ? 'Prueba con otros filtros o limpia la búsqueda.' : 'Todavía no se registró ningún reporte.' }}
          </p>
          <button
            v-if="!hayFiltros"
            type="button"
            class="btn btn-primary"
            @click="irNuevo"
          >
            <svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Registrar el primer reporte
          </button>
          <button
            v-else
            type="button"
            class="btn btn-secondary btn-sm"
            @click="limpiarFiltros"
          >
            Limpiar filtros
          </button>
        </div>

        <div v-else class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th scope="col" :class="claseEncabezado">Estudiante</th>
                <th scope="col" :class="claseEncabezado">Fecha</th>
                <th scope="col" :class="claseEncabezado">Reporte</th>
                <th scope="col" :class="claseEncabezado">Detalle</th>
                <th scope="col" :class="claseEncabezado"><span class="sr-only">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              <template v-if="cargando">
                <tr v-for="fila in 5" :key="`cargando-${fila}`">
                  <td v-for="columna in 5" :key="`columna-${columna}`" :class="claseCelda">
                    <span class="skeleton-line"></span>
                  </td>
                </tr>
              </template>
              <template v-else>
                <tr
                  v-for="reporte in reportesPaginados"
                  :key="reporte.id"
                  class="data-row"
                >
                  <td
                    :class="[
                      claseCelda,
                      reporte.gravedad === 'GRAVE' ? 'cell-grave' : '',
                    ]"
                  >
                    <div class="student-cell">
                      <span class="avatar" aria-hidden="true">
                        {{ iniciales(reporte.estudiante) }}
                      </span>
                      <span class="student-body">
                        <span
                          class="cell-strong student-name"
                          :title="reporte.estudiante || undefined"
                        >
                          {{ reporte.estudiante || '—' }}
                        </span>
                        <span v-if="reporte.cedula || reporte.nivel" class="cell-meta">
                          {{
                            [
                              reporte.cedula ? `V-${reporte.cedula}` : '',
                              reporte.nivel ? etiquetaNivel(reporte.nivel) : '',
                            ].filter(Boolean).join(' · ')
                          }}
                        </span>
                      </span>
                    </div>
                  </td>
                  <td :class="claseCelda">
                    <span class="cell-strong block">{{ formatearFecha(reporte.fecha) }}</span>
                    <span v-if="reporte.hora" class="cell-meta block">{{ reporte.hora }}</span>
                  </td>
                  <td :class="claseCelda">
                    <div class="pill-stack">
                      <span
                        :class="claseTipo(reporte.categoria)"
                        :title="`Tipo de reporte: ${etiquetaCategoria(reporte.categoria)}`"
                      >
                        {{ etiquetaCategoria(reporte.categoria) }}
                      </span>
                      <span
                        :class="claseGravedad(reporte.gravedad)"
                        :title="`Gravedad: ${etiquetaGravedad(reporte.gravedad)}`"
                      >
                        {{ etiquetaGravedad(reporte.gravedad) }}
                      </span>
                    </div>
                  </td>
                  <td :class="[claseCelda, 'cell-detail']">
                    <p class="detail-text" :title="reporte.incidencia || undefined">
                      {{ reporte.incidencia || 'Sin descripción registrada.' }}
                    </p>
                    <p class="detail-meta">
                      {{ reporte.docente || 'Docente no registrado' }}
                      <template v-if="reporte.asignatura"> · {{ reporte.asignatura }}</template>
                    </p>
                  </td>
                  <td :class="claseCelda">
                    <div class="row-actions">
                      <button
                        class="btn btn-outline btn-sm"
                        type="button"
                        @click="abrirFicha(reporte.id)"
                      >
                        Ver
                      </button>
                      <button
                        class="btn btn-quiet btn-sm"
                        type="button"
                        @click="irEditar(reporte.id)"
                      >
                        Editar
                      </button>
                    </div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <footer v-if="!cargando && totalReportes > 0" class="table-foot">
          <p class="table-count">
            Mostrando {{ reportes.length ? (paginaActual - 1) * reportesPorPagina + 1 : 0 }}–{{ Math.min(paginaActual * reportesPorPagina, totalReportes) }} de {{ totalReportes }} {{ totalReportes === 1 ? 'reporte' : 'reportes' }}
          </p>
          <nav class="pager" aria-label="Paginación de reportes">
            <button
              type="button"
              class="pager-btn"
              :disabled="paginaActual === 1 || cargando"
              @click="irPagina(paginaActual - 1)"
            >
              Anterior
            </button>
            <span class="pager-status">Página {{ paginaActual }} de {{ totalPaginas }}</span>
            <button
              type="button"
              class="pager-btn"
              :disabled="paginaActual === totalPaginas || cargando"
              @click="irPagina(paginaActual + 1)"
            >
              Siguiente
            </button>
          </nav>
        </footer>
      </section>
    </div>

    <section v-else class="view-stack form-view">
      <header class="page-head">
        <div>
          <p class="eyebrow">Reportes</p>
          <h1 class="page-title">
            {{ idEdicion ? `Editar reporte #${idEdicion}` : 'Nuevo reporte' }}
          </h1>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" @click="volverListado">
          ← Volver al historial
        </button>
      </header>

      <p v-if="cargandoEdicion" class="notice">
        Cargando reporte…
      </p>

      <ReporteIncidente
        ref="formularioRef"
        :key="idEdicion || 'nuevo'"
        :guardando="guardando"
        :reporte="reporteEdicion"
        :error-carga="errorEdicion"
        @cancel="volverListado"
        @submit="guardarReporte"
      />
    </section>

    <div
      v-if="verId && !reporteFicha && vista === 'listado'"
      class="modal-backdrop"
      @click.self="cerrarFicha"
    >
      <section
        ref="fichaEstado"
        role="dialog"
        aria-modal="true"
        aria-label="Ficha del reporte"
        tabindex="-1"
        class="modal-card focus:outline-none"
        @keydown.esc="cerrarFicha"
      >
        <template v-if="cargandoFicha">
          <p class="m-0 text-sm font-semibold text-[#414752]">Cargando ficha del reporte…</p>
          <div class="skeleton-line mt-3 w-full"></div>
          <div class="skeleton-line mt-2 w-2/3"></div>
        </template>
        <template v-else>
          <h2 class="modal-title">No se pudo cargar la ficha</h2>
          <p v-if="errorFicha" role="alert" class="modal-text">{{ errorFicha }}</p>
          <div class="modal-actions">
            <button type="button" class="btn btn-secondary" @click="cerrarFicha">
              Cerrar
            </button>
            <button type="button" class="btn btn-primary" @click="cargarFicha(verId)">
              Reintentar
            </button>
          </div>
        </template>
      </section>
    </div>

    <ReporteFicha
      v-if="reporteFicha && vista === 'listado'"
      :reporte="reporteFicha"
      :estudiante="estudianteFicha"
      :cargando="cargandoFicha"
      :error="errorFicha"
      :exportando-pdf="exportandoPdf"
      @cerrar="cerrarFicha"
      @editar="irEditar"
      @eliminar="idEliminando = $event"
      @descargar="descargarAdjunto"
      @exportar-pdf="descargarPdf"
    />

    <div
      v-if="idEliminando"
      class="modal-backdrop modal-backdrop--top"
      @click.self="idEliminando = null"
      @keydown.esc="idEliminando = null"
    >
      <section
        ref="modalEliminar"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="eliminar-reporte-titulo"
        tabindex="-1"
        class="modal-card focus:outline-none"
        @keydown.esc="idEliminando = null"
      >
        <h2 id="eliminar-reporte-titulo" class="modal-title">
          Eliminar reporte #{{ idEliminando }}
        </h2>
        <p class="modal-text">
          El reporte se dará de baja y dejará de aparecer en el historial. Esta acción no se puede deshacer desde la interfaz.
        </p>
        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" @click="idEliminando = null">
            Cancelar
          </button>
          <button type="button" class="btn btn-danger" @click="eliminarReporteConfirmado">
            Eliminar
          </button>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
/* ───────────── Tokens ───────────── */
.reportes-view {
  --line: rgba(15, 23, 42, 0.08);
  --line-strong: rgba(15, 23, 42, 0.14);
  --line-soft: rgba(15, 23, 42, 0.05);
  --surface: #fff;
  --surface-muted: #f8fafc;
  --ink: #16202b;
  --ink-soft: #64748b;
  --ink-faint: #8b95a3;
  --brand: #304bbc;
  --brand-strong: #253d9f;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --radius-panel: 20px;
  --radius-inner: 12px;
  --radius-control: 10px;
  --radius-sm: 8px;
  --radius-badge: 6px;
  --shadow-panel:
    0 1px 2px rgba(15, 23, 42, 0.04),
    0 10px 24px -20px rgba(15, 23, 42, 0.22);
  --shadow-clay:
    0 14px 28px -8px rgba(30, 41, 59, 0.1),
    0 4px 10px -2px rgba(48, 75, 188, 0.06),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  color: var(--ink);
  /* Compensación superior para la barra institucional (h-16) antes del eyebrow. */
  padding-top: 88px;
}

.view-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-view {
  margin-inline: auto;
  width: 100%;
  max-width: 1000px;
}

/* ───────────── Encabezado ───────────── */
.page-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.page-head-text {
  min-width: 0;
}

.eyebrow {
  margin: 0;
  color: var(--ink-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
}

.page-title {
  margin: 2px 0 0;
  color: var(--ink);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.024em;
}

.page-meta {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

/* ───────────── Franja de métricas ───────────── */
.kpi-strip {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-panel);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-clay);
}

.kpi {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
  padding: 12px 16px;
  border-left: 1px solid var(--line);
}

.kpi:nth-child(odd) {
  border-left: 0;
}

.kpi:nth-child(n + 3) {
  border-top: 1px solid var(--line);
}

.kpi-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.075em;
  text-transform: uppercase;
}

.kpi-value {
  color: #182832;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
}

.kpi-hint {
  overflow: hidden;
  color: var(--ink-faint);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kpi-composition {
  display: grid;
  grid-column: 1 / -1;
  gap: 6px;
  padding: 12px 16px;
  border-top: 1px solid var(--line);
}

.kpi-dot {
  width: 7px;
  height: 7px;
  flex-shrink: 0;
  border-radius: 999px;
}

.kpi-dot--brand {
  background: #304bbc;
}

.kpi-dot--warn {
  background: #d97706;
}

.kpi-dot--success {
  background: #059669;
}

.kpi-dot--neutral {
  background: #c3cad4;
}

.composition-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 2px 12px;
}

.composition-counts {
  color: var(--ink-soft);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.composition-bar {
  display: flex;
  height: 6px;
  overflow: hidden;
  border-radius: 3px;
  background: rgba(15, 23, 42, 0.06);
}

.composition-segment {
  height: 100%;
  transition: width 260ms var(--ease-out);
}

.composition-segment--conductual {
  background: #7c8fd8;
}

.composition-segment--academico {
  background: #7cba94;
}

.composition-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  color: var(--ink-soft);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.composition-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.composition-legend strong {
  color: var(--ink);
  font-weight: 700;
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
}

.dot-conductual {
  background: #7c8fd8;
}

.dot-academico {
  background: #7cba94;
}

/* ───────────── Superficies ───────────── */
.panel {
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-panel);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-clay);
}

.table-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ───────────── Botones ───────────── */
.btn {
  display: inline-flex;
  min-height: 38px;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 14px;
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  font-size: 13px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 160ms ease,
    border-color 160ms ease,
    color 160ms ease,
    box-shadow 160ms var(--ease-out);
}

.btn:active {
  transform: scale(0.97);
}

.btn:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.btn-sm {
  min-height: 30px;
  padding: 0 9px;
  border-radius: var(--radius-sm);
  font-size: 11.5px;
}

.btn-primary {
  border-color: rgba(255, 255, 255, 0.18);
  background: linear-gradient(180deg, #3a57cf 0%, var(--brand) 100%);
  color: #fff;
  box-shadow:
    0 10px 20px -6px rgba(48, 75, 188, 0.45),
    0 4px 8px -2px rgba(48, 75, 188, 0.22),
    inset 0 2px 2px rgba(255, 255, 255, 0.32),
    inset 0 -3px 6px rgba(15, 23, 42, 0.22);
}

.btn-secondary {
  border-color: var(--line);
  background: #fff;
  color: #334155;
}

.btn-outline {
  border-color: rgba(48, 75, 188, 0.26);
  background: #fff;
  color: var(--brand);
}

.btn-quiet,
.btn-ghost {
  border-color: transparent;
  background: transparent;
  color: #475569;
  font-weight: 600;
}

.btn-danger {
  border-color: #b23b32;
  background: #b23b32;
  color: #fff;
  box-shadow: 0 1px 2px rgba(178, 59, 50, 0.28);
}

@media (hover: hover) and (pointer: fine) {
  .btn-primary:hover {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
  }

  .btn-secondary:hover {
    border-color: var(--line-strong);
    background: #f6f8fb;
  }

  .btn-outline:hover {
    border-color: rgba(48, 75, 188, 0.42);
    background: #eef1fa;
  }

  .btn-quiet:hover,
  .btn-ghost:hover {
    background: rgba(15, 23, 42, 0.04);
    color: #1f2937;
  }

  .btn-danger:hover {
    border-color: #8a1c14;
    background: #8a1c14;
  }
}

/* ───────────── Barra de filtros ───────────── */
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 8px 10px;
  padding: 11px 18px 12px;
  border-top: 1px solid var(--line-soft);
  border-bottom: 1px solid var(--line-soft);
  background: #fcfdff;
}

.field {
  display: grid;
  min-width: 0;
  gap: 4px;
  color: #414b57;
  font-size: 11px;
  font-weight: 600;
}

.field-student {
  position: relative;
  flex: 1 1 260px;
  min-width: 190px;
}

.toolbar-clear {
  align-self: flex-end;
  margin-left: auto;
}

.search-shell {
  position: relative;
}

.search-icon {
  position: absolute;
  top: 50%;
  left: 11px;
  color: var(--ink-faint);
  pointer-events: none;
  transform: translateY(-50%);
}

.control {
  width: 100%;
  min-height: 36px;
  padding: 7px 11px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background: #fff;
  color: var(--ink);
  font-size: 13px;
  font-weight: 400;
  transition:
    border-color 150ms ease,
    box-shadow 150ms ease;
}

.control:focus {
  outline: none;
  border-color: #3454c5;
  box-shadow: 0 0 0 3px rgba(52, 84, 197, 0.14);
}

.control--search {
  padding-right: 58px;
  padding-left: 33px;
}

.field-clear {
  position: absolute;
  top: 50%;
  right: 7px;
  padding: 3px 5px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 700;
  cursor: pointer;
  transform: translateY(-50%);
  transition:
    color 150ms ease,
    transform 150ms var(--ease-out);
}

.field-clear:active {
  transform: translateY(-50%) scale(0.94);
}

.field-clear:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 1px;
}

.field-note {
  margin: 0;
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 400;
}

.field-note-error {
  color: #8a1c14;
  font-weight: 600;
}

.field-note-ok {
  color: #285d3b;
  font-weight: 600;
}

.suggestions {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  z-index: 40;
  width: 100%;
  min-width: 220px;
  max-height: 16rem;
  margin: 0;
  padding: 4px;
  overflow-y: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-control);
  background: #fff;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.06),
    0 18px 40px -20px rgba(15, 23, 42, 0.32);
  list-style: none;
  transform-origin: top left;
  animation: pop-in 160ms var(--ease-out) both;
}

.suggestion-item {
  display: flex;
  width: 100%;
  flex-direction: column;
  align-items: flex-start;
  gap: 1px;
  padding: 7px 9px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition:
    background-color 150ms ease,
    transform 120ms var(--ease-out);
}

.suggestion-item:active {
  transform: scale(0.99);
}

.suggestion-title {
  color: #1b2a2f;
  font-size: 13px;
  font-weight: 600;
}

.suggestion-meta {
  color: #59606c;
  font-size: 11px;
}

@media (hover: hover) and (pointer: fine) {
  .suggestion-item:hover {
    background: #eef3fb;
  }

  .field-clear:hover {
    color: #1f2937;
    text-decoration: underline;
  }
}

/* ───────────── Controles segmentados ───────────── */
.segmented {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border: 1px solid rgba(255, 255, 255, 0.7);
  border-radius: var(--radius-inner);
  background: linear-gradient(180deg, #e9eef6 0%, #f1f5fa 100%);
  box-shadow:
    inset 0 2px 5px rgba(15, 23, 42, 0.1),
    inset 0 -1px 2px rgba(255, 255, 255, 0.9);
}

.segmented-btn {
  min-height: 32px;
  padding: 0 12px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: #475569;
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 180ms ease,
    color 180ms ease,
    box-shadow 180ms var(--ease-out);
}

.segmented-btn:active {
  transform: scale(0.97);
}

.segmented-btn:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.segmented-btn.is-active {
  background: rgba(255, 255, 255, 0.96);
  color: #182832;
  font-weight: 700;
  box-shadow:
    0 4px 10px -2px rgba(30, 41, 59, 0.12),
    0 1px 3px rgba(15, 23, 42, 0.04),
    inset 0 2px 2px rgba(255, 255, 255, 1),
    inset 0 -2px 3px rgba(148, 163, 184, 0.14);
}

@media (hover: hover) and (pointer: fine) {
  .segmented-btn:not(.is-active):hover {
    background: rgba(255, 255, 255, 0.65);
    color: #1f2937;
  }
}

/* ───────────── Tabla ───────────── */
.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  min-width: 720px;
  table-layout: fixed;
  border-collapse: collapse;
  text-align: left;
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.data-table th:nth-child(1),
.data-table td:nth-child(1) {
  width: 26%;
}

.data-table th:nth-child(2),
.data-table td:nth-child(2) {
  width: 13.5%;
}

.data-table th:nth-child(3),
.data-table td:nth-child(3) {
  width: 15.5%;
}

.data-table th:nth-child(5),
.data-table td:nth-child(5) {
  width: 138px;
}

.cell {
  padding: 11px 14px;
  border-bottom: 1px solid var(--line-soft);
  vertical-align: middle;
  white-space: nowrap;
}

.data-table th:first-child,
.data-table td:first-child {
  padding-left: 17px;
}

.cell-head {
  padding-top: 8px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--line);
  background: #f9fafb;
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
  white-space: nowrap;
}

.data-row {
  transition: background-color 150ms ease;
}

.data-row:last-child .cell {
  border-bottom: 0;
}

.cell-grave {
  box-shadow: inset 3px 0 0 #d59a13;
}

.cell-strong {
  font-weight: 600;
}

.cell-meta {
  color: #7b8492;
  font-size: 11px;
}

.student-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
}

.avatar {
  display: grid;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  place-items: center;
  border: 1px solid rgba(48, 75, 188, 0.14);
  border-radius: 10px;
  background: #eef1fa;
  color: var(--brand-strong);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.02em;
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
}

.student-body {
  display: block;
  min-width: 0;
}

.student-name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.student-body .cell-meta {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-detail {
  white-space: normal;
}

.detail-text {
  display: -webkit-box;
  overflow: hidden;
  margin: 0;
  color: #334155;
  font-size: 12px;
  line-height: 1.45;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.detail-meta {
  margin: 3px 0 0;
  overflow: hidden;
  color: #7b8492;
  font-size: 11px;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pill-stack {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
}

.row-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
}

.row-actions .btn {
  min-height: 28px;
  padding: 0 8px;
  font-size: 11.5px;
}

.pill {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  padding: 2px 7px;
  border: 1px solid transparent;
  border-radius: 8px;
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1.5;
  letter-spacing: 0.01em;
  white-space: nowrap;
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
}

.pill-academic {
  border-color: rgba(40, 93, 59, 0.2);
  background: #eef7f1;
  color: #285d3b;
}

.pill-conductual {
  border-color: rgba(37, 61, 159, 0.18);
  background: #eef1fa;
  color: #253d9f;
}

.pill-grave {
  border-color: rgba(114, 82, 11, 0.16);
  background: #faedc8;
  color: #72520b;
}

.pill-mild {
  border-color: rgba(40, 93, 59, 0.14);
  background: #d9f1e2;
  color: #285d3b;
}

@media (hover: hover) and (pointer: fine) {
  .data-row:hover {
    background: #f7f9fc;
  }
}

/* ───────────── Carga y vacío ───────────── */
.skeleton-line {
  display: block;
  height: 11px;
  border-radius: 5px;
  background: #e8ebf0;
  animation: pulse-soft 1.4s ease-in-out infinite;
}

.cell:nth-child(1) .skeleton-line {
  width: 78%;
}

.cell:nth-child(2) .skeleton-line {
  width: 68%;
}

.cell:nth-child(3) .skeleton-line {
  width: 58%;
}

.cell:nth-child(4) .skeleton-line {
  width: 92%;
}

.cell:nth-child(5) .skeleton-line {
  width: 72%;
}

.empty-state {
  display: grid;
  min-height: 240px;
  margin: 16px;
  padding: 28px 24px;
  place-content: center;
  justify-items: center;
  gap: 0;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-inner);
  background: rgba(248, 250, 252, 0.88);
  box-shadow:
    0 8px 18px -10px rgba(30, 41, 59, 0.12),
    0 2px 6px -2px rgba(48, 75, 188, 0.05),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -2px 5px rgba(148, 163, 184, 0.1);
  text-align: center;
}

.empty-icon-frame {
  display: grid;
  width: 54px;
  height: 54px;
  place-items: center;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-inner);
  background: #eef1fa;
  color: var(--ink-faint);
  box-shadow:
    0 4px 10px -4px rgba(48, 75, 188, 0.18),
    inset 0 1.5px 2px rgba(255, 255, 255, 0.85),
    inset 0 -2px 3px rgba(148, 163, 184, 0.12);
}

.empty-title {
  margin: 12px 0 2px;
  color: #1e323d;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.empty-text {
  max-width: 34ch;
  margin: 0 0 14px;
  color: #475569;
  font-size: 12.5px;
  line-height: 1.5;
}

/* ───────────── Paginación ───────────── */
.table-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  min-height: 54px;
  padding: 10px 18px;
  border-top: 1px solid rgba(15, 23, 42, 0.07);
  background: rgba(248, 250, 252, 0.7);
}

.table-count {
  margin: 0;
  color: var(--ink-faint);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}

.pager {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  color: #59606c;
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}

.pager-btn {
  min-height: 30px;
  padding: 0 10px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: #fff;
  color: #414752;
  font-size: 11.5px;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 150ms ease,
    border-color 150ms ease;
}

.pager-btn:active {
  transform: scale(0.97);
}

.pager-btn:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.pager-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

@media (hover: hover) and (pointer: fine) {
  .pager-btn:not(:disabled):hover {
    border-color: rgba(15, 23, 42, 0.22);
    background: #f6f8fb;
  }
}

/* ───────────── Toast ───────────── */
.toast {
  position: fixed;
  top: 5rem;
  right: 1.5rem;
  z-index: 70;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  max-width: min(26rem, calc(100vw - 2rem));
  padding: 12px 14px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(14px);
  box-shadow:
    0 14px 28px -8px rgba(30, 41, 59, 0.14),
    0 4px 10px -2px rgba(48, 75, 188, 0.08),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  animation: toast-in 260ms var(--ease-out) both;
}

.toast-text {
  flex: 1;
  min-width: 0;
  color: #1e323d;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.toast-close {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #64748b;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 150ms ease,
    color 150ms ease;
}

.toast-close:active {
  transform: scale(0.92);
}

@media (hover: hover) and (pointer: fine) {
  .toast-close:hover {
    background: rgba(15, 23, 42, 0.06);
    color: #1e293b;
  }
}

.toast-close:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

@keyframes toast-in {
  from {
    opacity: 0;
    transform: translateY(-8px) scale(0.97);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

/* ───────────── Avisos ───────────── */
.alert {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  font-size: 13px;
  font-weight: 600;
}

.alert-error {
  border-color: rgba(178, 59, 50, 0.22);
  background: #fdf1f0;
  color: #8a1c14;
}

.notice {
  margin: 0;
  padding: 8px 14px;
  border: 1px solid rgba(48, 75, 188, 0.12);
  border-radius: var(--radius-control);
  background: #eef3fb;
  color: #233e47;
  font-size: 13px;
}

/* ───────────── Modales ───────────── */
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(12, 28, 34, 0.55);
  animation: backdrop-in 180ms ease-out both;
}

.modal-backdrop--top {
  z-index: 60;
}

.modal-card {
  width: 100%;
  max-width: 28rem;
  padding: 22px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(14px);
  box-shadow:
    0 14px 28px -8px rgba(30, 41, 59, 0.14),
    0 4px 10px -2px rgba(48, 75, 188, 0.08),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  animation: modal-in 220ms var(--ease-out) both;
}

.modal-title {
  margin: 0;
  color: #1b2a47;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.modal-text {
  margin: 8px 0 0;
  color: #59606c;
  font-size: 13.5px;
  line-height: 1.55;
}

.modal-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 18px;
}

/* ───────────── Responsive ───────────── */
@media (max-width: 639px) {
  .toolbar {
    padding-inline: 14px;
  }

  .toolbar-clear {
    width: 100%;
    margin-left: 0;
  }

  .cell {
    padding-inline: 12px;
  }

  .data-table th:first-child,
  .data-table td:first-child {
    padding-left: 15px;
  }

  .toast {
    right: 1rem;
    left: 1rem;
    max-width: none;
  }
}

@media (min-width: 900px) {
  .kpi-strip {
    grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(250px, 1.35fr);
  }

  .kpi:nth-child(n + 3) {
    border-top: 0;
  }

  .kpi:nth-child(3) {
    border-left: 1px solid var(--line);
  }

  .kpi-composition {
    grid-column: auto;
    border-top: 0;
    border-left: 1px solid var(--line);
  }
}

/* ───────────── Movimiento y accesibilidad ───────────── */
@keyframes pop-in {
  from {
    opacity: 0;
    transform: translateY(-4px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@keyframes backdrop-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes fade-only {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes modal-in {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes pulse-soft {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.45;
  }
}

@media (prefers-reduced-motion: reduce) {
  .btn,
  .pager-btn,
  .data-row,
  .suggestion-item,
  .field-clear,
  .segmented-btn,
  .toast-close,
  .composition-segment {
    transition-duration: 1ms;
  }

  .btn:active,
  .pager-btn:active,
  .field-clear:active,
  .suggestion-item:active,
  .segmented-btn:active,
  .toast-close:active {
    transform: none;
  }

  .field-clear:active {
    transform: translateY(-50%);
  }

  .modal-backdrop,
  .modal-card,
  .suggestions,
  .toast {
    animation: fade-only 180ms ease both;
  }

  .skeleton-line {
    animation: none;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .kpi-strip,
  .panel,
  .toast,
  .modal-card {
    background: #fff;
    backdrop-filter: none;
  }
}
</style>