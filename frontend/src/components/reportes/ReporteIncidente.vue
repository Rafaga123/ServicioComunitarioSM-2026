<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { nomEst } from '@/components/gestion-academica/helpers'
import { sesion } from '@/services/auth'
import { buscarEstudiantes, obtenerEstudiante } from '@/services/estudiantes'
import { consultarHorarioEstudiante } from '@/services/horarios'
import { obtenerSeccion } from '@/services/secciones'
import { listarArticulos } from '@/services/catalogos'
import {
  CATEGORIAS_REPORTE,
  etiquetaGravedad,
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

// Los campos automáticos van disabled: así no reciben foco ni evidencian edición.
const claseCampoAuto = 'form-control form-control--auto'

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
  }
})

watch(() => formulario.gravedad, () => {
  const seleccionado = articulos.value.find(
    (articulo) => String(articulo.id) === String(formulario.articulo),
  )
  if (seleccionado && seleccionado.gravedad !== formulario.gravedad) {
    formulario.articulo = ''
  }
})

watch(() => formulario.articulo, () => {
  const seleccionado = articulos.value.find(
    (articulo) => String(articulo.id) === String(formulario.articulo),
  )
  // En conductual la gravedad la define el artículo; el backend exige que
  // coincidan. En académico la gravedad la elige el coordinador.
  if (esConductual.value && seleccionado) {
    formulario.gravedad = seleccionado.gravedad
  }
})

