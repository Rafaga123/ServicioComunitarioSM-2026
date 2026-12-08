<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import {
  ArrowUpTrayIcon,
  ChevronDownIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import { nomEst } from '@/components/gestion-academica/helpers'
import { sesion } from '@/services/auth'
import { buscarEstudiantes, obtenerEstudiante } from '@/services/estudiantes'
import { consultarHorarioEstudiante } from '@/services/horarios'
import { obtenerSeccion } from '@/services/secciones'
import { listarArticulos } from '@/services/catalogos'
import {
  CATEGORIAS_REPORTE,
  REGLAMENTOS_REPORTE,
} from '@/services/reportes'
import {
  ACEPTAR_ARCHIVOS,
  EXTENSIONES_PERMITIDAS,
  TAMANO_MAXIMO_ARCHIVO,
  validarArchivoAdjunto,
} from '@/utils/archivos'

const props = defineProps({
  guardando: { type: Boolean, default: false },
  reporte: { type: Object, default: null },
  errorCarga: { type: String, default: '' },
})

const emit = defineEmits(['cancel', 'submit'])

const esAdmin = computed(() => sesion.usuario?.rol === 'ADMINISTRADOR')
const nivelSesion = computed(() => sesion.usuario?.nivel || '')

const pad = (numero) => String(numero).padStart(2, '0')
const hoyISO = () => {
  const fecha = new Date()
  return `${fecha.getFullYear()}-${pad(fecha.getMonth() + 1)}-${pad(fecha.getDate())}`
}
const horaActual = () => {
  const fecha = new Date()
  return `${pad(fecha.getHours())}:${pad(fecha.getMinutes())}`
}

const formulario = reactive({
  fecha: hoyISO(),
  hora: horaActual(),
  categoria: '',
  articulo: '',
  reglamento: '',
  incidencia: '',
  defensa: '',
  gravedad: 'LEVE',
  archivo: null,
  quitarAdjunto: false,
})

const nivelFiltro = ref('')
const cargandoDatos = ref(false)
const errorDatos = ref('')
const errorFormulario = ref('')
const errorBusqueda = ref('')
const bannerErrores = ref(null)
const buscadorInputRef = ref(null)

const textoAdjunto = `${EXTENSIONES_PERMITIDAS.map((extension) => extension.toUpperCase()).join(
  ', ',
)} · máx. ${Math.round(TAMANO_MAXIMO_ARCHIVO / (1024 * 1024))} MB`

const estudiante = ref(null)
const termino = ref('')
const resultados = ref([])
const buscando = ref(false)

// Catálogo de artículos: se pide una vez y se filtra por gravedad. El valor
// enviado al backend es el id del catálogo, nunca el número escrito a mano.
const articulos = ref([])
const cargandoArticulos = ref(false)
const errorArticulos = ref('')

// Docente derivado del horario del estudiante, igual que en el formulario de pases.
const docenteDerivado = reactive({
  cargando: false,
  idDocente: null,
  idAsignatura: null,
  docente: '',
  origen: '',
  asignatura: '',
  bloque: '',
  horaInicio: '',
  horaFin: '',
  aviso: '',
})

const entradaArchivos = ref(null)
const arrastrando = ref(false)

// Se compara una instantánea del formulario para avisar solo cuando el usuario
// cambió datos reales (no cuando simplemente buscó un estudiante).
const estadoInicial = ref('')
const estadoActual = () => JSON.stringify({
  idEstudiante: estudiante.value?.id ?? null,
  fecha: formulario.fecha,
  hora: formulario.hora,
  categoria: formulario.categoria,
  articulo: formulario.articulo,
  reglamento: formulario.reglamento,
  incidencia: formulario.incidencia,
  defensa: formulario.defensa,
  gravedad: formulario.gravedad,
  archivo: formulario.archivo?.name ?? null,
  quitarAdjunto: formulario.quitarAdjunto,
})
const hayCambiosSinGuardar = computed(
  () => Boolean(estadoInicial.value) && estadoActual() !== estadoInicial.value,
)
const avisarCierre = (evento) => {
  if (!hayCambiosSinGuardar.value) return
  evento.preventDefault()
  evento.returnValue = ''
}

defineExpose({ hayCambiosSinGuardar })

let solicitudBusqueda = 0
let solicitudInicial = 0
let solicitudDocente = 0
let temporizadorBusqueda = null
let temporizadorDocente = null

const modoEdicion = computed(() => Boolean(props.reporte))
const esConductual = computed(
  () => formulario.categoria === CATEGORIAS_REPORTE.CONDUCTUAL,
)
const articulosDisponibles = computed(() =>
  articulos.value.filter((articulo) => articulo.gravedad === formulario.gravedad),
)
const articuloSeleccionado = computed(() =>
  articulos.value.find((articulo) => String(articulo.id) === String(formulario.articulo)) || null,
)

const etiquetaNivel = (nivel) =>
  ({ LICEO: 'Liceo', ESCUELA: 'Escuela' })[nivel] ?? nivel ?? '—'

const fmtCedula = (cedula) => (cedula ? `V-${cedula}` : '—')
const cursoDe = (est) =>
  `${est?.gradoNombre ?? ''} ${est?.seccionLetra ?? ''}`.trim() || '—'

const nivelActivo = computed(() =>
  esAdmin.value ? nivelFiltro.value : nivelSesion.value,
)

const cursoEstudiante = computed(() => cursoDe(estudiante.value))
const periodoEstudiante = computed(() => estudiante.value?.periodoLectivo || '—')

// ───────────── Docente derivado (automático, no editable) ─────────────
// Liceo: se consulta el horario de la sección con la fecha y hora del reporte.
// Escuela: se toma el docente titular de la sección. Igual que en Pases.
const docenteVacio = () => ({
  cargando: false,
  idDocente: null,
  idAsignatura: null,
  docente: '',
  origen: '',
  asignatura: '',
  bloque: '',
  horaInicio: '',
  horaFin: '',
  aviso: '',
})

function limpiarDocente() {
  clearTimeout(temporizadorDocente)
  Object.assign(docenteDerivado, docenteVacio())
}

function conservarDocenteDelReporte(mensaje) {
  const reporte = props.reporte
  if (reporte?.idDocente) {
    Object.assign(docenteDerivado, {
      origen: 'REPORTE',
      idDocente: reporte.idDocente,
      idAsignatura: reporte.idAsignatura ?? null,
      docente: reporte.docente || '',
      asignatura: reporte.asignatura || '',
      aviso: mensaje,
    })
  } else {
    docenteDerivado.aviso = mensaje
  }
}

async function resolverTitular(est, actual) {
  if (!est.idSeccion) {
    conservarDocenteDelReporte(
      'La sección no tiene docente titular; el reporte se guardará sin docente.',
    )
    return
  }

  try {
    const seccion = await obtenerSeccion(est.idSeccion)
    if (actual !== solicitudDocente) return
    if (seccion.idDocenteTitular) {
      Object.assign(docenteDerivado, {
        origen: 'TITULAR',
        idDocente: seccion.idDocenteTitular,
        docente: seccion.docenteTitular || '',
        aviso: '',
      })
    } else {
      conservarDocenteDelReporte(
        'La sección no tiene docente titular; el reporte se guardará sin docente.',
      )
    }
  } catch (e) {
    if (actual !== solicitudDocente) return
    conservarDocenteDelReporte(e?.message || 'No se pudo cargar la sección del estudiante.')
  } finally {
    if (actual === solicitudDocente) docenteDerivado.cargando = false
  }
}

function resolverDocente() {
  limpiarDocente()
  const est = estudiante.value
  if (!est) return

  const actual = ++solicitudDocente
  docenteDerivado.cargando = true

  if (est.nivel === 'ESCUELA') {
    resolverTitular(est, actual)
    return
  }
  if (est.nivel !== 'LICEO') {
    docenteDerivado.cargando = false
    conservarDocenteDelReporte(
      'El estudiante no tiene nivel de liceo; no hay horario para derivar el docente.',
    )
    return
  }

  // Pequeña espera: al cambiar la hora no se consulta en cada tecla.
  temporizadorDocente = setTimeout(async () => {
    try {
      const clase = await consultarHorarioEstudiante({
        idEstudiante: est.id,
        fecha: formulario.fecha,
        hora: formulario.hora,
      })
      if (actual !== solicitudDocente) return

      if (clase.encontrado) {
        Object.assign(docenteDerivado, {
          origen: 'HORARIO',
          idDocente: clase.idDocente,
          idAsignatura: clase.idAsignatura ?? null,
          docente: clase.docente || '',
          asignatura: clase.asignatura || '',
          bloque: clase.bloque || '',
          horaInicio: clase.horaInicio || '',
          horaFin: clase.horaFin || '',
          aviso: '',
        })
      } else {
        conservarDocenteDelReporte(
          'Sin clase registrada para ese día y hora; el reporte se guardará sin docente.',
        )
      }
    } catch (e) {
      if (actual !== solicitudDocente) return
      conservarDocenteDelReporte(e?.message || 'No se pudo consultar el horario.')
    } finally {
      if (actual === solicitudDocente) docenteDerivado.cargando = false
    }
  }, 300)
}

watch([estudiante, () => formulario.fecha, () => formulario.hora], resolverDocente)

async function cargarArticulos() {
  if (articulos.value.length || cargandoArticulos.value) return
  cargandoArticulos.value = true
  errorArticulos.value = ''
  try {
    articulos.value = await listarArticulos()
  } catch (e) {
    errorArticulos.value = e?.message || 'No se pudo cargar el catálogo de artículos.'
  } finally {
    cargandoArticulos.value = false
  }
}

watch(esConductual, (conductual) => {
  if (!conductual) {
    formulario.articulo = ''
    formulario.reglamento = ''
    return
  }
  // En conductual la gravedad filtra los artículos disponibles; si el reporte
  // venía de edición se respeta el valor cargado.
  if (!formulario.articulo) formulario.gravedad = 'LEVE'
})

watch(() => formulario.gravedad, () => {
  const seleccionado = articulos.value.find(
    (articulo) => String(articulo.id) === String(formulario.articulo),
  )
  // El backend exige que la gravedad coincida con la del artículo.
  if (seleccionado && seleccionado.gravedad !== formulario.gravedad) {
    formulario.articulo = ''
  }
})

onMounted(() => {
  cargarArticulos()
  estadoInicial.value = estadoActual()
  window.addEventListener('beforeunload', avisarCierre)
  if (!props.reporte && window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => buscadorInputRef.value?.focus())
  }
})

