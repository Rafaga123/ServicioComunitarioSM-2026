<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  onBeforeRouteLeave,
  onBeforeRouteUpdate,
  useRoute,
  useRouter,
} from 'vue-router'
import {
  ArrowPathIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MagnifyingGlassIcon,
  PlusIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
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
const actualizadoA = ref('')
const paginaActual = ref(1)
const reportesPorPagina = ref(10)
const totalReportes = ref(0)

const filtros = ref({
  idEstudiante: null,
  gravedad: '',
  categoria: '',
  nivel: '',
})

const cantidadFiltros = computed(
  () =>
    [
      filtros.value.idEstudiante,
      filtros.value.gravedad,
      filtros.value.categoria,
      filtros.value.nivel,
    ].filter(Boolean).length,
)

const hayFiltros = computed(() => cantidadFiltros.value > 0)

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
const busquedaEstudianteRef = ref(null)
const tabHistorialRef = ref(null)
const tabFormularioRef = ref(null)
let permitirNavegacion = false

let solicitudCarga = 0
let temporizadorFiltros = null
let temporizadorEstudiante = null
let solicitudEstudiante = 0
let temporizadorToast = null
let toastPausado = false

const enfocarBusqueda = () => {
  if (vista.value === 'listado' && window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => busquedaEstudianteRef.value?.focus())
  }
}

const marcarActualizado = () => {
  actualizadoA.value = new Intl.DateTimeFormat('es-VE', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).format(new Date())
}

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
      size: reportesPorPagina.value,
      idEstudiante: filtros.value.idEstudiante || undefined,
      gravedad: filtros.value.gravedad || undefined,
      categoria: filtros.value.categoria || undefined,
      nivel: filtros.value.nivel || undefined,
    })
    if (solicitud !== solicitudCarga) return
    reportes.value = respuesta.items
    totalReportes.value = respuesta.total
    const paginasTotales = Math.max(1, Math.ceil(respuesta.total / reportesPorPagina.value))
    if (paginaActual.value > paginasTotales) {
      paginaActual.value = paginasTotales
      cargarReportes()
      return
    }
    marcarActualizado()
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
  Math.max(1, Math.ceil(totalReportes.value / reportesPorPagina.value)),
)
const desde = computed(() =>
  totalReportes.value ? (paginaActual.value - 1) * reportesPorPagina.value + 1 : 0,
)
const hasta = computed(() =>
  Math.min(paginaActual.value * reportesPorPagina.value, totalReportes.value),
)
const cargandoInicial = computed(() => cargando.value && !reportes.value.length)

// Cifras de alcance explícito para la línea de resumen del listado.
const gravesEnPagina = computed(
  () => reportes.value.filter((reporte) => reporte.gravedad === 'GRAVE').length,
)
const conAdjuntoEnPagina = computed(
  () => reportes.value.filter((reporte) => Boolean(reporte.archivoNombre)).length,
)

const paginas = computed(() => {
  const total = totalPaginas.value
  const actual = paginaActual.value
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)

  const numeros = new Set([1, total, actual - 1, actual, actual + 1])
  if (actual <= 4) [2, 3, 4, 5].forEach((n) => numeros.add(n))
  if (actual >= total - 3) [total - 4, total - 3, total - 2, total - 1].forEach((n) => numeros.add(n))

  const ordenados = [...numeros].filter((n) => n >= 1 && n <= total).sort((a, b) => a - b)
  return ordenados.flatMap((n, i) => (i && n - ordenados[i - 1] > 1 ? ['…', n] : [n]))
})

function irPagina(n) {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  if (destino === paginaActual.value) return
  paginaActual.value = destino
  cargarReportes()
  nextTick(() => {
    document.getElementById('rep-tabla')?.scrollIntoView({ block: 'nearest' })
  })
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

watch(reportesPorPagina, () => {
  clearTimeout(temporizadorFiltros)
  paginaActual.value = 1
  cargarReportes()
})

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
  enfocarBusqueda()
}