onMounted(() => {
  cargarArticulos()
  estadoInicial.value = estadoActual()
  window.addEventListener('beforeunload', avisarCierre)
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
  // Se conserva lo que el usuario escribió; la cédula va en su propio campo.
  resultados.value = []
  errorBusqueda.value = ''
  errorFormulario.value = ''
}

function nuevaBusqueda() {
  solicitudBusqueda += 1
  clearTimeout(temporizadorBusqueda)
  termino.value = ''
  limpiarSeleccionEstudiante()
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
  } catch (error) {
    if (solicitud !== solicitudInicial) return
    errorDatos.value = error?.message || 'No se pudo cargar el reporte.'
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

// Píldoras de gravedad: rellenas cuando están inactivas y con borde al seleccionarse
function claseSeveridad(valor) {
  const seleccionado = formulario.gravedad === valor
  if (valor === 'GRAVE') {
    return seleccionado
      ? 'severity severity--grave is-selected'
      : 'severity severity--grave'
  }
  return seleccionado
    ? 'severity severity--mild is-selected'
    : 'severity severity--mild'
}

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
</script>

<template>
  <form class="reporte-form" @submit.prevent="enviarFormulario">
    <div
      v-if="errorCarga || errorDatos || errorFormulario || errorArticulos"
      ref="bannerErrores"
      role="alert"
      tabindex="-1"
      class="form-alert"
    >
      {{ errorFormulario || errorCarga || errorDatos || errorArticulos }}
    </div>

    <p v-if="!estudiante" role="status" class="form-notice">
      Busca y selecciona un estudiante para habilitar el resto del formulario.
    </p>

    <section class="form-card">
      <div class="form-card-head">
        <div class="form-card-heading">
          <span class="step-badge" aria-hidden="true">1</span>
          <h2 class="form-card-title">Datos del estudiante</h2>
        </div>
        <label v-if="esAdmin" class="inline-field">
          <span>Nivel</span>
          <select v-model="nivelFiltro" class="form-control nivel-select">
            <option value="">Todos</option>
            <option value="LICEO">Liceo</option>
            <option value="ESCUELA">Escuela</option>
          </select>
        </label>
      </div>

      <div class="search-row">
        <label class="form-field search-field">
          <span>Cédula, nombre o apellido</span>
          <div class="search-wrap">
            <svg
              aria-hidden="true"
              class="search-icon"
              width="16"
              height="16"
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
              v-model="termino"
              type="search"
              autocomplete="off"
              placeholder="Buscar estudiante"
              :disabled="cargandoDatos"
              class="form-control search-input"
            />
            <ul v-if="resultados.length" class="suggestions">
              <li v-for="r in resultados" :key="r.id">
                <button
                  type="button"
                  class="suggestion-item"
                  @click="seleccionarEstudiante(r)"
                >
                  <span class="suggestion-body">
                    <span class="suggestion-title">{{ nomEst(r) }}</span>
                    <span class="suggestion-meta">
                      {{ fmtCedula(r.cedula) }} · {{ cursoDe(r) }} · {{ etiquetaNivel(r.nivel) }}
                    </span>
                  </span>
                  <span class="suggestion-cta">Seleccionar</span>
                </button>
              </li>
            </ul>
          </div>
        </label>

        <button
          v-if="estudiante || termino"
          type="button"
          class="btn btn-secondary btn-sm"
          @click="nuevaBusqueda"
        >
          Limpiar
        </button>
      </div>

      <p v-if="errorBusqueda" role="alert" class="field-error">
        {{ errorBusqueda }}
      </p>

      <div class="form-grid form-grid--student">
        <label class="form-field form-field--wide">
          <span>Nombre y apellido</span>
          <input
            :value="estudiante ? nomEst(estudiante) : ''"
            placeholder="Se completa al buscar"
            type="text"
            name="nombreEstudiante"
            :class="claseCampoAuto"
            disabled
          />
        </label>

        <label class="form-field">
          <span>Cédula</span>
          <input
            :value="estudiante ? fmtCedula(estudiante.cedula) : ''"
            placeholder="Se completa al buscar"
            type="text"
            name="cedulaEstudiante"
            :class="claseCampoAuto"
            disabled
          />
        </label>

        <label class="form-field">
          <span>Nivel</span>
          <input
            :value="estudiante ? etiquetaNivel(estudiante.nivel) : ''"
            placeholder="—"
            type="text"
            name="nivelEstudiante"
            :class="claseCampoAuto"
            disabled
          />
        </label>

        <label class="form-field">
          <span>Curso</span>
          <input :value="cursoEstudiante" type="text" name="curso" :class="claseCampoAuto" disabled />
        </label>

        <label class="form-field">
          <span>Período lectivo</span>
          <input
            :value="periodoEstudiante"
            type="text"
            name="periodo"
            :class="claseCampoAuto"
            disabled
          />
        </label>
      </div>
    </section>

    <fieldset :disabled="!estudiante || guardando" class="form-fieldset">
      <legend class="sr-only">Datos del reporte</legend>

      <section class="form-card">
        <div class="form-card-head">
          <div class="form-card-heading">
            <span class="step-badge" aria-hidden="true">2</span>
            <h2 class="form-card-title">Datos del incidente</h2>
          </div>
        </div>

        <div class="form-grid form-grid--incident">
          <label class="form-field">
            <span>Tipo de reporte <span class="required">*</span></span>
            <select v-model="formulario.categoria" name="categoria" class="form-control">
              <option value="" disabled>Seleccionar</option>
              <option value="CONDUCTUAL">Conductual</option>
              <option value="ACADEMICO">Académico</option>
            </select>
          </label>

          <label v-if="esConductual" class="form-field">
            <span>Artículo <span class="required">*</span></span>
            <select v-model="formulario.articulo" name="articulo" class="form-control">
              <option value="" disabled>Seleccionar</option>
              <option
                v-for="articulo in articulosDisponibles"
                :key="articulo.id"
                :value="articulo.id"
              >
                Art. {{ articulo.numero }} — {{ articulo.texto }}
              </option>
            </select>
          </label>

          <label class="form-field">
            <span>Fecha</span>
            <input v-model="formulario.fecha" type="date" name="fecha" class="form-control" />
          </label>

          <label class="form-field">
            <span>Hora</span>
            <input v-model="formulario.hora" type="time" name="hora" class="form-control" />
          </label>

          <label class="form-field">
            <span>Docente</span>
            <input
              :value="docenteDerivado.docente || (docenteDerivado.cargando ? 'Consultando horario…' : '')"
              type="text"
              name="docente"
              placeholder="Se completa según el horario"
              :class="claseCampoAuto"
              disabled
            />
          </label>

          <label class="form-field">
            <span>Asignatura</span>
            <input
              :value="estudiante ? docenteDerivado.asignatura || '—' : ''"
              type="text"
              name="asignatura"
              placeholder="Se completa según el horario"
              :class="claseCampoAuto"
              disabled
            />
          </label>
        </div>

        <p
          v-if="esConductual && !cargandoArticulos && !articulosDisponibles.length"
          role="status"
          class="field-error field-error--spaced"
        >
          No hay artículos registrados para la gravedad seleccionada.
        </p>

        <div v-if="esConductual" class="legal-box">
          <p class="legal-title">Fundamento legal</p>
          <fieldset class="choice-row">
            <legend class="sr-only">Reglamento</legend>
            <label
              v-for="reglamento in REGLAMENTOS_REPORTE"
              :key="reglamento"
              :class="['choice', formulario.reglamento === reglamento ? 'is-selected' : '']"
            >
              <input
                v-model="formulario.reglamento"
                class="radio-mark"
                type="radio"
                name="reglamento"
                :value="reglamento"
              />
              <span>{{ reglamento }}</span>
            </label>
          </fieldset>
        </div>

        <p
          v-if="estudiante && docenteDerivado.aviso && !docenteDerivado.cargando"
          role="status"
          class="field-error field-error--spaced field-error--inline"
        >
          {{ docenteDerivado.aviso }}
          <button
            type="button"
            class="text-link"
            @click="resolverDocente"
          >
            Reintentar
          </button>
        </p>

        <div v-if="esConductual" class="info-box">
          Gravedad: <strong>{{ etiquetaGravedad(formulario.gravedad) }}</strong> · definida por el artículo seleccionado.
        </div>
        <fieldset v-else class="severity-fieldset">
          <legend class="severity-legend">
            Gravedad del incidente <span class="required">*</span>
          </legend>
          <div class="severity-row">
            <label
              v-for="nivel in [
                { valor: 'LEVE', texto: 'Leve', detalle: 'Falta menor' },
                { valor: 'GRAVE', texto: 'Grave', detalle: 'Falta mayor' },
              ]"
              :key="nivel.valor"
              :class="claseSeveridad(nivel.valor)"
            >
              <input
                v-model="formulario.gravedad"
                class="visually-hidden"
                type="radio"
                name="gravedad"
                :value="nivel.valor"
              />
              <span class="severity-title">{{ nivel.texto }}</span>
              <span class="severity-note">{{ nivel.detalle }}</span>
            </label>
          </div>
        </fieldset>
      </section>

      <section class="form-card">
        <div class="form-card-head">
          <div class="form-card-heading">
            <span class="step-badge" aria-hidden="true">3</span>
            <h2 class="form-card-title">Descripción y acciones</h2>
          </div>
        </div>

        <label class="form-field">
          <span>Incidencia <span class="required">*</span></span>
          <textarea
            v-model="formulario.incidencia"
            class="form-control form-control--area"
            name="incidencia"
            rows="4"
          ></textarea>
        </label>

        <label class="form-field form-field--spaced">
          <span>Art.88, LOPNNA: Derecho a la Defensa <span class="required">*</span></span>
          <textarea
            v-model="formulario.defensa"
            class="form-control form-control--area"
            name="defensa"
            rows="3"
          ></textarea>
        </label>

        <div
          v-if="modoEdicion && reporte?.archivoNombre"
          class="attachment-note"
        >
          <p class="attachment-note-title">Adjunto actual: {{ reporte.archivoNombre }}</p>
          <label class="check-row">
            <input v-model="formulario.quitarAdjunto" type="checkbox" class="check-mark" />
            <span>Quitar este adjunto al guardar</span>
          </label>
        </div>

        <p id="ayuda-adjunto" class="hint">
          Formatos permitidos: {{ textoAdjunto }}.
        </p>
        <div
          :class="['dropzone', arrastrando ? 'is-dragging' : '']"
          @dragover.prevent="arrastrando = true"
          @dragleave.prevent="arrastrando = false"
          @drop.prevent="alSoltarArchivo"
          @click="entradaArchivos?.click()"
          @keydown.enter.prevent="entradaArchivos?.click()"
          @keydown.space.prevent="entradaArchivos?.click()"
          role="button"
          tabindex="0"
          aria-label="Adjuntar una imagen o archivo PDF"
          aria-describedby="ayuda-adjunto"
        >
          <input
            ref="entradaArchivos"
            class="sr-only"
            type="file"
            :accept="ACEPTAR_ARCHIVOS"
            @change="alSeleccionarArchivo"
          />
          <span class="dropzone-icon" aria-hidden="true">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 16V4" />
              <path d="M7 9l5-5 5 5" />
              <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
            </svg>
          </span>
          <span class="dropzone-text">
            <span>
              {{
                formulario.archivo
                  ? formulario.archivo.name
                  : modoEdicion
                    ? 'Arrastra otra imagen o PDF para reemplazar el adjunto (opcional)'
                    : 'Arrastra una imagen o PDF (opcional) o haz clic para seleccionarlo'
              }}
            </span>
            <button
              v-if="formulario.archivo"
              type="button"
              class="text-link"
              @click.stop="quitarArchivo"
            >
              Quitar
            </button>
          </span>
        </div>
      </section>
    </fieldset>

    <div class="form-actions">
      <button
        type="button"
        class="btn btn-secondary"
        :disabled="guardando"
        @click="emit('cancel')"
      >
        Cancelar
      </button>
      <button
        type="submit"
        class="btn btn-primary"
        :disabled="guardando || cargandoDatos || docenteDerivado.cargando || !estudiante"
      >
        {{ guardando ? 'Guardando…' : modoEdicion ? 'Guardar cambios' : 'Registrar reporte' }}
      </button>
    </div>
  </form>
</template>

<style scoped>
/* ───────────── Tokens ───────────── */
.reporte-form {
  --line: rgba(15, 23, 42, 0.08);
  --line-strong: rgba(15, 23, 42, 0.14);
  --line-soft: rgba(15, 23, 42, 0.05);
  --ink: #16202b;
  --ink-soft: #64748b;
  --ink-faint: #8b95a3;
  --brand: #304bbc;
  --brand-strong: #253d9f;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --radius-panel: 20px;
  --radius-control: 10px;
  --radius-sm: 8px;
  --radius-badge: 6px;
  --shadow-card:
    0 14px 28px -8px rgba(30, 41, 59, 0.1),
    0 4px 10px -2px rgba(48, 75, 188, 0.06),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  position: relative;
  display: grid;
  width: 100%;
  max-width: 1000px;
  margin-inline: auto;
  gap: 14px;
  color: var(--ink);
}

/* ───────────── Avisos ───────────── */
.form-alert {
  padding: 9px 14px;
  border: 1px solid rgba(178, 59, 50, 0.22);
  border-radius: var(--radius-control);
  background: #fdf1f0;
  color: #8a1c14;
  font-size: 12.5px;
  font-weight: 600;
}

.form-notice {
  margin: 0;
  padding: 9px 14px;
  border: 1px solid rgba(48, 75, 188, 0.14);
  border-radius: var(--radius-control);
  background: #eef3fb;
  color: #233e47;
  font-size: 12.5px;
  font-weight: 600;
}

/* ───────────── Paneles de sección ───────────── */
.form-fieldset {
  display: grid;
  width: 100%;
  gap: 14px;
  margin: 0;
  padding: 0;
  border: 0;
  transition: opacity 200ms var(--ease-out);
}

.form-fieldset:disabled {
  opacity: 0.62;
}

.form-card {
  padding: 14px 16px 16px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: var(--radius-panel);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-card);
}