function limpiarSeleccionEstudiante() {
  estudiante.value = null
  resultados.value = []
  errorBusqueda.value = ''
}

// Búsqueda contra /estudiantes/buscar: nunca se carga el catálogo completo.
async function buscar() {
  clearTimeout(temporizadorBusqueda)
  const texto = termino.value.trim()
  if (!texto) {
    errorBusqueda.value = 'Escribe la cédula, el nombre o el apellido del estudiante.'
    return
  }

  const solicitud = ++solicitudBusqueda
  buscando.value = true
  errorBusqueda.value = ''
  resultados.value = []

  try {
    const { items } = await buscarEstudiantes(texto, {
      size: 10,
      nivel: nivelActivo.value || undefined,
    })
    if (solicitud !== solicitudBusqueda) return

    if (!items.length) {
      errorBusqueda.value = 'No se encontró ningún estudiante con ese dato.'
      return
    }
    if (items.length === 1) {
      seleccionarEstudiante(items[0])
      return
    }
    resultados.value = items
  } catch (e) {
    if (solicitud !== solicitudBusqueda) return
    errorBusqueda.value = e?.message || 'No se pudo buscar al estudiante.'
  } finally {
    if (solicitud === solicitudBusqueda) buscando.value = false
  }
}

// Búsqueda reactiva: 350 ms después de dejar de escribir, igual que en Pases.
watch(termino, () => {
  clearTimeout(temporizadorBusqueda)
  const texto = termino.value.trim()

  if (estudiante.value) {
    // En edición el buscador se precarga con la cédula; eso no es una búsqueda nueva.
    if (texto === estudiante.value.cedula) return
    limpiarSeleccionEstudiante()
  } else {
    resultados.value = []
    errorBusqueda.value = ''
  }

  if (texto.length < 2) return
  temporizadorBusqueda = setTimeout(() => {
    temporizadorBusqueda = null
    buscar()
  }, 350)
})