function limpiarFiltros() {
  clearTimeout(temporizadorEstudiante)
  clearTimeout(temporizadorFiltros)
  solicitudEstudiante += 1
  terminoEstudiante.value = ''
  resultadosEstudiante.value = []
  estudianteSeleccionado.value = null
  errorBusquedaEstudiante.value = ''
  filtros.value = { idEstudiante: null, gravedad: '', categoria: '', nivel: '' }
  paginaActual.value = 1
  cargarReportes()
  enfocarBusqueda()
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

onMounted(() => {
  cargarReportes()
  enfocarBusqueda()
})

onBeforeUnmount(() => {
  clearTimeout(temporizadorFiltros)
  clearTimeout(temporizadorEstudiante)
  clearTimeout(temporizadorToast)
  solicitudCarga += 1
  solicitudEstudiante += 1
})

function irNuevo() {
  if (vista.value === 'formulario' && !idEdicion.value) return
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
  if (vista.value === 'listado') return
  if (!confirmarSalidaFormulario()) return
  permitirNavegacion = true
  router.push({ name: 'reportes' }).finally(() => {
    permitirNavegacion = false
    enfocarBusqueda()
  })
}

function alNavegarPestanas(evento) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(evento.key)) return
  evento.preventDefault()

  if (evento.key === 'Home' || (evento.key === 'ArrowLeft' && vista.value === 'formulario')) {
    volverListado()
    nextTick(() => tabHistorialRef.value?.focus())
    return
  }

  if (evento.key === 'End' || (evento.key === 'ArrowRight' && vista.value === 'listado')) {
    irNuevo()
    nextTick(() => tabFormularioRef.value?.focus())
  }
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
    exito.value = `Reporte N.º ${guardado.id} ${id ? 'actualizado' : 'registrado'}.${avisoAdjunto}`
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
    exito.value = `Reporte N.º ${id} eliminado.`
  } catch (e) {
    error.value = e?.message || 'No se pudo eliminar el reporte.'
  }
}

const anchosEsqueleto = ['w-10', 'w-28', 'w-36', 'w-28', 'w-full max-w-[300px]', 'w-24']
const claseCampo =
  'h-10 w-full rounded-ctl border border-line-field bg-surface text-[15px] text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus'