.form-card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 12px;
  margin: -14px -16px 14px;
  padding: 10px 16px;
  border-bottom: 1px solid var(--line-soft);
  border-radius: var(--radius-panel) var(--radius-panel) 0 0;
  background: #fcfdff;
}

.form-card-heading {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.step-badge {
  display: grid;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  place-items: center;
  border: 1px solid rgba(48, 75, 188, 0.16);
  border-radius: var(--radius-badge);
  background: #eef1fa;
  color: var(--brand-strong);
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

.form-card-title {
  margin: 0;
  color: var(--ink);
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.25;
  letter-spacing: -0.012em;
}

.inline-field {
  display: flex;
  align-items: center;
  gap: 7px;
  color: #414b57;
  font-size: 11px;
  font-weight: 600;
}

/* ───────────── Campos ───────────── */
.form-field {
  display: grid;
  min-width: 0;
  gap: 4px;
  color: #414b57;
  font-size: 11px;
  font-weight: 600;
}

.form-field--spaced {
  margin-top: 10px;
}

.required {
  color: #b23b32;
  font-weight: 700;
}

.form-control {
  width: 100%;
  min-height: 38px;
  padding: 7px 11px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-control);
  background: #fff;
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 400;
  box-shadow:
    inset 0 3px 7px rgba(148, 163, 184, 0.24),
    inset 0 -2px 3px rgba(255, 255, 255, 0.9),
    0 2px 0 rgba(255, 255, 255, 0.75);
  transition:
    border-color 150ms ease,
    box-shadow 150ms ease,
    background-color 150ms ease;
}

.form-control:focus {
  outline: none;
  border-color: #3454c5;
  box-shadow:
    0 0 0 3px rgba(52, 84, 197, 0.14),
    inset 0 2px 3px rgba(255, 255, 255, 0.9);
}

.form-control:disabled {
  cursor: not-allowed;
  border-color: var(--line);
  background: #f4f6f8;
  color: #5b6a72;
}

.form-control--auto {
  background: #f8fafc;
  color: #475569;
}

.form-control--area {
  min-height: 96px;
  resize: vertical;
  line-height: 1.55;
}

.form-control--area[name='defensa'] {
  min-height: 72px;
}

.nivel-select {
  width: auto;
  min-width: 124px;
}

/* ───────────── Buscador ───────────── */
.search-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 8px;
}