function seleccionarEstudiante(est) {
  estudiante.value = est
  resultados.value = []
  errorBusqueda.value = ''
  errorFormulario.value = ''
}

function nuevaBusqueda() {
  solicitudBusqueda += 1
  clearTimeout(temporizadorBusqueda)
  termino.value = ''
  limpiarSeleccionEstudiante()
  nextTick(() => buscadorInputRef.value?.focus())
}

watch(nivelFiltro, nuevaBusqueda)

function aplicarCamposReporte() {
  const reporte = props.reporte
  if (!reporte) return

  formulario.fecha = String(reporte.fecha || '').slice(0, 10) || hoyISO()
  formulario.hora = String(reporte.fecha || '').slice(11, 16) || horaActual()
  formulario.categoria = reporte.categoria || ''
  formulario.articulo = reporte.articulo ?? ''
  formulario.reglamento = reporte.reglamento || ''
  formulario.incidencia = reporte.incidencia || ''
  formulario.defensa = reporte.defensa || ''
  formulario.gravedad = reporte.gravedad || 'LEVE'
  formulario.archivo = null
  formulario.quitarAdjunto = false
}

async function cargarInicial() {
  const solicitud = ++solicitudInicial
  cargandoDatos.value = true
  errorDatos.value = ''

  if (!props.reporte) {
    cargandoDatos.value = false
    return
  }

  try {
    await cargarArticulos()
    if (props.reporte.idEstudiante) {
      try {
        const est = await obtenerEstudiante(props.reporte.idEstudiante)
        if (solicitud !== solicitudInicial) return
        estudiante.value = est
        termino.value = est.cedula || props.reporte.cedula || ''
      } catch {
        if (solicitud !== solicitudInicial) return
        estudiante.value = null
        termino.value = props.reporte.estudiante || props.reporte.cedula || ''
        errorDatos.value =
          'No se pudo cargar el estudiante del reporte; búsquelo para continuar.'
      }
    }

    aplicarCamposReporte()
    estadoInicial.value = estadoActual()
  } catch (err) {
    if (solicitud !== solicitudInicial) return
    errorDatos.value = err?.message || 'No se pudo cargar el reporte.'
  } finally {
    if (solicitud === solicitudInicial) cargandoDatos.value = false
  }
}