const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <div
    class="reportes-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <header class="flex flex-wrap items-start justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Reportes
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            {{
              vista === 'formulario'
                ? idEdicion
                  ? `Editar reporte N.º ${idEdicion}`
                  : 'Registrar reporte'
                : 'Historial de reportes'
            }}
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <template v-if="vista === 'listado'">
              <span>
                <span class="font-data tabular-nums text-ink-soft">{{ totalReportes }}</span>
                {{ totalReportes === 1 ? 'registro' : 'registros' }}
              </span>
              <span class="text-line" aria-hidden="true">·</span>
              <span v-if="hayFiltros">
                <span class="font-data tabular-nums text-ink-soft">{{ cantidadFiltros }}</span>
                {{ cantidadFiltros === 1 ? 'filtro activo' : 'filtros activos' }}
              </span>
              <span v-else>Todos los registros</span>
              <span class="text-line" aria-hidden="true">·</span>
              <span>
                {{ actualizadoA ? 'Actualizado' : 'Sin actualizar' }}
                <span v-if="actualizadoA" class="font-data tabular-nums text-ink-soft">
                  {{ actualizadoA }}
                </span>
              </span>
            </template>
            <template v-else>
              <span>
                {{
                  idEdicion
                    ? 'Modificación de incidencia y respaldo reglamentario'
                    : 'Registro de incidencia conductual o académica con respaldo reglamentario'
                }}
              </span>
            </template>
          </p>
        </div>

        <div v-if="vista === 'listado'" class="ml-auto flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-ctl border border-line-field bg-surface px-3.5 text-[15px] font-medium text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-50"
            :class="focoAnillo"
            :disabled="cargando"
            @click="cargarReportes"
          >
            <ArrowPathIcon
              class="h-[18px] w-[18px]"
              :class="{ 'animate-spin motion-reduce:animate-none': cargando }"
              aria-hidden="true"
            />
            <span class="hidden sm:inline">{{ cargando ? 'Cargando…' : 'Actualizar' }}</span>
            <span class="sr-only sm:hidden">
              {{ cargando ? 'Cargando reportes' : 'Actualizar reportes' }}
            </span>
          </button>

          <button
            type="button"
            class="inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-ctl bg-accent px-4 text-[15px] font-medium text-surface transition-colors hover:bg-accent-strong"
            :class="focoAnillo"
            @click="irNuevo"
          >
            <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>Nuevo reporte</span>
          </button>
        </div>
      </header>

      <nav
        class="mt-5 flex items-center gap-6 border-b border-line"
        role="tablist"
        aria-label="Tareas del módulo de reportes"
        @keydown="alNavegarPestanas"
      >
        <button
          id="tab-historial"
          ref="tabHistorialRef"
          type="button"
          role="tab"
          :aria-selected="vista === 'listado' ? 'true' : 'false'"
          :tabindex="vista === 'listado' ? 0 : -1"
          aria-controls="panel-historial"
          class="inline-flex h-11 items-center gap-2 border-b-2 px-1 text-[14px] transition-colors"
          :class="[
            focoAnillo,
            vista === 'listado'
              ? 'border-accent font-semibold text-accent'
              : 'border-transparent font-medium text-ink-muted hover:text-ink',
          ]"
          @click="volverListado"
        >
          <span>Historial de reportes</span>
          <span
            class="rounded-tag bg-surface-head px-1.5 py-0.5 font-data text-[12px] font-medium tabular-nums text-ink-soft"
          >
            {{ totalReportes }}
          </span>
        </button>

        <button
          id="tab-formulario"
          ref="tabFormularioRef"
          type="button"
          role="tab"
          :aria-selected="vista === 'formulario' ? 'true' : 'false'"
          :tabindex="vista === 'formulario' ? 0 : -1"
          aria-controls="panel-formulario"
          class="inline-flex h-11 items-center gap-2 border-b-2 px-1 text-[14px] transition-colors"
          :class="[
            focoAnillo,
            vista === 'formulario'
              ? 'border-accent font-semibold text-accent'
              : 'border-transparent font-medium text-ink-muted hover:text-ink',
          ]"
          @click="irNuevo"
        >
          <span>{{ idEdicion ? `Editar reporte N.º ${idEdicion}` : 'Registrar reporte' }}</span>
        </button>
      </nav>

      <div
        v-if="error"
        role="alert"
        class="mt-4 flex flex-wrap items-start justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] leading-5 text-error"
      >
        <p><span class="font-semibold">Error de operación.</span> {{ error }}</p>
        <button
          type="button"
          class="shrink-0 text-[13px] font-semibold underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-error"
          @click="cargarReportes"
        >
          Reintentar
        </button>
      </div>

      <div
        v-if="exito && vista === 'listado' && !verId"
        role="status"
        class="fixed right-6 top-20 z-50 flex max-w-[min(26rem,calc(100vw-2rem))] items-start gap-3 rounded-ctl border border-line border-l-[3px] border-l-ok bg-surface px-4 py-3 text-[14px] text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
        @mouseenter="pausarToast"
        @mouseleave="reanudarToast"
        @focusin="pausarToast"
        @focusout="reanudarToast"
      >
        <p class="min-w-0 flex-1 font-medium leading-5 text-ink">{{ exito }}</p>
        <button
          type="button"
          class="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
          :class="focoAnillo"
          aria-label="Cerrar notificación"
          @click="cerrarExito"
        >
          <XMarkIcon class="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <section
        v-if="vista === 'listado'"
        id="panel-historial"
        role="tabpanel"
        aria-labelledby="tab-historial"
        class="mt-5 rounded-ctl border border-line bg-surface"
      >
        <div class="p-4 md:p-5">
          <div
            class="grid grid-cols-1 gap-3 sm:grid-cols-2"
            :class="
              esAdministrador
                ? 'xl:grid-cols-[minmax(260px,1.4fr)_180px_180px_170px]'
                : 'xl:grid-cols-[minmax(280px,1.5fr)_200px_200px]'
            "
          >
            <div class="relative min-w-0">
              <label
                for="filtro-estudiante"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Estudiante
              </label>
              <div class="relative">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="filtro-estudiante"
                  ref="busquedaEstudianteRef"
                  v-model="terminoEstudiante"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  placeholder="Cédula, nombre o apellido"
                  class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                  :class="claseCampo"
                />
                <button
                  v-if="terminoEstudiante || estudianteSeleccionado"
                  type="button"
                  class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                  aria-label="Limpiar búsqueda de estudiante"
                  @click="limpiarEstudianteFiltro"
                >
                  <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                </button>

                <ul
                  v-if="resultadosEstudiante.length"
                  class="absolute left-0 top-[calc(100%+4px)] z-40 max-h-64 w-full min-w-[240px] overflow-y-auto rounded-ctl border border-line bg-surface p-1 shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
                >
                  <li v-for="est in resultadosEstudiante" :key="est.id">
                    <button
                      type="button"
                      class="flex w-full flex-col items-start gap-0.5 rounded-tag px-2.5 py-2 text-left transition-colors hover:bg-accent-soft"
                      :class="focoAnillo"
                      @click="seleccionarEstudianteFiltro(est)"
                    >
                      <span class="text-[14px] font-medium text-ink">{{ nomEst(est) }}</span>
                      <span class="font-data text-[12px] tabular-nums text-ink-muted">
                        V-{{ est.cedula }} · {{ etiquetaNivel(est.nivel) }}
                      </span>
                    </button>
                  </li>
                </ul>
              </div>
              <p v-if="errorBusquedaEstudiante" role="alert" class="mt-1 text-[12px] font-medium text-error">
                {{ errorBusquedaEstudiante }}
              </p>
              <p v-else-if="buscandoEstudiante" role="status" class="mt-1 text-[12px] text-ink-muted">
                Buscando estudiante…
              </p>
              <p v-else-if="estudianteSeleccionado" role="status" class="mt-1 text-[12px] font-medium text-ok">
                Filtrando por {{ nomEst(estudianteSeleccionado) }}
              </p>
            </div>

            <div class="min-w-0">
              <label
                for="filtro-categoria"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Tipo de reporte
              </label>
              <div class="relative">
                <select
                  id="filtro-categoria"
                  v-model="filtros.categoria"
                  class="appearance-none pl-3 pr-9"
                  :class="claseCampo"
                >
                  <option value="">Todos los tipos</option>
                  <option value="CONDUCTUAL">Conductual</option>
                  <option value="ACADEMICO">Académico</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label
                for="filtro-gravedad"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Gravedad
              </label>
              <div class="relative">
                <select
                  id="filtro-gravedad"
                  v-model="filtros.gravedad"
                  class="appearance-none pl-3 pr-9"
                  :class="claseCampo"
                >
                  <option value="">Todas las gravedades</option>
                  <option value="LEVE">Leve</option>
                  <option value="GRAVE">Grave</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div v-if="esAdministrador" class="min-w-0">
              <label
                for="filtro-nivel"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Nivel
              </label>
              <div class="relative">
                <select
                  id="filtro-nivel"
                  v-model="filtros.nivel"
                  class="appearance-none pl-3 pr-9"
                  :class="claseCampo"
                >
                  <option value="">Todos los niveles</option>
                  <option value="ESCUELA">Escuela</option>
                  <option value="LICEO">Liceo</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>
          </div>

          <div
            class="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-line-soft pt-3"
          >
            <p class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
              <span>
                Total coincidente:
                <span class="font-data font-semibold tabular-nums text-ink">{{ totalReportes }}</span>
              </span>
              <span class="text-line" aria-hidden="true">·</span>
              <span>
                Graves en página:
                <span class="font-data font-semibold tabular-nums text-ink">{{ gravesEnPagina }}</span>
              </span>
              <span class="text-line" aria-hidden="true">·</span>
              <span>
                Con adjunto en página:
                <span class="font-data font-semibold tabular-nums text-ink">{{ conAdjuntoEnPagina }}</span>
              </span>
            </p>

            <button
              v-if="hayFiltros"
              type="button"
              class="inline-flex h-10 items-center rounded-tag px-2.5 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
              :class="focoAnillo"
              @click="limpiarFiltros"
            >
              Limpiar filtros
            </button>
          </div>
        </div>

        <div
          class="flex flex-wrap items-center justify-between gap-2 border-y border-line-soft bg-surface-inset px-4 py-2 md:px-5"
        >
          <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
            <span v-if="cargando && reportes.length" class="font-medium text-ink">
              Actualizando…
            </span>
            <span v-else-if="cargando" class="font-medium text-ink">Cargando reportes…</span>
            <span v-else-if="totalReportes">
              Mostrando
              <span class="font-data tabular-nums text-ink-soft">{{ desde }}–{{ hasta }}</span>
              de
              <span class="font-data tabular-nums text-ink-soft">{{ totalReportes }}</span>
              {{ totalReportes === 1 ? 'reporte' : 'reportes' }}
            </span>
            <span v-else>Sin registros</span>
          </p>

          <label class="flex items-center gap-2 text-[12px] text-ink-muted">
            Filas por página
            <span class="relative inline-flex">
              <select
                v-model.number="reportesPorPagina"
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

        <div v-if="!cargando && totalReportes === 0" class="px-4 py-14">
          <div class="mx-auto max-w-[480px] text-center">
            <p class="text-[15px] font-semibold text-ink">
              {{ hayFiltros ? 'No hay reportes para estos filtros' : 'Aún no hay reportes registrados' }}
            </p>
            <p class="mt-1 text-[13px] leading-5 text-ink-muted">
              {{
                hayFiltros
                  ? 'Prueba cambiar el tipo, la gravedad o limpiar la búsqueda de estudiante.'
                  : 'Los reportes conductuales y académicos aparecerán aquí cuando se registren.'
              }}
            </p>
            <button
              v-if="hayFiltros"
              type="button"
              class="mt-4 inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-surface-inset"
              :class="focoAnillo"
              @click="limpiarFiltros"
            >
              Limpiar filtros
            </button>
            <button
              v-else
              type="button"
              class="mt-4 inline-flex h-10 items-center gap-2 rounded-ctl bg-accent px-4 text-[14px] font-medium text-surface transition-colors hover:bg-accent-strong"
              :class="focoAnillo"
              @click="irNuevo"
            >
              <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
              <span>Registrar el primer reporte</span>
            </button>
          </div>
        </div>

        <template v-else>
          <p class="border-b border-line-soft px-4 py-1.5 text-[11px] text-ink-muted md:px-5 xl:hidden">
            Desliza horizontalmente para ver todas las columnas.
          </p>

          <div
            id="rep-tabla"
            class="overflow-x-auto"
            :aria-busy="cargando"
          >
            <table class="w-full min-w-[920px] table-fixed border-collapse text-left">
              <caption class="sr-only">
                Historial de reportes ordenados del más reciente al más antiguo. Columnas: número,
                fecha y hora, estudiante, clasificación, incidencia y docente, y acciones.
              </caption>
              <colgroup>
                <col class="w-[74px]" />
                <col class="w-[155px]" />
                <col class="w-[235px]" />
                <col class="w-[170px]" />
                <col />
                <col class="w-[136px]" />
              </colgroup>
              <thead>
                <tr>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-right text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    N.º
                  </th>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Fecha y hora
                  </th>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Estudiante
                  </th>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Clasificación
                  </th>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Incidencia y docente
                  </th>
                  <th
                    scope="col"
                    class="border-b border-line bg-surface-head px-3 py-2.5 text-right text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    <span class="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>

              <tbody v-if="cargandoInicial" aria-hidden="true">
                <tr v-for="fila in 6" :key="`cargando-${fila}`" class="border-b border-line-soft">
                  <td v-for="col in 6" :key="`col-${col}`" class="px-3 py-[15px]">
                    <div
                      class="h-3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"
                      :class="[anchosEsqueleto[col - 1], col === 1 || col === 6 ? 'ml-auto' : '']"
                    ></div>
                  </td>
                </tr>
              </tbody>

              <tbody v-else class="[&>tr:last-child>td]:border-b-0">
                <tr
                  v-for="reporte in reportes"
                  :key="reporte.id"
                  class="transition-colors hover:bg-surface-inset"
                >
                  <td
                    class="border-b border-line-soft px-3 py-3 text-right align-top font-data text-[13px] tabular-nums text-ink-muted"
                    :class="reporte.gravedad === 'GRAVE' ? 'border-l-[3px] border-l-warn' : ''"
                  >
                    {{ reporte.id }}
                  </td>

                  <td class="whitespace-nowrap border-b border-line-soft px-3 py-3 align-top">
                    <span class="block font-data text-[13px] tabular-nums text-ink">
                      {{ formatearFecha(reporte.fecha) }}
                    </span>
                    <span v-if="reporte.hora" class="mt-0.5 block font-data text-[12px] tabular-nums text-ink-muted">
                      {{ reporte.hora }}
                    </span>
                  </td>

                  <td class="overflow-hidden border-b border-line-soft px-3 py-3 align-top">
                    <span
                      class="block truncate text-[14px] font-medium leading-5 text-ink"
                      :title="reporte.estudiante || undefined"
                    >
                      {{ reporte.estudiante || '—' }}
                    </span>
                    <span
                      v-if="reporte.cedula || reporte.nivel"
                      class="mt-0.5 block truncate text-[12px] text-ink-muted"
                    >
                      <span v-if="reporte.cedula" class="font-data tabular-nums">
                        V-{{ reporte.cedula }}
                      </span>
                      <template v-if="reporte.cedula && reporte.nivel"> · </template>
                      <span v-if="reporte.nivel">{{ etiquetaNivel(reporte.nivel) }}</span>
                    </span>
                  </td>

                  <td class="border-b border-line-soft px-3 py-3 align-top">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span
                        class="inline-flex rounded-tag px-2 py-0.5 text-[12px] font-semibold text-shell"
                        :class="
                          reporte.categoria === 'ACADEMICO'
                            ? 'bg-tag-entrada'
                            : 'bg-tag-salida'
                        "
                      >
                        {{ etiquetaCategoria(reporte.categoria) }}
                      </span>
                      <span
                        class="inline-flex rounded-tag px-2 py-0.5 text-[12px] font-semibold"
                        :class="
                          reporte.gravedad === 'GRAVE'
                            ? 'bg-warn-soft text-warn'
                            : 'border border-line bg-surface-inset text-ink-soft'
                        "
                      >
                        {{ etiquetaGravedad(reporte.gravedad) }}
                      </span>
                    </div>
                  </td>

                  <td class="border-b border-line-soft px-3 py-3 align-top">
                    <p
                      class="line-clamp-2 text-[14px] leading-5 text-ink"
                      :title="reporte.incidencia || undefined"
                    >
                      {{ reporte.incidencia || 'Sin descripción registrada.' }}
                    </p>
                    <p class="mt-1 truncate text-[12px] text-ink-muted">
                      <span>{{ reporte.docente || 'Docente no asignado' }}</span>
                      <template v-if="reporte.asignatura"> · {{ reporte.asignatura }}</template>
                      <template v-if="reporte.archivoNombre">
                        · <span class="font-data text-ink-soft">Adjunto</span>
                      </template>
                    </p>
                  </td>

                  <td class="whitespace-nowrap border-b border-line-soft px-3 py-3 text-right align-top">
                    <div class="inline-flex items-center justify-end gap-2">
                      <button
                        type="button"
                        class="inline-flex h-8 items-center rounded-tag px-2 text-[13px] font-medium text-accent transition-colors hover:bg-accent-soft"
                        :class="focoAnillo"
                        @click="abrirFicha(reporte.id)"
                      >
                        Ver
                      </button>
                      <button
                        type="button"
                        class="inline-flex h-8 items-center rounded-tag px-2 text-[13px] font-medium text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
                        :class="focoAnillo"
                        @click="irEditar(reporte.id)"
                      >
                        Editar
                      </button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <footer
            class="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-4 py-3 md:px-5"
          >
            <p class="font-data text-[12px] tabular-nums text-ink-muted">
              Página {{ paginaActual }} de {{ totalPaginas }}
            </p>

            <nav class="flex items-center gap-1" aria-label="Paginación de reportes">
              <button
                type="button"
                class="inline-flex h-10 w-10 items-center justify-center rounded-tag border border-line-field bg-surface text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-40"
                :class="focoAnillo"
                :disabled="paginaActual === 1 || cargando"
                aria-label="Página anterior"
                @click="irPagina(paginaActual - 1)"
              >
                <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
              </button>

              <template
                v-for="(p, i) in paginas"
                :key="typeof p === 'number' ? `p-${p}` : `gap-${i}`"
              >
                <span
                  v-if="p === '…'"
                  class="hidden h-10 w-6 items-center justify-center text-[12px] text-ink-muted sm:inline-flex"
                  aria-hidden="true"
                >
                  …
                </span>
                <button
                  v-else
                  type="button"
                  class="hidden h-10 min-w-10 items-center justify-center rounded-tag border px-2 font-data text-[12px] tabular-nums transition-colors sm:inline-flex"
                  :class="[
                    focoAnillo,
                    p === paginaActual
                      ? 'border-shell bg-shell font-semibold text-surface'
                      : 'border-line-field bg-surface text-ink hover:bg-surface-inset',
                  ]"
                  :aria-label="`Ir a la página ${p}`"
                  :aria-current="p === paginaActual ? 'page' : undefined"
                  @click="irPagina(p)"
                >
                  {{ p }}
                </button>
              </template>

              <button
                type="button"
                class="inline-flex h-10 w-10 items-center justify-center rounded-tag border border-line-field bg-surface text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-40"
                :class="focoAnillo"
                :disabled="paginaActual === totalPaginas || cargando"
                aria-label="Página siguiente"
                @click="irPagina(paginaActual + 1)"
              >
                <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </nav>
          </footer>
        </template>
      </section>

      <section
        v-else
        id="panel-formulario"
        role="tabpanel"
        aria-labelledby="tab-formulario"
        class="mt-5"
      >
        <p
          v-if="cargandoEdicion"
          role="status"
          class="mb-4 rounded-r-tag border-l-[3px] border-accent bg-accent-soft px-4 py-3 text-[14px] text-accent"
        >
          Cargando datos del reporte…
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
    </div>

    <div
      v-if="verId && !reporteFicha && vista === 'listado'"
      class="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
      @click.self="cerrarFicha"
    >
      <section
        ref="fichaEstado"
        role="dialog"
        aria-modal="true"
        aria-label="Ficha del reporte"
        tabindex="-1"
        class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        @keydown.esc="cerrarFicha"
      >
        <template v-if="cargandoFicha">
          <p class="text-[14px] font-semibold text-ink">Cargando ficha del reporte…</p>
          <div class="mt-3 h-3 w-full animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
          <div class="mt-2 h-3 w-2/3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
        </template>
        <template v-else>
          <h2 class="text-[16px] font-semibold text-ink">No se pudo cargar la ficha</h2>
          <p v-if="errorFicha" role="alert" class="mt-2 text-[14px] leading-5 text-ink-soft">
            {{ errorFicha }}
          </p>
          <div class="mt-5 flex flex-wrap justify-end gap-2">
            <button
              type="button"
              class="inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-surface-inset"
              :class="focoAnillo"
              @click="cerrarFicha"
            >
              Cerrar
            </button>
            <button
              type="button"
              class="inline-flex h-10 items-center rounded-ctl bg-accent px-4 text-[14px] font-medium text-surface transition-colors hover:bg-accent-strong"
              :class="focoAnillo"
              @click="cargarFicha(verId)"
            >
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
      class="fixed inset-0 z-[60] flex items-center justify-center bg-ink/50 p-4"
      @click.self="idEliminando = null"
      @keydown.esc="idEliminando = null"
    >
      <section
        ref="modalEliminar"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="eliminar-reporte-titulo"
        tabindex="-1"
        class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        @keydown.esc="idEliminando = null"
      >
        <h2 id="eliminar-reporte-titulo" class="text-[16px] font-semibold text-ink">
          Eliminar reporte <span class="font-data tabular-nums">N.º {{ idEliminando }}</span>
        </h2>
        <p class="mt-2 text-[14px] leading-5 text-ink-soft">
          El reporte se dará de baja y dejará de aparecer en el historial. Esta acción no se puede deshacer desde la interfaz.
        </p>
        <div class="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-surface-inset"
            :class="focoAnillo"
            @click="idEliminando = null"
          >
            Cancelar
          </button>
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-ctl bg-error px-4 text-[14px] font-medium text-surface transition-opacity hover:opacity-90"
            :class="focoAnillo"
            @click="eliminarReporteConfirmado"
          >
            Eliminar
          </button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.reportes-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.reportes-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.reportes-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.reportes-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.reportes-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.reportes-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>