.search-field {
  flex: 1;
  min-width: 14rem;
}

.search-wrap {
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

.search-input {
  padding-left: 34px;
}

.suggestions {
  position: absolute;
  top: calc(100% + 4px);
  right: 0;
  left: 0;
  z-index: 40;
  max-height: 19rem;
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
  align-items: center;
  justify-content: space-between;
  gap: 8px;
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

.suggestion-body {
  min-width: 0;
}

.suggestion-title {
  display: block;
  overflow: hidden;
  color: #1b2a2f;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.suggestion-meta {
  display: block;
  overflow: hidden;
  color: #59606c;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.suggestion-cta {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 11px;
  font-weight: 700;
}

.field-error {
  margin: 8px 0 0;
  color: #8a1c14;
  font-size: 11.5px;
  font-weight: 600;
}

.field-error--spaced {
  margin-top: 10px;
}

.field-error--inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

@media (hover: hover) and (pointer: fine) {
  .suggestion-item:hover {
    background: #eef3fb;
  }
}

/* ───────────── Rejillas ───────────── */
.form-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 11px 12px;
}

.form-grid--student {
  margin-top: 10px;
}

/* ───────────── Fundamento legal ───────────── */
.legal-box {
  margin-top: 12px;
  padding: 10px 12px;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius-control);
  background: #f8fafc;
}