// El reporte puede llegar después del primer render (edición), por eso se vigila.
watch(() => props.reporte?.id ?? null, cargarInicial, { immediate: true })

onBeforeUnmount(() => {
  clearTimeout(temporizadorBusqueda)
  clearTimeout(temporizadorDocente)
  window.removeEventListener('beforeunload', avisarCierre)
  solicitudBusqueda += 1
  solicitudInicial += 1
  solicitudDocente += 1
})

function enfocarErrores() {
  nextTick(() => {
    bannerErrores.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    bannerErrores.value?.focus({ preventScroll: true })
  })
}

function seleccionarArchivo(archivo) {
  errorFormulario.value = validarArchivoAdjunto(archivo)
  if (errorFormulario.value) {
    enfocarErrores()
    return
  }

  formulario.archivo = archivo
  formulario.quitarAdjunto = false
}

function alSeleccionarArchivo(evento) {
  seleccionarArchivo(evento.target.files?.[0])
  evento.target.value = ''
}

function alSoltarArchivo(evento) {
  arrastrando.value = false
  seleccionarArchivo(evento.dataTransfer?.files?.[0])
}

function quitarArchivo() {
  formulario.archivo = null
  if (modoEdicion.value && props.reporte?.archivoNombre) {
    formulario.quitarAdjunto = true
  }
}

function fallar(mensaje) {
  errorFormulario.value = mensaje
  enfocarErrores()
}

function enviarFormulario() {
  if (props.guardando) return
  errorFormulario.value = ''

  const conductual = esConductual.value
  const articulo = conductual ? Number(formulario.articulo) : null
  if (!estudiante.value) {
    return fallar('Busca y selecciona un estudiante.')
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(formulario.fecha)) {
    return fallar('Indica la fecha del incidente.')
  }
  if (!formulario.categoria) {
    return fallar('Selecciona el tipo de reporte.')
  }
  if (conductual) {
    if (!Number.isInteger(articulo) || articulo < 1) {
      return fallar('Selecciona el artículo aplicable.')
    }
    if (!formulario.reglamento) {
      return fallar('Selecciona el reglamento aplicable.')
    }
  }
  if (!formulario.incidencia.trim()) {
    return fallar('Describe la incidencia.')
  }
  if (!formulario.defensa.trim()) {
    return fallar('Registra el derecho a la defensa.')
  }
  if (docenteDerivado.cargando) {
    return fallar('Esperando al docente asignado según el horario…')
  }

  emit('submit', {
    idEstudiante: estudiante.value.id,
    idDocente: docenteDerivado.idDocente ?? null,
    idAsignatura: docenteDerivado.idAsignatura ?? null,
    fecha: `${formulario.fecha}T${formulario.hora || '00:00'}:00`,
    categoria: formulario.categoria,
    articulo,
    reglamento: formulario.reglamento,
    incidencia: formulario.incidencia.trim(),
    defensa: formulario.defensa.trim(),
    gravedad: formulario.gravedad,
    archivo: formulario.archivo,
    quitarAdjunto: formulario.quitarAdjunto,
  })
}

const claseCampo =
  'h-10 w-full rounded-ctl border border-line-field bg-surface text-[15px] text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus disabled:cursor-not-allowed disabled:border-line disabled:bg-surface-inset disabled:text-ink-muted'
