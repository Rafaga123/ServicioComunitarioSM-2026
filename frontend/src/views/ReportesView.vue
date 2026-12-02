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

const claseCelda = 'whitespace-nowrap border-b border-[#e1e3e7] px-[10px] py-[11px]'
const claseEncabezado = `${claseCelda} font-bold`

let solicitudCarga = 0
let temporizadorFiltros = null
let temporizadorEstudiante = null
let solicitudEstudiante = 0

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

const claseTipo = (categoria) =>
  categoria === 'ACADEMICO'
    ? 'border-[#b7d8c6] bg-[#eef7f1] text-[#285d3b]'
    : 'border-[#c3cdf3] bg-[#eef1fa] text-[#253d9f]'

function claseGravedad(gravedad) {
  return gravedad === 'GRAVE'
    ? 'bg-[#faedc8] text-[#72520b]'
    : 'bg-[#d9f1e2] text-[#285d3b]'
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
  <main class="w-full text-[#242a35]">
    <div v-if="error" role="alert" class="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#fbd5d2] px-4 py-3 text-sm font-semibold text-[#8a1c14]">
      <span>{{ error }}</span>
      <button type="button" class="rounded-lg border border-[#8a1c14] px-3 py-1 hover:bg-white/60" @click="cargarReportes">
        Reintentar
      </button>
    </div>

    <p
      v-if="exito && vista === 'listado' && !verId"
      role="status"
      class="mb-4 rounded-xl bg-[#d9f1e2] px-4 py-3 text-sm font-semibold text-[#285d3b]"
    >
      {{ exito }}
    </p>

    <div v-if="vista === 'listado'" class="flex flex-col gap-4">
      <header class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="m-0 text-xs font-bold uppercase tracking-wide text-[#5b6a72]">Reportes</p>
          <h1 class="m-0 text-[22px] font-bold text-[#233E47]">Historial de reportes</h1>
          <p class="mt-1 m-0 text-xs text-[#777d87]">
            {{ totalReportes }} {{ totalReportes === 1 ? 'reporte registrado' : 'reportes registrados' }}
          </p>
        </div>
        <button
          type="button"
          class="min-h-[42px] cursor-pointer whitespace-nowrap rounded-md border border-[#304bbc] bg-[#304bbc] px-4 text-sm font-bold text-white hover:bg-[#253d9f]"
          @click="irNuevo"
        >
          + Nuevo reporte
        </button>
      </header>

      <section
        class="rounded-[9px] border border-[#c8cbd1] bg-white p-4 shadow-sm"
        aria-label="Filtros de reportes"
      >
        <div
          class="grid grid-cols-2 items-end gap-3"
          :class="esAdministrador ? 'md:grid-cols-5' : 'md:grid-cols-4'"
        >
          <div class="relative col-span-2 grid min-w-0 gap-1.5 text-xs font-semibold text-[#414752]">
            <label for="filtro-estudiante">Buscar estudiante</label>
            <input
              id="filtro-estudiante"
              v-model="terminoEstudiante"
              type="search"
              autocomplete="off"
              placeholder="Cédula, nombre o apellido"
              class="min-h-[42px] w-full rounded-md border border-[#aeb2b8] bg-white px-2.5 py-2 text-sm text-[#242a35] focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-[#3454c5]"
            />
            <button
              v-if="terminoEstudiante || estudianteSeleccionado"
              type="button"
              class="absolute top-[30px] right-2 text-[11px] font-bold text-[#5b6a72] underline"
              @click="limpiarEstudianteFiltro"
            >
              Limpiar
            </button>
            <ul
              v-if="resultadosEstudiante.length"
              class="absolute top-full left-0 z-30 mt-1 max-h-64 w-full divide-y divide-[#e3e8ee] overflow-y-auto rounded-xl border border-[#e3e8ee] bg-white shadow-xl"
            >
              <li v-for="est in resultadosEstudiante" :key="est.id">
                <button
                  type="button"
                  class="flex w-full flex-col items-start gap-0.5 px-3 py-2 text-left transition hover:bg-[#eef3fb]"
                  @click="seleccionarEstudianteFiltro(est)"
                >
                  <span class="text-sm font-semibold text-[#1b2a2f]">{{ nomEst(est) }}</span>
                  <span class="text-xs text-[#59606c]">
                    V-{{ est.cedula }} · {{ etiquetaNivel(est.nivel) }}
                  </span>
                </button>
              </li>
            </ul>
            <p v-if="errorBusquedaEstudiante" role="alert" class="mt-1 text-[11px] font-semibold text-[#8a1c14]">
              {{ errorBusquedaEstudiante }}
            </p>
            <p v-else-if="buscandoEstudiante" role="status" class="mt-1 text-[11px] text-[#5b6a72]">
              Buscando…
            </p>
            <p v-else-if="estudianteSeleccionado" role="status" class="mt-1 text-[11px] font-semibold text-[#285d3b]">
              Filtrando por {{ nomEst(estudianteSeleccionado) }}
            </p>
          </div>

        <label class="grid min-w-0 gap-1.5 text-xs font-semibold text-[#414752]">
          <span>Gravedad</span>
          <select
            v-model="filtros.gravedad"
            class="min-h-[42px] w-full rounded-md border border-[#aeb2b8] bg-white px-2.5 py-2 text-sm text-[#242a35] focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-[#3454c5]"
          >
            <option value="">Todas</option>
            <option value="LEVE">Leve</option>
            <option value="GRAVE">Grave</option>
          </select>
        </label>

        <label class="grid min-w-0 gap-1.5 text-xs font-semibold text-[#414752]">
          <span>Tipo</span>
          <select
            v-model="filtros.categoria"
            class="min-h-[42px] w-full rounded-md border border-[#aeb2b8] bg-white px-2.5 py-2 text-sm text-[#242a35] focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-[#3454c5]"
          >
            <option value="">Todos</option>
            <option value="CONDUCTUAL">Conductual</option>
            <option value="ACADEMICO">Académico</option>
          </select>
        </label>

        <label v-if="esAdministrador" class="grid min-w-0 gap-1.5 text-xs font-semibold text-[#414752]">
          <span>Nivel</span>
          <select
            v-model="filtros.nivel"
            class="min-h-[42px] w-full rounded-md border border-[#aeb2b8] bg-white px-2.5 py-2 text-sm text-[#242a35] focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-[#3454c5]"
          >
            <option value="">Todos</option>
            <option value="ESCUELA">Escuela</option>
            <option value="LICEO">Liceo</option>
          </select>
        </label>
        </div>
        <div v-if="hayFiltros" class="mt-3 flex justify-end">
          <button
            type="button"
            class="min-h-8 cursor-pointer rounded-md border border-[#c8cbd1] bg-white px-3 text-xs font-semibold text-[#5b6a72] hover:bg-[#f4f5f7]"
            @click="limpiarFiltros"
          >
            Limpiar filtros
          </button>
        </div>
      </section>

      <section class="rounded-[9px] border border-[#c8cbd1] bg-white p-4 shadow-sm" aria-label="Lista de reportes">
        <div class="overflow-x-auto">
          <table
            class="w-full border-collapse text-left text-[13px] [&_tbody_tr:last-child>td]:border-b-0"
          >
            <thead class="bg-[#f1f2f5] text-[#59606c]">
              <tr>
                <th scope="col" :class="claseEncabezado">Fecha / hora</th>
                <th scope="col" :class="claseEncabezado">Estudiante</th>
                <th scope="col" :class="claseEncabezado">Tipo</th>
                <th scope="col" :class="claseEncabezado">Gravedad</th>
                <th scope="col" :class="claseEncabezado">Docente / asignatura</th>
                <th scope="col" :class="claseEncabezado"><span class="sr-only">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              <template v-if="cargando">
                <tr v-for="fila in 5" :key="`cargando-${fila}`">
                  <td v-for="columna in 6" :key="`columna-${columna}`" :class="claseCelda">
                    <span class="block h-3 animate-pulse rounded bg-[#e8ebf0]"></span>
                  </td>
                </tr>
              </template>
              <tr v-else-if="!reportesPaginados.length">
                <td class="border-b border-[#e1e3e7] px-6 py-10 text-center whitespace-normal" colspan="6">
                  <svg aria-hidden="true" class="mx-auto text-[#9aa4b1]" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>
                  <p class="mt-2 mb-1 text-sm font-bold text-[#414752]">No hay reportes para mostrar</p>
                  <p class="m-0 mb-3 text-xs text-[#777d87]">
                    {{ hayFiltros ? 'Prueba con otros filtros o limpia la búsqueda.' : 'Todavía no se registró ningún reporte.' }}
                  </p>
                  <button
                    v-if="!hayFiltros"
                    type="button"
                    class="min-h-8 cursor-pointer rounded-md border border-[#304bbc] bg-white px-3 text-xs font-bold text-[#304bbc] hover:bg-[#eef1fa]"
                    @click="irNuevo"
                  >
                    Registrar el primer reporte
                  </button>
                </td>
              </tr>
              <template v-else>
                <tr
                  v-for="reporte in reportesPaginados"
                  :key="reporte.id"
                  class="transition hover:bg-[#f8f9fb]"
                >
                  <td
                    :class="[
                      claseCelda,
                      reporte.gravedad === 'GRAVE' ? 'border-l-4 border-l-[#d59a13]' : '',
                    ]"
                  >
                    {{ formatearFecha(reporte.fecha) }}
                    <span v-if="reporte.hora"> · {{ reporte.hora }}</span>
                  </td>
                  <td :class="claseCelda">
                    <span class="block font-semibold">{{ reporte.estudiante || '—' }}</span>
                    <span v-if="reporte.cedula || reporte.nivel" class="block text-[11px] text-[#777d87]">
                      {{
                        [
                          reporte.cedula ? `V-${reporte.cedula}` : '',
                          reporte.nivel ? etiquetaNivel(reporte.nivel) : '',
                        ].filter(Boolean).join(' · ')
                      }}
                    </span>
                  </td>
                  <td :class="claseCelda">
                    <span
                      class="inline-block rounded-full border px-2 py-1 text-[11px] font-bold"
                      :class="claseTipo(reporte.categoria)"
                    >
                      {{ etiquetaCategoria(reporte.categoria) }}
                    </span>
                  </td>
                  <td :class="claseCelda">
                    <span
                      :class="[
                        'inline-block rounded-full px-[9px] py-1 text-xs font-bold',
                        claseGravedad(reporte.gravedad),
                      ]"
                    >
                      {{ etiquetaGravedad(reporte.gravedad) }}
                    </span>
                  </td>
                  <td :class="claseCelda">
                    <span class="block">{{ reporte.docente || '—' }}</span>
                    <span class="block text-[11px] text-[#777d87]">{{ reporte.asignatura || 'Sin asignatura' }}</span>
                  </td>
                  <td :class="claseCelda">
                    <div class="flex flex-wrap items-center gap-2">
                      <button
                        class="min-h-8 cursor-pointer rounded-md border border-[#304bbc] bg-white px-2.5 text-xs font-bold text-[#304bbc] hover:bg-[#eef1fa]"
                        type="button"
                        @click="abrirFicha(reporte.id)"
                      >
                        Ver
                      </button>
                      <button
                        class="min-h-8 cursor-pointer rounded-md border border-[#c8cbd1] bg-white px-2.5 text-xs font-semibold text-[#5b6a72] hover:bg-[#f4f5f7]"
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

        <footer class="mt-3 flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-center">
          <p class="m-0 text-xs text-[#777d87]">
            Mostrando {{ reportes.length ? (paginaActual - 1) * reportesPorPagina + 1 : 0 }}–{{ Math.min(paginaActual * reportesPorPagina, totalReportes) }}
            de {{ totalReportes }}
            {{ totalReportes === 1 ? 'reporte' : 'reportes' }}
          </p>
          <nav v-if="totalPaginas > 1" class="flex items-center gap-3 text-xs text-[#59606c]" aria-label="Paginación de reportes">
            <button
              type="button"
              class="min-h-8 cursor-pointer rounded-[5px] border border-[#aeb2b8] bg-white px-2.5 text-xs text-[#414752] disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="paginaActual === 1 || cargando"
              @click="irPagina(paginaActual - 1)"
            >
              Anterior
            </button>
            <span>Página {{ paginaActual }} de {{ totalPaginas }}</span>
            <button
              type="button"
              class="min-h-8 cursor-pointer rounded-[5px] border border-[#aeb2b8] bg-white px-2.5 text-xs text-[#414752] disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="paginaActual === totalPaginas || cargando"
              @click="irPagina(paginaActual + 1)"
            >
              Siguiente
            </button>
          </nav>
        </footer>
      </section>
    </div>

    <section v-else class="mx-auto w-full max-w-[1032px]">
      <header class="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="m-0 text-xs font-bold uppercase tracking-wide text-[#5b6a72]">Reportes</p>
          <h1 class="m-0 text-[22px] font-bold">
            {{ idEdicion ? `Editar reporte #${idEdicion}` : 'Nuevo reporte' }}
          </h1>
        </div>
        <button
          type="button"
          class="min-h-[38px] cursor-pointer rounded-lg border border-[#c8cbd1] bg-white px-3 text-sm font-semibold text-[#414752] hover:bg-[#f4f5f7]"
          @click="volverListado"
        >
          ← Volver al historial
        </button>
      </header>

      <p v-if="cargandoEdicion" class="mb-3 rounded-xl bg-[#eef3fb] px-4 py-2 text-sm text-[#233E47]">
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
      class="fixed inset-0 z-50 flex items-center justify-center bg-[#0c1c22]/55 p-4"
    >
      <section
        ref="fichaEstado"
        role="dialog"
        aria-modal="true"
        aria-label="Ficha del reporte"
        tabindex="-1"
        class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl focus:outline-none"
        @keydown.esc="cerrarFicha"
      >
        <template v-if="cargandoFicha">
          <p class="m-0 text-sm font-semibold text-[#414752]">Cargando ficha del reporte…</p>
          <div class="mt-3 h-3 animate-pulse rounded bg-[#e8ebf0]"></div>
          <div class="mt-2 h-3 w-2/3 animate-pulse rounded bg-[#e8ebf0]"></div>
        </template>
        <template v-else>
          <h2 class="m-0 text-lg font-bold text-[#1b2a47]">No se pudo cargar la ficha</h2>
          <p v-if="errorFicha" role="alert" class="mt-2 text-sm text-[#8a1c14]">{{ errorFicha }}</p>
          <div class="mt-5 flex justify-end gap-2">
            <button
              type="button"
              class="min-h-10 rounded-lg border border-[#c8cbd1] bg-white px-4 text-sm font-semibold text-[#414752] hover:bg-[#f4f5f7]"
              @click="cerrarFicha"
            >
              Cerrar
            </button>
            <button
              type="button"
              class="min-h-10 rounded-lg border border-[#304bbc] bg-[#304bbc] px-4 text-sm font-bold text-white hover:bg-[#253d9f]"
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
      class="fixed inset-0 z-[60] flex items-center justify-center bg-[#0c1c22]/55 p-4"
      @click.self="idEliminando = null"
      @keydown.esc="idEliminando = null"
    >
      <section
        ref="modalEliminar"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="eliminar-reporte-titulo"
        tabindex="-1"
        class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl focus:outline-none"
        @keydown.esc="idEliminando = null"
      >
        <h2 id="eliminar-reporte-titulo" class="m-0 text-lg font-bold text-[#1b2a47]">
          Eliminar reporte #{{ idEliminando }}
        </h2>
        <p class="mt-2 text-sm text-[#59606c]">
          El reporte se dará de baja y dejará de aparecer en el historial. Esta acción no se puede deshacer desde la interfaz.
        </p>
        <div class="mt-5 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            class="min-h-10 rounded-lg border border-[#c8cbd1] bg-white px-4 text-sm font-semibold text-[#414752] hover:bg-[#f4f5f7]"
            @click="idEliminando = null"
          >
            Cancelar
          </button>
          <button
            type="button"
            class="min-h-10 rounded-lg border border-[#b23b32] bg-[#b23b32] px-4 text-sm font-bold text-white hover:bg-[#8a1c14]"
            @click="eliminarReporteConfirmado"
          >
            Eliminar
          </button>
        </div>
      </section>
    </div>
  </main>
</template>