.legal-title {
  margin: 0 0 7px;
  color: #55606d;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.choice-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  padding: 0;
  border: 0;
}

.choice {
  position: relative;
  display: inline-flex;
  min-height: 32px;
  align-items: center;
  gap: 7px;
  padding: 0 11px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: #fff;
  color: #414b57;
  font-size: 12px;
  font-weight: 600;
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    color 150ms ease,
    border-color 150ms ease,
    background-color 150ms ease,
    box-shadow 150ms ease;
}

.choice::before {
  content: '';
  width: 11px;
  height: 11px;
  flex-shrink: 0;
  border: 1.5px solid currentColor;
  border-radius: 999px;
  opacity: 0.35;
}

.choice:active {
  transform: scale(0.97);
}

.choice:focus-within {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.choice.is-selected {
  border-color: rgba(48, 75, 188, 0.5);
  background: #eef1fa;
  color: #253d9f;
  box-shadow: inset 0 0 0 1px rgba(48, 75, 188, 0.38);
}

.choice.is-selected::before {
  border-color: currentColor;
  background: currentColor;
  box-shadow: inset 0 0 0 2px #eef1fa;
  opacity: 1;
}

.radio-mark {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  opacity: 0;
  pointer-events: none;
}

@media (hover: hover) and (pointer: fine) {
  .choice:not(.is-selected):hover {
    border-color: rgba(72, 92, 168, 0.4);
    background: #f7f8fc;
  }
}

/* ───────────── Gravedad ───────────── */
.info-box {
  margin-top: 12px;
  padding: 8px 11px;
  border: 1px solid rgba(48, 75, 188, 0.1);
  border-radius: var(--radius-sm);
  background: #eef1fa;
  color: #253d9f;
  font-size: 11.5px;
}

.severity-fieldset {
  margin: 12px 0 0;
  padding: 0;
  border: 0;
}

.severity-legend {
  margin-bottom: 7px;
  color: #414b57;
  font-size: 11px;
  font-weight: 600;
}

.severity-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.severity {
  position: relative;
  display: flex;
  min-width: 150px;
  min-height: 48px;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  gap: 1px;
  padding: 8px 12px 8px 34px;
  border: 1px solid transparent;
  border-radius: var(--radius-control);
  line-height: 1.25;
  text-align: left;
  cursor: pointer;
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
  transition:
    transform 150ms var(--ease-out),
    border-color 150ms ease,
    background-color 150ms ease,
    box-shadow 150ms ease;
}

.severity::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 12px;
  width: 12px;
  height: 12px;
  border: 1.5px solid currentColor;
  border-radius: 999px;
  opacity: 0.45;
  transform: translateY(-50%);
}