const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <form class="w-full space-y-5" @submit.prevent="enviarFormulario">
    <div
      v-if="errorCarga || errorDatos || errorFormulario || errorArticulos"
      ref="bannerErrores"
      role="alert"
      tabindex="-1"
      class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium leading-5 text-error focus:outline-none"
    >
      {{ errorFormulario || errorCarga || errorDatos || errorArticulos }}
    </div>

    <div
      v-if="!estudiante"
      role="status"
      class="rounded-r-tag border-l-[3px] border-accent bg-accent-soft px-4 py-3 text-[14px] font-medium leading-5 text-accent"
    >
      Busca y selecciona un estudiante para habilitar los campos del reporte.
    </div>

    <div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.65fr)_minmax(340px,1fr)]">
      <!-- Columna izquierda: Estudiante + Narración y evidencia -->
      <div class="min-w-0 space-y-6">
        <section class="rounded-ctl border border-line bg-surface p-5">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-line-soft pb-3.5">
            <h2 class="text-[16px] font-semibold leading-snug text-ink">
              1. Estudiante
            </h2>

            <label v-if="esAdmin" class="flex items-center gap-2 text-[12px] font-semibold tracking-[0.04em] text-ink-soft">
              <span>Nivel</span>
              <span class="relative inline-flex">
                <select
                  v-model="nivelFiltro"
                  class="h-10 appearance-none rounded-ctl border border-line-field bg-surface pl-3 pr-9 text-[14px] font-normal text-ink transition-colors focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus"
                >
                  <option value="">Todos</option>
                  <option value="LICEO">Liceo</option>
                  <option value="ESCUELA">Escuela</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </span>
            </label>
          </div>

          <div class="mt-4 flex flex-wrap items-end gap-2">
            <div class="relative min-w-[14rem] flex-1">
              <label
                for="reporte-buscar-estudiante"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Cédula, nombre o apellido
              </label>
              <div class="relative">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="reporte-buscar-estudiante"
                  ref="buscadorInputRef"
                  v-model="termino"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  placeholder="Buscar estudiante por cédula o nombre"
                  :disabled="cargandoDatos"
                  class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                  :class="claseCampo"
                />
                <button
                  v-if="estudiante || termino"
                  type="button"
                  class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                  aria-label="Limpiar búsqueda de estudiante"
                  @click="nuevaBusqueda"
                >
                  <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                </button>

                <ul
                  v-if="resultados.length"
                  class="absolute left-0 right-0 top-[calc(100%+4px)] z-40 max-h-72 overflow-y-auto rounded-ctl border border-line bg-surface p-1 shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
                >
                  <li v-for="r in resultados" :key="r.id">
                    <button
                      type="button"
                      class="flex w-full items-center justify-between gap-3 rounded-tag px-2.5 py-2 text-left transition-colors hover:bg-accent-soft"
                      :class="focoAnillo"
                      @click="seleccionarEstudiante(r)"
                    >
                      <span class="min-w-0">
                        <span class="block truncate text-[14px] font-medium text-ink">
                          {{ nomEst(r) }}
                        </span>
                        <span class="block truncate text-[12px] text-ink-muted">
                          <span class="font-data tabular-nums">{{ fmtCedula(r.cedula) }}</span>
                          · {{ cursoDe(r) }} · {{ etiquetaNivel(r.nivel) }}
                        </span>
                      </span>
                      <span class="shrink-0 text-[12px] font-semibold text-accent">
                        Seleccionar
                      </span>
                    </button>
                  </li>
                </ul>
              </div>
            </div>

            <button
              v-if="estudiante || termino"
              type="button"
              class="inline-flex h-10 shrink-0 items-center rounded-ctl border border-line-field bg-surface px-3.5 text-[14px] font-medium text-ink transition-colors hover:bg-surface-inset"
              :class="focoAnillo"
              @click="nuevaBusqueda"
            >
              Cambiar estudiante
            </button>
          </div>

          <p v-if="buscando" role="status" class="mt-2 text-[12px] text-ink-muted">
            Buscando estudiante…
          </p>
          <p v-else-if="errorBusqueda" role="alert" class="mt-2 text-[13px] font-medium text-error">
            {{ errorBusqueda }}
          </p>

          <!-- Ficha del estudiante en texto plano (sin inputs bloqueados) -->
          <div
            v-if="estudiante"
            class="mt-4 rounded-ctl border border-line bg-surface-inset p-4"
          >
            <div class="flex flex-wrap items-baseline justify-between gap-2 border-b border-line-soft pb-3">
              <div>
                <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Estudiante seleccionado
                </p>
                <p class="mt-0.5 text-[16px] font-semibold text-ink">
                  {{ nomEst(estudiante) }}
                </p>
              </div>
              <span class="rounded-tag border border-line bg-surface px-2 py-0.5 text-[12px] font-semibold text-shell">
                {{ etiquetaNivel(estudiante.nivel) }}
              </span>
            </div>

            <dl class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Cédula
                </dt>
                <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                  {{ fmtCedula(estudiante.cedula) }}
                </dd>
              </div>
              <div>
                <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Grado y sección
                </dt>
                <dd class="mt-0.5 text-[14px] text-ink">
                  {{ cursoEstudiante }}
                </dd>
              </div>
              <div>
                <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Período lectivo
                </dt>
                <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                  {{ periodoEstudiante }}
                </dd>
              </div>
            </dl>
          </div>

          <p v-else class="mt-3 text-[13px] text-ink-muted">
            Escribe al menos 2 caracteres para buscar por cédula, nombre o apellido.
          </p>
        </section>

        <fieldset :disabled="!estudiante || guardando" class="relative m-0 border-0 p-0">
          <legend class="sr-only">Descripción del incidente y soporte</legend>

          <section class="rounded-ctl border border-line bg-surface p-5">
            <div class="border-b border-line-soft pb-3.5">
              <h2 class="text-[16px] font-semibold leading-snug text-ink">
                2. Descripción y derecho a la defensa
              </h2>
            </div>

            <div class="mt-4 space-y-4">
              <div>
                <label
                  for="reporte-incidencia"
                  class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Incidencia <span class="text-error">*</span>
                </label>
                <textarea
                  id="reporte-incidencia"
                  v-model="formulario.incidencia"
                  name="incidencia"
                  rows="6"
                  placeholder="Describe objetivamente los hechos ocurridos, lugar y contexto."
                  class="min-h-[156px] w-full resize-y rounded-ctl border border-line-field bg-surface p-3 text-[15px] leading-relaxed text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus disabled:cursor-not-allowed disabled:border-line disabled:bg-surface-inset disabled:text-ink-muted"
                ></textarea>
              </div>

              <div>
                <label
                  for="reporte-defensa"
                  class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Art. 88, LOPNNA: Derecho a la defensa <span class="text-error">*</span>
                </label>
                <textarea
                  id="reporte-defensa"
                  v-model="formulario.defensa"
                  name="defensa"
                  rows="4"
                  placeholder="Registra la versión o descargo expuesto por el estudiante."
                  class="min-h-[112px] w-full resize-y rounded-ctl border border-line-field bg-surface p-3 text-[15px] leading-relaxed text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus disabled:cursor-not-allowed disabled:border-line disabled:bg-surface-inset disabled:text-ink-muted"
                ></textarea>
              </div>

              <div class="border-t border-line-soft pt-4">
                <div class="flex flex-wrap items-baseline justify-between gap-2">
                  <span class="text-[12px] font-semibold tracking-[0.04em] text-ink-soft">
                    Evidencia adjunta (opcional)
                  </span>
                  <span id="ayuda-adjunto" class="font-data text-[12px] tabular-nums text-ink-muted">
                    {{ textoAdjunto }}
                  </span>
                </div>

                <div
                  v-if="modoEdicion && reporte?.archivoNombre"
                  class="mt-2 rounded-ctl border border-line bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink"
                >
                  <p class="font-medium">
                    Adjunto actual: <span class="font-data">{{ reporte.archivoNombre }}</span>
                  </p>
                  <label class="mt-1.5 inline-flex cursor-pointer items-center gap-2 text-ink-soft">
                    <input
                      v-model="formulario.quitarAdjunto"
                      type="checkbox"
                      class="h-4 w-4 rounded-tag border-line-field text-accent focus:ring-accent-focus"
                    />
                    <span>Quitar este adjunto al guardar</span>
                  </label>
                </div>

                <div
                  role="button"
                  tabindex="0"
                  aria-label="Adjuntar una imagen o archivo PDF"
                  aria-describedby="ayuda-adjunto"
                  class="relative mt-2 flex min-h-[88px] cursor-pointer flex-col items-center justify-center gap-1.5 overflow-hidden rounded-ctl border border-dashed px-4 py-3.5 text-center text-[13px] transition-colors"
                  :class="[
                    focoAnillo,
                    arrastrando
                      ? 'border-accent bg-accent-soft text-accent'
                      : 'border-line-field bg-surface-inset text-ink-soft hover:border-accent hover:bg-accent-soft/40',
                  ]"
                  @dragover.prevent="arrastrando = true"
                  @dragleave.prevent="arrastrando = false"
                  @drop.prevent="alSoltarArchivo"
                  @click="entradaArchivos?.click()"
                  @keydown.enter.prevent="entradaArchivos?.click()"
                  @keydown.space.prevent="entradaArchivos?.click()"
                >
                  <input
                    ref="entradaArchivos"
                    class="sr-only"
                    type="file"
                    :accept="ACEPTAR_ARCHIVOS"
                    @change="alSeleccionarArchivo"
                  />
                  <ArrowUpTrayIcon class="h-5 w-5 text-ink-muted" aria-hidden="true" />
                  <div class="flex flex-wrap items-center justify-center gap-2">
                    <span :class="formulario.archivo ? 'font-data font-medium text-ink' : ''">
                      {{
                        formulario.archivo
                          ? formulario.archivo.name
                          : modoEdicion
                            ? 'Arrastra otra imagen o PDF para reemplazar el adjunto, o haz clic para seleccionar'
                            : 'Arrastra una imagen o PDF aquí, o haz clic para seleccionarlo'
                      }}
                    </span>
                    <button
                      v-if="formulario.archivo"
                      type="button"
                      class="font-semibold text-accent underline underline-offset-2"
                      :class="focoAnillo"
                      @click.stop="quitarArchivo"
                    >
                      Quitar
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </section>
        </fieldset>
      </div>

      <!-- Columna derecha: Clasificación, encuadre reglamentario, horario y guardado -->
      <aside class="min-w-0 space-y-4">
        <fieldset :disabled="!estudiante || guardando" class="relative m-0 border-0 p-0">
          <legend class="sr-only">Clasificación y respaldo reglamentario</legend>

          <section class="rounded-ctl border border-line bg-surface p-5">
            <div class="border-b border-line-soft pb-3.5">
              <h2 class="text-[16px] font-semibold leading-snug text-ink">
                3. Clasificación y horario
              </h2>
            </div>

            <div class="mt-4 space-y-4">
              <!-- Tipo de reporte -->
              <fieldset class="relative m-0 border-0 p-0">
                <legend class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft">
                  Tipo de reporte <span class="text-error">*</span>
                </legend>
                <div class="grid grid-cols-2 gap-2">
                  <label
                    v-for="opcion in [
                      { valor: 'CONDUCTUAL', texto: 'Conductual' },
                      { valor: 'ACADEMICO', texto: 'Académico' },
                    ]"
                    :key="opcion.valor"
                    class="relative flex h-10 cursor-pointer items-center justify-center gap-2 rounded-ctl border px-3 text-[14px] font-medium transition-colors"
                    :class="[
                      formulario.categoria === opcion.valor
                        ? 'border-accent bg-accent-soft font-semibold text-accent'
                        : 'border-line-field bg-surface text-ink hover:bg-surface-inset',
                    ]"
                  >
                    <input
                      v-model="formulario.categoria"
                      type="radio"
                      name="categoria"
                      :value="opcion.valor"
                      class="sr-only"
                    />
                    <span>{{ opcion.texto }}</span>
                  </label>
                </div>
              </fieldset>

              <!-- Gravedad -->
              <fieldset class="relative m-0 border-0 p-0">
                <legend class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft">
                  Gravedad del incidente <span class="text-error">*</span>
                </legend>
                <div class="grid grid-cols-2 gap-2">
                  <label
                    v-for="nivel in [
                      { valor: 'LEVE', texto: 'Leve', detalle: 'Falta menor' },
                      { valor: 'GRAVE', texto: 'Grave', detalle: 'Falta mayor' },
                    ]"
                    :key="nivel.valor"
                    class="relative flex min-h-[48px] cursor-pointer flex-col justify-center rounded-ctl border px-3 py-1.5 transition-colors"
                    :class="[
                      formulario.gravedad === nivel.valor
                        ? nivel.valor === 'GRAVE'
                          ? 'border-warn bg-warn-soft text-warn'
                          : 'border-accent bg-accent-soft text-accent'
                        : 'border-line-field bg-surface text-ink hover:bg-surface-inset',
                    ]"
                  >
                    <input
                      v-model="formulario.gravedad"
                      type="radio"
                      name="gravedad"
                      :value="nivel.valor"
                      class="sr-only"
                    />
                    <span class="text-[14px] font-semibold leading-tight">{{ nivel.texto }}</span>
                    <span class="mt-0.5 text-[11px] opacity-80">{{ nivel.detalle }}</span>
                  </label>
                </div>
              </fieldset>

              <!-- Encuadre reglamentario agrupado (solo Conductual) -->
              <div v-if="esConductual" class="space-y-3 border-t border-line-soft pt-4">
                <fieldset class="relative m-0 border-0 p-0">
                  <legend class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft">
                    Reglamento aplicable <span class="text-error">*</span>
                  </legend>
                  <div class="space-y-1.5">
                    <label
                      v-for="reglamento in REGLAMENTOS_REPORTE"
                      :key="reglamento"
                      class="relative flex min-h-[40px] cursor-pointer items-center gap-2.5 rounded-ctl border px-3 py-2 text-[13px] transition-colors"
                      :class="[
                        formulario.reglamento === reglamento
                          ? 'border-accent bg-accent-soft font-semibold text-accent'
                          : 'border-line-field bg-surface text-ink hover:bg-surface-inset',
                      ]"
                    >
                      <input
                        v-model="formulario.reglamento"
                        type="radio"
                        name="reglamento"
                        :value="reglamento"
                        class="h-4 w-4 border-line-field text-accent focus:ring-accent-focus"
                      />
                      <span>{{ reglamento }}</span>
                    </label>
                  </div>
                </fieldset>

                <div>
                  <label
                    for="reporte-articulo"
                    class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Artículo <span class="text-error">*</span>
                  </label>
                  <div class="relative">
                    <select
                      id="reporte-articulo"
                      v-model="formulario.articulo"
                      name="articulo"
                      :title="
                        articuloSeleccionado
                          ? `Art. ${articuloSeleccionado.numero} — ${articuloSeleccionado.texto}`
                          : undefined
                      "
                      class="appearance-none pl-3 pr-9"
                      :class="claseCampo"
                    >
                      <option value="" disabled>Seleccionar artículo</option>
                      <option
                        v-for="articulo in articulosDisponibles"
                        :key="articulo.id"
                        :value="articulo.id"
                      >
                        Art. {{ articulo.numero }} — {{ articulo.texto }}
                      </option>
                    </select>
                    <ChevronDownIcon
                      class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                      aria-hidden="true"
                    />
                  </div>
                  <p
                    v-if="articuloSeleccionado"
                    class="mt-1.5 rounded-tag bg-surface-inset px-2.5 py-1.5 text-[12px] leading-4 text-ink-soft"
                  >
                    <span class="font-data font-semibold text-ink">Art. {{ articuloSeleccionado.numero }}:</span>
                    {{ articuloSeleccionado.texto }}
                  </p>
                </div>

                <p
                  v-if="!cargandoArticulos && !articulosDisponibles.length"
                  role="status"
                  class="rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-3 py-2 text-[12px] font-medium text-warn"
                >
                  No hay artículos registrados para la gravedad seleccionada.
                </p>
              </div>

              <!-- Fecha y hora -->
              <div class="grid grid-cols-2 gap-3 border-t border-line-soft pt-4">
                <div>
                  <label
                    for="reporte-fecha"
                    class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Fecha
                  </label>
                  <input
                    id="reporte-fecha"
                    v-model="formulario.fecha"
                    type="date"
                    name="fecha"
                    class="px-3 font-data tabular-nums [color-scheme:light]"
                    :class="claseCampo"
                  />
                </div>

                <div>
                  <label
                    for="reporte-hora"
                    class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                  >
                    Hora
                  </label>
                  <input
                    id="reporte-hora"
                    v-model="formulario.hora"
                    type="time"
                    name="hora"
                    class="px-3 font-data tabular-nums [color-scheme:light]"
                    :class="claseCampo"
                  />
                </div>
              </div>

              <!-- Docente y asignatura derivados automáticamente (sin inputs bloqueados) -->
              <div class="rounded-ctl bg-surface-inset px-3.5 py-3">
                <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Asignación según horario (automático)
                </p>
                <dl class="mt-2 space-y-2">
                  <div>
                    <dt class="text-[11px] font-semibold text-ink-muted">Docente</dt>
                    <dd class="mt-0.5 text-[14px] font-medium text-ink">
                      {{
                        docenteDerivado.cargando
                          ? 'Consultando horario…'
                          : docenteDerivado.docente || (estudiante ? 'Sin docente asignado' : '—')
                      }}
                    </dd>
                  </div>
                  <div>
                    <dt class="text-[11px] font-semibold text-ink-muted">Asignatura</dt>
                    <dd class="mt-0.5 text-[14px] text-ink">
                      {{ estudiante ? docenteDerivado.asignatura || '—' : '—' }}
                    </dd>
                  </div>
                </dl>

                <p
                  v-if="estudiante && docenteDerivado.aviso && !docenteDerivado.cargando"
                  role="status"
                  class="mt-2.5 flex flex-wrap items-center gap-2 border-t border-line-soft pt-2 text-[12px] font-medium text-warn"
                >
                  <span>{{ docenteDerivado.aviso }}</span>
                  <button
                    type="button"
                    class="font-semibold text-accent underline underline-offset-2"
                    :class="focoAnillo"
                    @click="resolverDocente"
                  >
                    Reintentar
                  </button>
                </p>
              </div>
            </div>
          </section>
        </fieldset>

        <!-- Barra de acciones del formulario -->
        <div class="flex flex-wrap items-center justify-end gap-2 rounded-ctl border border-line bg-surface p-4">
          <button
            type="button"
            class="inline-flex h-10 items-center justify-center rounded-ctl border border-line-field bg-surface px-4 text-[15px] font-medium text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-50"
            :class="focoAnillo"
            :disabled="guardando"
            @click="emit('cancel')"
          >
            Cancelar
          </button>
          <button
            type="submit"
            class="inline-flex h-10 items-center justify-center rounded-ctl bg-accent px-4 text-[15px] font-medium text-surface transition-colors hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50"
            :class="focoAnillo"
            :disabled="guardando || cargandoDatos || docenteDerivado.cargando || !estudiante"
          >
            {{ guardando ? 'Guardando…' : modoEdicion ? 'Guardar cambios' : 'Registrar reporte' }}
          </button>
        </div>
      </aside>
    </div>
  </form>
</template>