.severity:active {
  transform: scale(0.98);
}

.severity:focus-within {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.severity--grave {
  border-color: rgba(114, 82, 11, 0.14);
  background: #fdf7e7;
  color: #6b4e0a;
}

.severity--mild {
  border-color: rgba(40, 93, 59, 0.14);
  background: #eef8f2;
  color: #285d3b;
}

.severity.is-selected {
  border-color: currentColor;
  background: #fff;
  box-shadow: inset 0 0 0 1px currentColor;
}

.severity.is-selected::before {
  background: currentColor;
  box-shadow: inset 0 0 0 2.5px #fff;
  opacity: 1;
}

.severity-title {
  font-size: 13.5px;
  font-weight: 700;
}

.severity-note {
  font-size: 10.5px;
  font-weight: 400;
  opacity: 0.75;
}

.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

/* ───────────── Adjunto ───────────── */
.attachment-note {
  margin-top: 10px;
  padding: 8px 11px;
  border: 1px solid rgba(48, 75, 188, 0.1);
  border-radius: var(--radius-sm);
  background: #eef3fb;
  color: #233e47;
  font-size: 11.5px;
}

.attachment-note-title {
  margin: 0;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.check-row {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 3px;
  cursor: pointer;
}

.check-mark {
  accent-color: #304bbc;
}

.hint {
  margin: 10px 0 0;
  color: var(--ink-faint);
  font-size: 10.5px;
}

.dropzone {
  display: flex;
  min-height: 96px;
  margin-top: 5px;
  padding: 14px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px dashed rgba(15, 23, 42, 0.18);
  border-radius: var(--radius-control);
  background: #f8fafc;
  color: #414b57;
  font-size: 12.5px;
  text-align: center;
  cursor: pointer;
  transition:
    transform 160ms var(--ease-out),
    border-color 150ms ease,
    background-color 150ms ease,
    color 150ms ease;
}

.dropzone:active {
  transform: scale(0.99);
}

.dropzone:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 1px;
}

.dropzone.is-dragging {
  border-color: #3454c5;
  background: #eef1fa;
  color: var(--brand-strong);
  transform: scale(1.005);
}

.dropzone-icon {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: #fff;
  color: var(--ink-soft);
  transition:
    transform 160ms var(--ease-out),
    border-color 150ms ease,
    color 150ms ease;
}

.dropzone.is-dragging .dropzone-icon {
  border-color: rgba(48, 75, 188, 0.22);
  color: var(--brand);
  transform: translateY(-2px);
}

.dropzone-text {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px;
  overflow-wrap: anywhere;
}

@media (hover: hover) and (pointer: fine) {
  .dropzone:hover {
    border-color: rgba(48, 75, 188, 0.4);
    background: #f2f5fb;
  }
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
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 160ms ease,
    border-color 160ms ease,
    color 160ms ease;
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
  opacity: 0.6;
}

.btn-sm {
  min-height: 32px;
  padding: 0 10px;
  border-radius: var(--radius-sm);
  font-size: 11.5px;
}

.btn-primary {
  border-color: var(--brand);
  background: var(--brand);
  color: #fff;
  font-weight: 700;
  box-shadow:
    0 8px 18px -4px rgba(48, 75, 188, 0.38),
    inset 0 2px 2px rgba(255, 255, 255, 0.35),
    inset 0 -3px 5px rgba(15, 23, 42, 0.25);
}

.btn-secondary {
  border-color: var(--line);
  background: #fff;
  color: #334155;
}

@media (hover: hover) and (pointer: fine) {
  .btn-primary:hover:not(:disabled) {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
  }

  .btn-secondary:hover:not(:disabled) {
    border-color: var(--line-strong);
    background: #f6f8fb;
  }
}

.text-link {
  padding: 0;
  border: 0;
  background: transparent;
  color: #3454c5;
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.text-link:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.form-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 2px;
}

/* ───────────── Rejillas responsivas ───────────── */
@media (min-width: 521px) {
  .form-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .form-field--wide {
    grid-column: span 2;
  }
}

@media (min-width: 761px) {
  .form-grid--incident {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 520px) {
  .form-card {
    padding: 12px 12px 14px;
  }

  .form-card-head {
    margin: -12px -12px 12px;
    padding: 10px 12px;
  }

  .severity {
    flex: 1 1 100%;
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

@keyframes fade-only {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .btn,
  .choice,
  .severity,
  .dropzone,
  .dropzone-icon,
  .suggestion-item,
  .form-control,
  .form-fieldset {
    transition-duration: 1ms;
  }

  .btn:active,
  .choice:active,
  .severity:active,
  .dropzone:active,
  .dropzone.is-dragging,
  .dropzone.is-dragging .dropzone-icon,
  .suggestion-item:active {
    transform: none;
  }

  .suggestions {
    animation: fade-only 160ms ease both;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .form-card {
    background: #fff;
    backdrop-filter: none;
  }
}
</style>