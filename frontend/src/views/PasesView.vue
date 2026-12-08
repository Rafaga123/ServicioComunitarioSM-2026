<script setup>
import {
  ref,
  reactive,
  computed,
  watch,
  onMounted,
  onBeforeUnmount,
  nextTick,
} from 'vue'
import {
  MagnifyingGlassIcon,
  XMarkIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ArrowPathIcon,
} from '@heroicons/vue/24/outline'
import { useRecursoPaginado } from '@/composables/useRecursoPaginado'
import { norm, nomEst, nomPersona } from '@/components/gestion-academica/helpers'
import { sesion } from '@/services/auth'
import { buscarEstudiantes, obtenerEstudiante } from '@/services/estudiantes'
import { obtenerSeccion } from '@/services/secciones'
import { obtenerRepresentante } from '@/services/representantes'
import { consultarHorarioEstudiante } from '@/services/horarios'
import {
  listarPases,
  listarTodosPases,
  crearPase,
  actualizarPase,
  eliminarPase,
  subirArchivoPase,
  descargarArchivoPase,
  descargarPdfPase,
  quitarArchivoPase,
} from '@/services/pases'
import { ACEPTAR_ARCHIVOS, validarArchivoAdjunto } from '@/utils/archivos'

// ───────────── Helpers de fecha / formato ─────────────
const pad = (n) => String(n).padStart(2, '0')
const hoyISO = () => {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
const horaActual = () => {
  const d = new Date()
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`
}
const fmtFecha = (iso) => {
  const [anio, mes, dia] = String(iso ?? '').slice(0, 10).split('-')
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '—'
}
const fmtCedula = (cedula) => {
  const limpio = String(cedula ?? '').replace(/\D/g, '')
  return limpio ? `V-${limpio.replace(/\B(?=(\d{3})+(?!\d))/g, '.')}` : '—'
}
const fmtTamano = (bytes) => {
  const n = Number(bytes)
  if (!n) return '—'
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}
const gradoSeccion = (est) =>
  est ? `${est.gradoNombre ?? ''} ${est.seccionLetra ?? ''}`.trim() || '—' : '—'
const etiquetaNivel = (nivel) =>
  nivel === 'LICEO' ? 'Liceo' : nivel === 'ESCUELA' ? 'Escuela' : '—'

// ───────────── Catálogos ─────────────
const TIPOS = ['ENTRADA', 'SALIDA']
const tipoLabel = (tipo) => (tipo === 'ENTRADA' ? 'Entrada' : tipo === 'SALIDA' ? 'Salida' : tipo)
// La entrada solo puede ser por retardo; la salida tiene dos motivos válidos.
const motivosPorTipo = {
  ENTRADA: ['Retardo'],
  SALIDA: ['Retirado por representante', 'Malestar de salud'],
}
const motivosTodos = [...new Set(Object.values(motivosPorTipo).flat())]
const LIMITE_PASES = 3

// Nivel del usuario: el administrador no tiene nivel y ve ambos.
const nivelSesion = computed(() => sesion.usuario?.nivel || '')

// Pestañas: Registrar (por defecto) e Historial.
const tabActiva = ref('registrar')
const busquedaRef = ref(null)
const filtroTextoRef = ref(null)

const enfocarBuscador = () => {
  if (window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => busquedaRef.value?.focus())
  }
}

const cambiarTab = (destino) => {
  tabActiva.value = destino
}

const navegarTabs = (event) => {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  const destino =
    event.key === 'ArrowLeft'
      ? 'registrar'
      : event.key === 'ArrowRight'
        ? 'historial'
        : event.key === 'Home'
          ? 'registrar'
          : 'historial'
  tabActiva.value = destino
  nextTick(() => document.getElementById(`pases-tab-${destino}`)?.focus())
}

// ═════════════ SECCIÓN 1: Búsqueda y formulario ═════════════
const termino = ref('')
const resultados = ref([])
const buscando = ref(false)
const errorBusqueda = ref('')
const estudiante = ref(null)
let solicitudBusqueda = 0
let temporizadorBusqueda = null

const error = ref('')
const exito = ref('')
const guardando = ref(false)
let temporizadorExito = null

const form = reactive({
  tipo: 'ENTRADA',
  motivo: 'Retardo',
  autorizador: '',
  fecha: hoyISO(),
  hora: horaActual(),
})

const motivosDelTipo = computed(() => motivosPorTipo[form.tipo] ?? [])

watch(
  () => form.tipo,
  (tipo) => {
    form.motivo = motivosPorTipo[tipo]?.[0] ?? ''
    form.autorizador = ''
  },
)

const ahora = () => {
  form.fecha = hoyISO()
  form.hora = horaActual()
}

// ───────────── Pases del estudiante seleccionado ─────────────
const pasesEstudiante = ref([])
const cargandoPasesEst = ref(false)
const errorPasesEst = ref('')

const cargarPasesEstudiante = async (idEstudiante) => {
  if (!idEstudiante) {
    pasesEstudiante.value = []
    return
  }
  cargandoPasesEst.value = true
  errorPasesEst.value = ''
  try {
    const { items } = await listarTodosPases({ idEstudiante })
    pasesEstudiante.value = items
  } catch (e) {
    pasesEstudiante.value = []
    errorPasesEst.value = e?.message || 'No se pudieron cargar los pases del estudiante.'
  } finally {
    cargandoPasesEst.value = false
  }
}

// ───────────── Representante ─────────────
const representante = reactive({ cargando: false, error: '', datos: null })

const cargarRepresentante = async (idRepresentante) => {
  if (!idRepresentante) {
    representante.datos = null
    representante.error = ''
    return
  }
  representante.cargando = true
  representante.error = ''
  try {
    representante.datos = await obtenerRepresentante(idRepresentante)
  } catch (e) {
    representante.datos = null
    representante.error = e?.message || 'No se pudo cargar el representante.'
  } finally {
    representante.cargando = false
  }
}

// ───────────── Asignatura y docente derivados ─────────────
// Liceo: se buscan en el horario de la sección según fecha y hora.
// Escuela: se toma el docente titular de la sección.
//
// El mismo derivador se usa en el alta y en la edición, cada uno con su propio
// temporizador y token para descartar respuestas viejas.
const derivadoVacio = () => ({
  cargando: false,
  error: '',
  encontrado: false,
  origen: '',
  idAsignatura: null,
  idDocente: null,
  asignatura: '',
  docente: '',
  bloque: '',
  horaInicio: '',
  horaFin: '',
})

const crearDerivador = ({ getEstudiante, getFecha, getHora }) => {
  const estado = reactive(derivadoVacio())
  let temporizador = null
  let solicitud = 0

  const cancelar = () => {
    clearTimeout(temporizador)
    solicitud += 1
  }

  const limpiar = () => {
    cancelar()
    Object.assign(estado, derivadoVacio())
  }

  const resolverTitular = async (est, actual) => {
    if (!est.idSeccion) return
    try {
      const seccion = await obtenerSeccion(est.idSeccion)
      if (actual !== solicitud) return
      if (seccion.idDocenteTitular) {
        Object.assign(estado, {
          encontrado: true,
          origen: 'TITULAR',
          idAsignatura: null,
          idDocente: seccion.idDocenteTitular,
          asignatura: '',
          docente: seccion.docenteTitular,
        })
      }
    } catch (e) {
      if (actual !== solicitud) return
      estado.error = e?.message || 'No se pudo cargar la sección del estudiante.'
    } finally {
      if (actual === solicitud) estado.cargando = false
    }
  }

  const resolver = () => {
    limpiar()

    const est = getEstudiante()
    const fecha = getFecha()
    const hora = getHora()
    if (!est || !fecha || !hora) return

    const actual = solicitud
    estado.cargando = true

    if (est.nivel === 'ESCUELA') {
      resolverTitular(est, actual)
      return
    }

    if (est.nivel !== 'LICEO') {
      estado.cargando = false
      return
    }

    // Pequeña espera: mientras se escribe la hora no se consulta en cada tecla.
    temporizador = setTimeout(async () => {
      try {
        const clase = await consultarHorarioEstudiante({
          idEstudiante: est.id,
          fecha,
          hora,
        })
        if (actual !== solicitud) return
        if (clase.encontrado) {
          Object.assign(estado, {
            encontrado: true,
            origen: 'HORARIO',
            idAsignatura: clase.idAsignatura,
            idDocente: clase.idDocente,
            asignatura: clase.asignatura,
            docente: clase.docente,
            bloque: clase.bloque,
            horaInicio: clase.horaInicio,
            horaFin: clase.horaFin,
          })
        }
      } catch (e) {
        if (actual !== solicitud) return
        estado.error = e?.message || 'No se pudo consultar el horario.'
      } finally {
        if (actual === solicitud) estado.cargando = false
      }
    }, 300)
  }

  return { estado, resolver, limpiar, cancelar }
}

const derivadorAlta = crearDerivador({
  getEstudiante: () => estudiante.value,
  getFecha: () => form.fecha,
  getHora: () => form.hora,
})
const derivado = derivadorAlta.estado
const resolverAsignacion = derivadorAlta.resolver

watch([() => form.fecha, () => form.hora], () => {
  if (estudiante.value) resolverAsignacion()
})

// ───────────── Búsqueda de estudiante ─────────────
const buscar = async () => {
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
      nivel: nivelSesion.value || undefined,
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

// Búsqueda reactiva: se dispara sola 350 ms después de dejar de escribir.
// La asignación de la cédula al seleccionar un estudiante no cuenta como
// búsqueda nueva; si el usuario edita el texto, se descarta la selección previa.
watch(termino, () => {
  clearTimeout(temporizadorBusqueda)
  const texto = termino.value.trim()
  if (estudiante.value) {
    if (texto === estudiante.value.cedula) return
    estudiante.value = null
    pasesEstudiante.value = []
    errorPasesEst.value = ''
    representante.datos = null
    representante.error = ''
  }
  if (texto.length < 2) return
  temporizadorBusqueda = setTimeout(() => {
    temporizadorBusqueda = null
    buscar()
  }, 350)
})

const seleccionarEstudiante = (est) => {
  estudiante.value = est
  termino.value = est.cedula
  resultados.value = []
  errorBusqueda.value = ''
  error.value = ''
  exito.value = ''
  ahora()
  resolverAsignacion()
  cargarPasesEstudiante(est.id)
  cargarRepresentante(est.idRepresentante)
}

const nuevaBusqueda = () => {
  derivadorAlta.cancelar()
  solicitudBusqueda += 1
  termino.value = ''
  resultados.value = []
  estudiante.value = null
  pasesEstudiante.value = []
  errorPasesEst.value = ''
  representante.datos = null
  representante.error = ''
  errorBusqueda.value = ''
  error.value = ''
  exito.value = ''
  derivadorAlta.limpiar()
  reiniciarFormulario()
  nextTick(() => busquedaRef.value?.focus())
}

const reiniciarFormulario = () => {
  form.tipo = 'ENTRADA'
  form.motivo = motivosPorTipo.ENTRADA[0]
  form.autorizador = ''
  ahora()
  if (estudiante.value) resolverAsignacion()
}

// ───────────── Límites y alertas ─────────────
const pasesDelTipoMes = computed(() => {
  if (!estudiante.value) return 0
  const mes = String(form.fecha || hoyISO()).slice(0, 7)
  return pasesEstudiante.value.filter(
    (pase) => pase.tipo === form.tipo && pase.mes === mes,
  ).length
})
const requiereAutorizacion = computed(() => pasesDelTipoMes.value >= LIMITE_PASES)
const nivelAlerta = computed(() =>
  pasesDelTipoMes.value >= LIMITE_PASES
    ? 'bad'
    : pasesDelTipoMes.value === LIMITE_PASES - 1
      ? 'warn'
      : 'ok',
)
const textoTipo = computed(() => tipoLabel(form.tipo).toLowerCase())
const pasesRestantes = computed(() => Math.max(0, LIMITE_PASES - pasesDelTipoMes.value))
const tonoContador = computed(() => ({
  segmento:
    nivelAlerta.value === 'bad'
      ? 'bg-error'
      : nivelAlerta.value === 'warn'
        ? 'bg-warn'
        : 'bg-accent',
  texto:
    nivelAlerta.value === 'bad'
      ? 'text-error'
      : nivelAlerta.value === 'warn'
        ? 'text-warn'
        : 'text-ink',
}))
const contadorTexto = computed(() => {
  if (nivelAlerta.value === 'bad') return 'Requiere autorización de un directivo'
  if (pasesDelTipoMes.value === 0) return `${LIMITE_PASES} disponibles este mes`
  return `${pasesRestantes.value} ${
    pasesRestantes.value === 1 ? 'disponible' : 'disponibles'
  } sin autorización`
})

// ───────────── Registro ─────────────
const registrar = async () => {
  if (!estudiante.value) return
  error.value = ''

  if (!form.motivo) {
    error.value = 'Selecciona el motivo del pase.'
    return
  }
  if (requiereAutorizacion.value && !form.autorizador.trim()) {
    error.value = 'Este pase requiere el nombre del directivo que lo autoriza.'
    return
  }

  guardando.value = true
  try {
    await crearPase({
      idEstudiante: estudiante.value.id,
      idDocente: derivado.idDocente,
      idAsignatura: derivado.idAsignatura,
      tipo: form.tipo,
      motivo: form.motivo,
      fecha: form.fecha,
      hora: form.hora,
      autorizador: requiereAutorizacion.value ? form.autorizador.trim() : '',
    })

    exito.value = 'Pase registrado correctamente.'
    clearTimeout(temporizadorExito)
    temporizadorExito = setTimeout(() => (exito.value = ''), 5000)

    await Promise.all([
      cargarPasesEstudiante(estudiante.value.id),
      refrescarHistorial(),
    ])
    reiniciarFormulario()
  } catch (e) {
    error.value = e?.message || 'No se pudo registrar el pase.'
  } finally {
    guardando.value = false
  }
}

// ═════════════ SECCIÓN 2: Historial ═════════════
const datos = reactive({ pases: [] })
const filtroTexto = ref('')
const filtroTipo = ref('')
const filtroMotivo = ref('')
const paginaCliente = ref(1)

const pasesApi = useRecursoPaginado({
  listar: (args) =>
    listarPases({ ...args, tipo: filtroTipo.value || undefined }),
  listarTodos: (args) =>
    listarTodosPases({ ...args, tipo: filtroTipo.value || undefined }),
  getNivel: () => nivelSesion.value || '',
  asignar: (items) => {
    datos.pases = items
  },
  porDefecto: 10,
})
const api = pasesApi.estado

const busqueda = computed(() => norm(filtroTexto.value).trim())
const filtrando = computed(() => busqueda.value !== '' || filtroMotivo.value !== '')
const hayFiltrosHistorial = computed(
  () => busqueda.value !== '' || filtroMotivo.value !== '' || filtroTipo.value !== '',
)
const cargando = computed(() => api.loading || api.cargandoTodos)

const coincideTexto = (pase) => {
  const texto = norm(`${pase.estudiante} ${pase.cedula}`)
  return texto.includes(busqueda.value)
}

const filtrados = computed(() =>
  filtrando.value
    ? api.todos.filter(
        (pase) =>
          coincideTexto(pase) &&
          (!filtroMotivo.value || pase.motivo === filtroMotivo.value),
      )
    : [],
)
const buscandoTodos = computed(() => filtrando.value && !api.todosListo)

// Paginación del servidor salvo cuando hay filtros de cliente.
const totalFiltrado = computed(() =>
  filtrando.value ? filtrados.value.length : api.total,
)
const totalPaginas = computed(() =>
  Math.max(1, Math.ceil(totalFiltrado.value / api.size)),
)
const pg = computed(() =>
  Math.min(filtrando.value ? paginaCliente.value : api.page, totalPaginas.value),
)
const filasPagina = computed(() => {
  if (!filtrando.value) return datos.pases
  const inicio = (pg.value - 1) * api.size
  return filtrados.value.slice(inicio, inicio + api.size)
})
const desde = computed(() =>
  totalFiltrado.value ? (pg.value - 1) * api.size + 1 : 0,
)
const hasta = computed(() => Math.min(pg.value * api.size, totalFiltrado.value))

const irPagina = (n) => {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  if (filtrando.value) {
    paginaCliente.value = destino
    return
  }
  if (destino !== api.page) pasesApi.cargar(destino)
}

async function refrescarHistorial() {
  await pasesApi.refrescar({ conTodos: filtrando.value })
}

const limpiarFiltrosHistorial = () => {
  filtroTexto.value = ''
  filtroTipo.value = ''
  filtroMotivo.value = ''
  paginaCliente.value = 1
  nextTick(() => filtroTextoRef.value?.focus())
}

watch(filtroTexto, () => {
  paginaCliente.value = 1
  if (filtrando.value && !api.todosListo && !api.cargandoTodos) {
    pasesApi.cargarTodos()
  }
})
watch(filtroMotivo, () => {
  paginaCliente.value = 1
  if (filtrando.value && !api.todosListo && !api.cargandoTodos) {
    pasesApi.cargarTodos()
  }
})
watch(filtroTipo, () => {
  paginaCliente.value = 1
  pasesApi.reiniciar()
  pasesApi.cargar(1)
  if (filtrando.value) pasesApi.cargarTodos()
})
watch(
  () => api.size,
  () => {
    paginaCliente.value = 1
    pasesApi.cargar(1)
  },
)

// ═════════════ SECCIÓN 3: Detalle del pase ═════════════
const detalle = reactive({
  abierto: false,
  pase: null,
  cargando: false,
  error: '',
  estudiante: null,
  representante: null,
})
const estudiantesCache = new Map()
const representantesCache = new Map()

const obtenerEstudianteDetalle = async (id) => {
  if (!estudiantesCache.has(id)) estudiantesCache.set(id, await obtenerEstudiante(id))
  return estudiantesCache.get(id)
}

const obtenerRepresentanteDetalle = async (id) => {
  if (!representantesCache.has(id)) {
    representantesCache.set(id, await obtenerRepresentante(id))
  }
  return representantesCache.get(id)
}

const verPase = async (pase) => {
  Object.assign(detalle, {
    abierto: true,
    pase,
    cargando: true,
    error: '',
    estudiante: null,
    representante: null,
  })

  try {
    const est = await obtenerEstudianteDetalle(pase.idEstudiante)
    detalle.estudiante = est
    if (est.idRepresentante) {
      detalle.representante = await obtenerRepresentanteDetalle(est.idRepresentante)
    }
  } catch (e) {
    detalle.error = e?.message || 'No se pudieron cargar los datos del estudiante.'
  } finally {
    detalle.cargando = false
  }
}

const cerrarDetalle = () => {
  detalle.abierto = false
  detalle.pase = null
  archivo.error = ''
}

// ═════════════ SECCIÓN 4: Edición ═════════════
const edicion = reactive({
  abierto: false,
  cargando: false,
  guardando: false,
  error: '',
  pase: null,
  estudiante: null,
  pasesMes: [],
  form: { tipo: 'ENTRADA', motivo: 'Retardo', fecha: '', hora: '', autorizador: '' },
})

const derivadorEdicion = crearDerivador({
  getEstudiante: () => edicion.estudiante,
  getFecha: () => edicion.form.fecha,
  getHora: () => edicion.form.hora,
})
const derivadoEdicion = derivadorEdicion.estado

const motivosEdicion = computed(() => motivosPorTipo[edicion.form.tipo] ?? [])

watch(
  () => edicion.form.tipo,
  (tipo) => {
    edicion.form.motivo = motivosPorTipo[tipo]?.[0] ?? ''
    edicion.form.autorizador = ''
  },
)

watch([() => edicion.form.fecha, () => edicion.form.hora], () => {
  if (edicion.abierto && edicion.estudiante) derivadorEdicion.resolver()
})

// Conteo del mes excluyendo el propio pase: el backend usa el mismo criterio
// al validar la edición.
const pasesEdicionTipoMes = computed(() => {
  if (!edicion.pase) return 0
  const mes = String(edicion.form.fecha || '').slice(0, 7)
  return edicion.pasesMes.filter(
    (item) => item.id !== edicion.pase.id && item.tipo === edicion.form.tipo && item.mes === mes,
  ).length
})
const requiereAutorizacionEdicion = computed(
  () => pasesEdicionTipoMes.value >= LIMITE_PASES,
)

const avisarExito = (mensaje) => {
  exito.value = mensaje
  clearTimeout(temporizadorExito)
  temporizadorExito = setTimeout(() => (exito.value = ''), 5000)
}

const refrescarTrasCambio = async () => {
  const tareas = [refrescarHistorial()]
  if (estudiante.value) tareas.push(cargarPasesEstudiante(estudiante.value.id))
  await Promise.all(tareas)
}

const abrirEdicion = async (pase) => {
  if (detalle.abierto) cerrarDetalle()

  Object.assign(edicion, {
    abierto: true,
    cargando: true,
    guardando: false,
    error: '',
    pase,
    estudiante: null,
    pasesMes: [],
  })
  Object.assign(edicion.form, {
    tipo: pase.tipo,
    motivo: pase.motivo || motivosPorTipo[pase.tipo]?.[0] || '',
    fecha: pase.fechaISO,
    hora: pase.hora || horaActual(),
    autorizador: pase.autorizador || '',
  })
  derivadorEdicion.limpiar()

  try {
    const [est, { items }] = await Promise.all([
      obtenerEstudianteDetalle(pase.idEstudiante),
      listarTodosPases({ idEstudiante: pase.idEstudiante }),
    ])
    if (!edicion.abierto) return
    edicion.estudiante = est
    edicion.pasesMes = items
    derivadorEdicion.resolver()
  } catch (e) {
    edicion.error = e?.message || 'No se pudieron cargar los datos del pase.'
  } finally {
    edicion.cargando = false
  }
}

const cerrarEdicion = () => {
  derivadorEdicion.cancelar()
  Object.assign(edicion, {
    abierto: false,
    cargando: false,
    guardando: false,
    error: '',
    pase: null,
    estudiante: null,
    pasesMes: [],
  })
}

const guardarEdicion = async () => {
  if (!edicion.pase) return
  edicion.error = ''

  if (!edicion.form.motivo) {
    edicion.error = 'Selecciona el motivo del pase.'
    return
  }
  if (requiereAutorizacionEdicion.value && !edicion.form.autorizador.trim()) {
    edicion.error = 'Este pase requiere el nombre del directivo que lo autoriza.'
    return
  }

  edicion.guardando = true
  try {
    const actualizado = await actualizarPase(edicion.pase.id, {
      tipo: edicion.form.tipo,
      motivo: edicion.form.motivo,
      fecha: edicion.form.fecha,
      hora: edicion.form.hora,
      idDocente: derivadoEdicion.idDocente,
      idAsignatura: derivadoEdicion.idAsignatura,
      autorizador: requiereAutorizacionEdicion.value
        ? edicion.form.autorizador.trim()
        : '',
    })

    if (detalle.abierto && detalle.pase?.id === actualizado.id) {
      detalle.pase = actualizado
    }

    cerrarEdicion()
    await refrescarTrasCambio()
    avisarExito('Pase actualizado correctamente.')
  } catch (e) {
    edicion.error = e?.message || 'No se pudo actualizar el pase.'
  } finally {
    edicion.guardando = false
  }
}

// ═════════════ SECCIÓN 5: Baja ═════════════
const baja = reactive({ abierta: false, pase: null, error: '', eliminando: false })

const pedirBaja = (pase) => {
  Object.assign(baja, { abierta: true, pase, error: '', eliminando: false })
}

const cerrarBaja = () => {
  Object.assign(baja, { abierta: false, pase: null, error: '', eliminando: false })
}

const confirmarBaja = async () => {
  if (!baja.pase) return
  baja.error = ''
  baja.eliminando = true

  try {
    const id = baja.pase.id
    await eliminarPase(id)
    if (detalle.abierto && detalle.pase?.id === id) cerrarDetalle()
    cerrarBaja()
    await refrescarTrasCambio()
    avisarExito('Pase dado de baja correctamente.')
  } catch (e) {
    baja.error = e?.message || 'No se pudo dar de baja el pase.'
  } finally {
    baja.eliminando = false
  }
}

// ═════════════ SECCIÓN 6: Adjunto del pase ═════════════
const archivo = reactive({
  subiendo: false,
  quitando: false,
  exportandoPdf: false,
  error: '',
})

const seleccionarArchivo = async (event) => {
  const entrada = event.target
  const file = entrada.files?.[0]
  entrada.value = ''
  if (!file || !detalle.pase) return

  archivo.error = validarArchivoAdjunto(file)
  if (archivo.error) return

  archivo.subiendo = true
  try {
    const actualizado = await subirArchivoPase(detalle.pase.id, file)
    if (detalle.pase?.id === actualizado.id) detalle.pase = actualizado
    await refrescarTrasCambio()
    avisarExito('Adjunto actualizado correctamente.')
  } catch (e) {
    archivo.error = e?.message || 'No se pudo subir el adjunto.'
  } finally {
    archivo.subiendo = false
  }
}

const descargarAdjunto = async () => {
  if (!detalle.pase) return
  archivo.error = ''
  try {
    const { blob, nombre } = await descargarArchivoPase(detalle.pase.id)
    const url = URL.createObjectURL(blob)
    const enlace = document.createElement('a')
    enlace.href = url
    enlace.download = nombre || detalle.pase.archivoNombre || `pase-${detalle.pase.id}`
    document.body.appendChild(enlace)
    enlace.click()
    enlace.remove()
    URL.revokeObjectURL(url)
  } catch (e) {
    archivo.error = e?.message || 'No se pudo descargar el adjunto.'
  }
}

const descargarPdf = async () => {
  if (!detalle.pase || archivo.exportandoPdf) return
  archivo.error = ''
  archivo.exportandoPdf = true
  try {
    const { blob, nombre } = await descargarPdfPase(detalle.pase.id)
    const url = URL.createObjectURL(blob)
    const enlace = document.createElement('a')

    enlace.href = url
    enlace.download = nombre || `pase-${detalle.pase.id}.pdf`
    document.body.appendChild(enlace)
    enlace.click()
    enlace.remove()
    // Revocar de inmediato puede cancelar la descarga en algunos navegadores.
    setTimeout(() => URL.revokeObjectURL(url), 10000)
  } catch (e) {
    archivo.error = e?.message || 'No se pudo generar el PDF del pase.'
  } finally {
    archivo.exportandoPdf = false
  }
}

const quitarAdjunto = async () => {
  if (!detalle.pase) return
  archivo.error = ''
  archivo.quitando = true
  try {
    await quitarArchivoPase(detalle.pase.id)
    detalle.pase = {
      ...detalle.pase,
      archivoUrl: '',
      archivoNombre: '',
      archivoMime: '',
      archivoTamano: null,
    }
    await refrescarTrasCambio()
    avisarExito('Adjunto quitado correctamente.')
  } catch (e) {
    archivo.error = e?.message || 'No se pudo quitar el adjunto.'
  } finally {
    archivo.quitando = false
  }
}

const alPresionarTecla = (event) => {
  if (event.key !== 'Escape') return
  if (baja.abierta) cerrarBaja()
  else if (edicion.abierto) cerrarEdicion()
  else if (detalle.abierto) cerrarDetalle()
}

// ───────────── Clases reutilizables ─────────────
const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
const campo =
  'h-10 w-full rounded-ctl border border-line-field bg-surface px-3 text-[15px] text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus disabled:cursor-not-allowed disabled:opacity-50 [color-scheme:light]'
const btnPrimario = `inline-flex h-10 items-center justify-center rounded-ctl bg-accent px-4 text-[15px] font-semibold text-surface transition-colors hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-50 ${focoAnillo}`
const btnSecundario = `inline-flex h-10 items-center justify-center gap-2 rounded-ctl border border-line-field bg-surface px-4 text-[15px] font-medium text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-50 ${focoAnillo}`
const btnPeligro = `inline-flex h-10 items-center justify-center rounded-ctl bg-error px-4 text-[15px] font-semibold text-surface transition-colors hover:bg-error/90 disabled:cursor-not-allowed disabled:opacity-50 ${focoAnillo}`
const btnMini = `inline-flex h-8 items-center justify-center gap-1.5 rounded-tag border border-line-field bg-surface px-2.5 text-[13px] font-medium text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-50 ${focoAnillo}`
const btnFila = `inline-flex h-8 items-center rounded-tag px-2 text-[13px] font-medium transition-colors ${focoAnillo}`
const alertaBase = 'rounded-r-ctl border-l-[3px] px-4 py-3 text-[14px] leading-5'
const alertaError = `${alertaBase} border-error bg-error-soft text-error`
const alertaAviso = `${alertaBase} border-warn bg-warn-soft text-warn`
const alertaExito = `${alertaBase} border-ok bg-ok-soft text-ok`
const alertaInfo = `${alertaBase} border-accent bg-accent-soft text-accent`
const th =
  'sticky top-0 z-10 whitespace-nowrap border-b border-line bg-surface-head px-3 py-2.5 text-left text-[12px] font-semibold text-ink-soft'
const td = 'border-b border-line-soft px-3 py-3 text-[14px] text-ink'
const tagCls = 'inline-flex shrink-0 items-center rounded-tag px-2 py-0.5 text-[12px] font-semibold leading-4'
const tipoCls = (tipo) =>
  tipo === 'ENTRADA' ? 'bg-tag-entrada text-shell' : 'bg-tag-salida text-shell'

onMounted(() => {
  pasesApi.cargar(1)
  enfocarBuscador()
  window.addEventListener('keydown', alPresionarTecla)
})

onBeforeUnmount(() => {
  derivadorAlta.cancelar()
  derivadorEdicion.cancelar()
  clearTimeout(temporizadorExito)
  clearTimeout(temporizadorBusqueda)
  window.removeEventListener('keydown', alPresionarTecla)
})
</script>

<template>
  <div
    class="pases-planilla -m-6 min-h-[calc(100dvh-4rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <header class="flex flex-wrap items-start justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Pases
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            Registro de pases
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <span>
              <span class="font-data tabular-nums text-ink-soft">{{ api.total }}</span>
              {{ api.total === 1 ? 'pase registrado' : 'pases registrados' }}
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span>
              Límite de
              <span class="font-data tabular-nums text-ink-soft">{{ LIMITE_PASES }}</span>
              pases por tipo al mes
            </span>
          </p>
        </div>
      </header>

      <div class="mt-5 border-b border-line" role="tablist" aria-label="Secciones de pases">
        <div class="flex gap-5">
          <button
            id="pases-tab-registrar"
            type="button"
            role="tab"
            aria-controls="pases-panel-registrar"
            :aria-selected="tabActiva === 'registrar'"
            :tabindex="tabActiva === 'registrar' ? 0 : -1"
            class="-mb-px inline-flex h-11 items-center border-b-2 text-[14px] font-medium transition-colors"
            :class="[
              focoAnillo,
              tabActiva === 'registrar'
                ? 'border-accent text-accent'
                : 'border-transparent text-ink-muted hover:text-ink',
            ]"
            @click="cambiarTab('registrar')"
            @keydown="navegarTabs"
          >
            Registrar
          </button>
          <button
            id="pases-tab-historial"
            type="button"
            role="tab"
            aria-controls="pases-panel-historial"
            :aria-selected="tabActiva === 'historial'"
            :tabindex="tabActiva === 'historial' ? 0 : -1"
            class="-mb-px inline-flex h-11 items-center gap-2 border-b-2 text-[14px] font-medium transition-colors"
            :class="[
              focoAnillo,
              tabActiva === 'historial'
                ? 'border-accent text-accent'
                : 'border-transparent text-ink-muted hover:text-ink',
            ]"
            @click="cambiarTab('historial')"
            @keydown="navegarTabs"
          >
            Historial
            <span class="font-data text-[12px] tabular-nums text-ink-muted">{{ api.total }}</span>
          </button>
        </div>
      </div>

      <!-- ═══════════ Pestaña Registrar ═══════════ -->
      <section
        v-if="tabActiva === 'registrar'"
        id="pases-panel-registrar"
        role="tabpanel"
        aria-labelledby="pases-tab-registrar"
        class="mt-6"
      >
        <!-- Buscador protagonista -->
        <div class="relative z-20 rounded-ctl border border-line bg-surface p-4 md:p-5">
          <form @submit.prevent="buscar">
            <label
              for="pases-busqueda"
              class="block text-[12px] font-semibold text-ink-soft"
            >
              Estudiante
            </label>
            <div class="mt-1.5 flex flex-col gap-2 lg:flex-row lg:items-center">
              <div class="relative min-w-0 flex-1">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="pases-busqueda"
                  ref="busquedaRef"
                  v-model="termino"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  placeholder="Cédula, nombre o apellido"
                  class="h-12 w-full rounded-ctl border border-line-field bg-surface pl-11 pr-3 text-[16px] text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus [&::-webkit-search-cancel-button]:appearance-none"
                  :aria-describedby="estudiante ? undefined : 'pases-ayuda'"
                />
                <ul
                  v-if="resultados.length"
                  class="absolute left-0 right-0 top-full z-30 mt-2 max-h-[19rem] divide-y divide-line-soft overflow-y-auto rounded-ctl border border-line bg-surface shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
                >
                  <li v-for="r in resultados" :key="r.id">
                    <button
                      type="button"
                      class="flex min-h-11 w-full items-center justify-between gap-3 px-3 py-2.5 text-left transition-colors hover:bg-surface-inset focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent-focus"
                      @click="seleccionarEstudiante(r)"
                    >
                      <span class="min-w-0">
                        <span class="block truncate text-[14px] font-medium text-ink">
                          {{ nomEst(r) }}
                        </span>
                        <span class="mt-0.5 block truncate text-[12px] text-ink-muted">
                          <span class="font-data tabular-nums">{{ fmtCedula(r.cedula) }}</span>
                          · {{ gradoSeccion(r) }} · {{ etiquetaNivel(r.nivel) }}
                        </span>
                      </span>
                      <span class="shrink-0 text-[12px] font-semibold text-accent">Seleccionar</span>
                    </button>
                  </li>
                </ul>
              </div>

              <div class="flex shrink-0 gap-2">
                <button type="submit" :class="btnSecundario" class="!h-12" :disabled="buscando">
                  {{ buscando ? 'Buscando…' : 'Buscar' }}
                </button>
                <button
                  v-if="estudiante || termino"
                  type="button"
                  :class="btnSecundario"
                  class="!h-12"
                  @click="nuevaBusqueda"
                >
                  {{ estudiante ? 'Cambiar' : 'Limpiar' }}
                </button>
              </div>
            </div>
          </form>

          <p v-if="!estudiante" id="pases-ayuda" class="mt-2 text-[13px] leading-5 text-ink-muted">
            Busca por cédula, nombre o apellido. Al seleccionar verás la ficha del estudiante y
            sus pases del mes.
          </p>
          <p v-if="errorBusqueda" role="alert" :class="[alertaError, 'mt-3']">
            {{ errorBusqueda }}
          </p>
        </div>

        <!-- Ficha del estudiante -->
        <div v-if="estudiante" class="mt-6 rounded-ctl border border-line bg-surface">
          <div
            class="grid grid-cols-1 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)]"
          >
            <div class="min-w-0 p-4 md:p-5">
              <p class="text-[12px] font-semibold text-ink-muted">Estudiante</p>
              <p class="mt-1 text-[16px] font-semibold leading-6 text-ink">
                {{ nomEst(estudiante) }}
              </p>
              <p class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-soft">
                <span class="font-data tabular-nums">{{ fmtCedula(estudiante.cedula) }}</span>
                <span class="text-line" aria-hidden="true">·</span>
                <span>{{ gradoSeccion(estudiante) }}</span>
                <span class="text-line" aria-hidden="true">·</span>
                <span>{{ etiquetaNivel(estudiante.nivel) }}</span>
              </p>
            </div>

            <div class="min-w-0 border-t border-line-soft p-4 md:border-l md:border-t-0 md:p-5">
              <p class="text-[12px] font-semibold text-ink-muted">Representante</p>
              <p
                v-if="representante.cargando"
                class="mt-1 text-[13px] text-ink-muted"
                role="status"
              >
                Cargando representante…
              </p>
              <p v-else-if="representante.error" class="mt-1 text-[13px] text-error">
                {{ representante.error }}
              </p>
              <template v-else-if="representante.datos">
                <p class="mt-1 truncate text-[15px] font-medium text-ink">
                  {{ nomPersona(representante.datos) }}
                </p>
                <p class="mt-0.5 flex items-baseline gap-2 text-[13px] text-ink-soft">
                  <span>Teléfono</span>
                  <span class="font-data tabular-nums text-ink">
                    {{ representante.datos.telefono || '—' }}
                  </span>
                </p>
              </template>
              <p v-else class="mt-1 text-[13px] text-ink-muted">
                {{
                  estudiante.idRepresentante
                    ? 'No se pudo cargar el representante.'
                    : 'Sin representante registrado.'
                }}
              </p>
            </div>

            <div class="min-w-0 border-t border-line-soft p-4 md:border-l md:border-t-0 md:p-5">
              <p class="text-[12px] font-semibold text-ink-muted">
                Pases de {{ textoTipo }} este mes
              </p>
              <p
                class="mt-1 font-data text-2xl font-semibold leading-[1.1] tabular-nums"
                :class="tonoContador.texto"
              >
                {{ pasesDelTipoMes }}
                <span class="text-[14px] font-normal text-ink-muted">de {{ LIMITE_PASES }}</span>
              </p>
              <div class="mt-2 flex max-w-[160px] gap-1" aria-hidden="true">
                <span
                  v-for="n in LIMITE_PASES"
                  :key="n"
                  class="h-2 flex-1"
                  :class="n <= pasesDelTipoMes ? tonoContador.segmento : 'bg-line-soft'"
                ></span>
              </div>
              <p
                class="mt-2 text-[12px] leading-4"
                :class="tonoContador.texto"
                role="status"
                aria-live="polite"
              >
                {{ contadorTexto }}
              </p>
            </div>
          </div>
        </div>

        <div v-if="estudiante" class="mt-6 grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
          <!-- Formulario compacto -->
          <section
            class="rounded-ctl border border-line bg-surface lg:col-span-7"
            aria-labelledby="pases-form-titulo"
          >
            <header class="border-b border-line-soft px-4 py-3 md:px-5">
              <h2 id="pases-form-titulo" class="text-base font-semibold text-ink">
                Datos del pase
              </h2>
            </header>

            <form class="p-4 md:p-5" @submit.prevent="registrar">
              <fieldset :disabled="guardando" class="flex flex-col gap-4 disabled:opacity-60">
                <legend class="sr-only">Datos del pase</legend>

                <fieldset>
                  <legend class="text-[12px] font-semibold text-ink-soft">Tipo y motivo</legend>
                  <div class="mt-1.5 flex flex-wrap items-center gap-x-5 gap-y-3">
                    <div class="flex flex-wrap gap-2" role="group" aria-label="Tipo de pase">
                      <button
                        v-for="t in TIPOS"
                        :key="t"
                        type="button"
                        class="inline-flex h-10 min-w-[6rem] items-center justify-center rounded-ctl border px-3 text-[14px] font-medium transition-colors"
                        :class="[
                          focoAnillo,
                          form.tipo === t
                            ? 'border-accent bg-accent-soft text-accent'
                            : 'border-line-field bg-surface text-ink-soft hover:bg-surface-inset',
                        ]"
                        :aria-pressed="form.tipo === t"
                        @click="form.tipo = t"
                      >
                        {{ tipoLabel(t) }}
                      </button>
                    </div>

                    <div
                      class="flex flex-wrap items-center gap-x-4 gap-y-2 sm:border-l sm:border-line sm:pl-5"
                    >
                      <label
                        v-for="mo in motivosDelTipo"
                        :key="mo"
                        class="inline-flex cursor-pointer items-center gap-2 text-[14px] text-ink-soft"
                      >
                        <input
                          type="radio"
                          name="pases-motivo"
                          :value="mo"
                          v-model="form.motivo"
                          class="h-4 w-4 accent-[#2c4a7a]"
                          required
                        />
                        <span>{{ mo }}</span>
                      </label>
                    </div>
                  </div>
                </fieldset>

                <div class="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label for="pases-fecha" class="block text-[12px] font-semibold text-ink-soft">
                      Fecha
                    </label>
                    <input
                      v-model="form.fecha"
                      id="pases-fecha"
                      type="date"
                      required
                      :class="campo"
                      class="mt-1.5"
                    />
                  </div>
                  <div>
                    <label for="pases-hora" class="block text-[12px] font-semibold text-ink-soft">
                      Hora
                    </label>
                    <input
                      v-model="form.hora"
                      id="pases-hora"
                      type="time"
                      required
                      :class="campo"
                      class="mt-1.5"
                    />
                  </div>
                </div>

                <!-- Asignatura y docente se derivan del horario o del titular de
                     la sección; no se editan a mano. -->
                <div>
                  <span class="text-[12px] font-semibold text-ink-soft">
                    Asignatura y docente
                    <span class="font-normal text-ink-muted">(automático)</span>
                  </span>
                  <div
                    class="mt-1.5 min-h-[3.5rem] rounded-ctl bg-surface-inset px-3 py-2.5 text-[14px]"
                    aria-live="polite"
                  >
                    <p v-if="derivado.cargando" class="text-ink-muted">Consultando el horario…</p>
                    <template v-else-if="derivado.encontrado && derivado.origen === 'HORARIO'">
                      <p class="font-medium text-ink">
                        {{ derivado.asignatura || 'Asignatura sin nombre' }}
                      </p>
                      <p class="text-[13px] text-ink-soft">
                        {{ derivado.docente || 'Docente sin nombre' }}
                        <span v-if="derivado.bloque"> · {{ derivado.bloque }}</span>
                        <span v-if="derivado.horaInicio && derivado.horaFin">
                          ({{ derivado.horaInicio }}–{{ derivado.horaFin }})
                        </span>
                      </p>
                    </template>
                    <template v-else-if="derivado.encontrado && derivado.origen === 'TITULAR'">
                      <p class="font-medium text-ink">{{ derivado.docente || 'Docente sin nombre' }}</p>
                      <p class="text-[13px] text-ink-soft">Docente titular de la sección · Escuela</p>
                    </template>
                    <template v-else-if="derivado.error">
                      <p class="font-semibold text-error">{{ derivado.error }}</p>
                      <p class="mt-0.5 text-[13px] text-ink-soft">
                        El pase se puede registrar sin asignatura ni docente.
                      </p>
                      <button
                        type="button"
                        class="mt-1 text-[13px] font-semibold text-accent underline-offset-2 hover:underline"
                        @click="resolverAsignacion"
                      >
                        Reintentar
                      </button>
                    </template>
                    <p v-else-if="estudiante.nivel === 'ESCUELA'" class="text-[13px] text-ink-soft">
                      La sección no tiene docente titular; el pase se registrará sin docente.
                    </p>
                    <p v-else class="text-[13px] text-ink-soft">
                      Sin clase registrada para ese día y hora; el pase se registrará sin
                      asignatura ni docente.
                    </p>
                  </div>
                </div>
              </fieldset>

              <!-- Advertencia y acción, pegadas al botón de registrar -->
              <div class="mt-4 border-t border-line-soft pt-4">
                <div v-if="requiereAutorizacion" class="mb-3">
                  <label
                    for="pases-autorizador"
                    class="block text-[12px] font-semibold text-ink-soft"
                  >
                    Autorizado por el directivo
                  </label>
                  <input
                    v-model="form.autorizador"
                    id="pases-autorizador"
                    placeholder="Nombre del directivo"
                    required
                    :disabled="guardando"
                    :class="campo"
                    class="mt-1.5"
                  />
                </div>

                <div v-if="requiereAutorizacion" :class="alertaAviso" role="status">
                  Lleva
                  <span class="font-data tabular-nums">{{ pasesDelTipoMes }}</span>
                  pases de {{ textoTipo }} este mes. Este pase necesita el nombre del directivo
                  que lo autoriza.
                </div>
                <div v-else-if="nivelAlerta === 'warn'" :class="alertaAviso" role="status">
                  Advertencia: lleva
                  <span class="font-data tabular-nums">{{ pasesDelTipoMes }}</span>
                  pases de {{ textoTipo }} este mes. Al registrar este serán
                  <span class="font-data tabular-nums">{{ LIMITE_PASES }}</span
                  >; el próximo necesitará autorización de un directivo.
                </div>
                <div v-else-if="pasesDelTipoMes === 1" :class="alertaInfo" role="status">
                  Este será el segundo pase de {{ textoTipo }} del mes. Después quedará
                  <span class="font-data tabular-nums">1</span>
                  de los {{ LIMITE_PASES }} permitidos.
                </div>

                <p v-if="error" role="alert" :class="[alertaError, 'mt-3']">{{ error }}</p>
                <p v-if="exito" role="status" :class="[alertaExito, 'mt-3']">{{ exito }}</p>

                <div class="mt-4 flex justify-end">
                  <button
                    type="submit"
                    :class="btnPrimario"
                    class="w-full sm:w-auto"
                    :disabled="guardando"
                  >
                    {{ guardando ? 'Registrando…' : 'Registrar pase' }}
                  </button>
                </div>
              </div>
            </form>
          </section>

          <!-- Pases del estudiante, como lista cronológica -->
          <section
            class="rounded-ctl border border-line bg-surface lg:col-span-5"
            aria-labelledby="pases-lista-titulo"
          >
            <header class="flex items-center justify-between gap-3 border-b border-line-soft px-4 py-3">
              <h2 id="pases-lista-titulo" class="text-base font-semibold text-ink">
                Pases del estudiante
              </h2>
              <span class="font-data text-[12px] tabular-nums text-ink-muted">
                {{ pasesEstudiante.length }}
              </span>
            </header>

            <div v-if="cargandoPasesEst" class="space-y-3 px-4 py-4" aria-hidden="true">
              <div v-for="n in 4" :key="n" class="flex items-center gap-3">
                <div class="h-3 w-16 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="h-3 flex-1 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="h-3 w-10 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errorPasesEst" class="px-4 py-5">
              <p :class="alertaError">{{ errorPasesEst }}</p>
              <button
                type="button"
                class="mt-2 text-[13px] font-semibold text-accent underline-offset-2 hover:underline"
                @click="cargarPasesEstudiante(estudiante.id)"
              >
                Reintentar
              </button>
            </div>

            <ol
              v-else-if="pasesEstudiante.length"
              class="max-h-[430px] overflow-y-auto [&>li:last-child]:border-b-0"
            >
              <li
                v-for="p in pasesEstudiante"
                :key="p.id"
                class="flex flex-col gap-2 border-b border-line-soft px-4 py-3"
              >
                <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <div class="flex w-[8.5rem] shrink-0 items-baseline gap-2">
                    <span class="font-data text-[12px] tabular-nums text-ink">
                      {{ fmtFecha(p.fechaISO) }}
                    </span>
                    <span class="font-data text-[11px] tabular-nums text-ink-muted">
                      {{ p.hora || '—' }}
                    </span>
                  </div>

                  <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1">
                    <span :class="[tagCls, tipoCls(p.tipo)]">{{ tipoLabel(p.tipo) }}</span>
                    <span class="min-w-0 text-[13px] leading-5 text-ink-soft">
                      {{ p.motivo || '—' }}
                    </span>
                  </div>
                </div>

                <div class="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    :class="[btnFila, 'text-accent hover:bg-accent-soft']"
                    :aria-label="'Ver el pase del ' + fmtFecha(p.fechaISO)"
                    @click="verPase(p)"
                  >
                    Ver
                  </button>
                  <button
                    type="button"
                    :class="[btnFila, 'text-ink-soft hover:bg-surface-inset']"
                    :aria-label="'Editar el pase del ' + fmtFecha(p.fechaISO)"
                    @click="abrirEdicion(p)"
                  >
                    Editar
                  </button>
                  <button
                    type="button"
                    :class="[btnFila, 'text-error hover:bg-error-soft']"
                    :aria-label="'Eliminar el pase del ' + fmtFecha(p.fechaISO)"
                    @click="pedirBaja(p)"
                  >
                    Eliminar
                  </button>
                </div>
              </li>
            </ol>

            <p v-else class="px-4 py-12 text-center text-[13px] leading-5 text-ink-muted">
              Este estudiante aún no tiene pases registrados.
            </p>
          </section>
        </div>
      </section>

      <!-- ═══════════ Pestaña Historial ═══════════ -->
      <section
        v-else
        id="pases-panel-historial"
        role="tabpanel"
        aria-labelledby="pases-tab-historial"
        class="mt-6"
      >
        <div class="rounded-ctl border border-line bg-surface">
          <header
            class="flex flex-wrap items-start justify-between gap-3 border-b border-line-soft px-4 py-3 md:px-5"
          >
            <div>
              <h2 class="text-base font-semibold text-ink">Historial de pases</h2>
              <p class="mt-0.5 text-[13px] text-ink-muted">
                Consulta por estudiante, tipo o motivo.
              </p>
            </div>
            <button
              type="button"
              :class="btnSecundario"
              :disabled="api.loading"
              @click="refrescarHistorial"
            >
              <ArrowPathIcon
                class="h-[18px] w-[18px]"
                :class="{ 'animate-spin motion-reduce:animate-none': api.loading }"
                aria-hidden="true"
              />
              {{ api.loading ? 'Actualizando…' : 'Actualizar' }}
            </button>
          </header>

          <p v-if="exito" role="status" :class="[alertaExito, 'mx-4 mt-4 md:mx-5']">
            {{ exito }}
          </p>

          <div
            class="grid grid-cols-1 gap-3 border-b border-line-soft p-4 sm:grid-cols-2 md:p-5 xl:grid-cols-[minmax(240px,1fr)_180px_220px_auto] xl:items-end"
          >
            <div class="min-w-0">
              <label
                for="pases-filtro-texto"
                class="block text-[12px] font-semibold text-ink-soft"
              >
                Estudiante
              </label>
              <div class="relative mt-1.5">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="pases-filtro-texto"
                  ref="filtroTextoRef"
                  v-model="filtroTexto"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  placeholder="Nombre o cédula"
                  :class="campo"
                  class="pl-9 [&::-webkit-search-cancel-button]:appearance-none"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label for="pases-filtro-tipo" class="block text-[12px] font-semibold text-ink-soft">
                Tipo
              </label>
              <div class="relative mt-1.5">
                <select
                  id="pases-filtro-tipo"
                  v-model="filtroTipo"
                  :class="campo"
                  class="appearance-none pr-9"
                >
                  <option value="">Todos los tipos</option>
                  <option v-for="t in TIPOS" :key="t" :value="t">{{ tipoLabel(t) }}</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label for="pases-filtro-motivo" class="block text-[12px] font-semibold text-ink-soft">
                Motivo
              </label>
              <div class="relative mt-1.5">
                <select
                  id="pases-filtro-motivo"
                  v-model="filtroMotivo"
                  :class="campo"
                  class="appearance-none pr-9"
                >
                  <option value="">Todos los motivos</option>
                  <option v-for="mo in motivosTodos" :key="mo" :value="mo">{{ mo }}</option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div v-if="hayFiltrosHistorial" class="flex xl:justify-end">
              <button
                type="button"
                :class="btnSecundario"
                class="w-full sm:w-auto"
                @click="limpiarFiltrosHistorial"
              >
                Limpiar filtros
              </button>
            </div>
          </div>

          <div
            class="flex flex-wrap items-center justify-between gap-2 border-b border-line-soft bg-surface-inset px-4 py-2 md:px-5"
          >
            <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
              <span v-if="cargando && datos.pases.length" class="font-medium text-ink">
                Actualizando…
              </span>
              <span v-else-if="cargando" class="font-medium text-ink">Cargando pases…</span>
              <span v-else-if="totalFiltrado">
                Mostrando
                <span class="font-data tabular-nums text-ink-soft">{{ desde }}–{{ hasta }}</span>
                de
                <span class="font-data tabular-nums text-ink-soft">{{ totalFiltrado }}</span>
              </span>
              <span v-else>Sin registros</span>
            </p>

            <label class="flex items-center gap-2 text-[12px] text-ink-muted">
              Filas por página
              <span class="relative inline-flex">
                <select
                  v-model.number="api.size"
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

          <div v-if="api.error && datos.pases.length" class="p-4">
            <p :class="alertaError">
              <span class="font-semibold">Error de consulta.</span> {{ api.error }}
            </p>
          </div>

          <p class="border-b border-line-soft px-4 py-1.5 text-[11px] text-ink-muted md:px-5 xl:hidden">
            Desliza horizontalmente para ver todas las columnas.
          </p>

          <div class="overflow-x-auto" :aria-busy="cargando">
            <table class="w-full min-w-[920px] border-collapse text-left">
              <caption class="sr-only">
                Pases registrados. Columnas: fecha, hora, estudiante, motivo, docente, tipo y
                acciones.
              </caption>
              <thead>
                <tr>
                  <th scope="col" :class="th">Fecha</th>
                  <th scope="col" :class="th">Hora</th>
                  <th scope="col" :class="th">Estudiante</th>
                  <th scope="col" :class="th">Motivo</th>
                  <th scope="col" :class="th">Docente</th>
                  <th scope="col" :class="th">Tipo</th>
                  <th scope="col" :class="[th, 'text-right']">Acciones</th>
                </tr>
              </thead>

              <tbody v-if="cargando && !datos.pases.length" aria-hidden="true">
                <tr v-for="fila in 7" :key="fila" class="border-b border-line-soft">
                  <td v-for="col in 7" :key="col" class="px-3 py-[15px]">
                    <div
                      class="h-3 w-3/4 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"
                    ></div>
                  </td>
                </tr>
              </tbody>

              <tbody v-else class="[&>tr:last-child>td]:border-b-0">
                <tr
                  v-for="p in filasPagina"
                  :key="p.id"
                  class="transition-colors hover:bg-surface-inset"
                >
                  <td :class="td" class="whitespace-nowrap">
                    <span class="font-data text-[12px] tabular-nums">{{ fmtFecha(p.fechaISO) }}</span>
                  </td>
                  <td :class="td" class="whitespace-nowrap">
                    <span class="font-data text-[12px] tabular-nums text-ink-soft">
                      {{ p.hora || '—' }}
                    </span>
                  </td>
                  <td :class="td">
                    <span class="block max-w-[240px] truncate font-medium" :title="p.estudiante">
                      {{ p.estudiante || '—' }}
                    </span>
                  </td>
                  <td :class="td">
                    <span class="block max-w-[220px] truncate" :title="p.motivo">
                      {{ p.motivo || '—' }}
                    </span>
                  </td>
                  <td :class="td">
                    <span class="block max-w-[200px] truncate text-ink-soft" :title="p.docente">
                      {{ p.docente || '—' }}
                    </span>
                  </td>
                  <td :class="td">
                    <span :class="[tagCls, tipoCls(p.tipo)]">{{ tipoLabel(p.tipo) }}</span>
                  </td>
                  <td :class="[td, 'text-right']">
                    <div class="flex justify-end gap-1">
                      <button
                        type="button"
                        :class="[btnFila, 'text-accent hover:bg-accent-soft']"
                        :aria-label="'Ver el pase del ' + fmtFecha(p.fechaISO)"
                        @click="verPase(p)"
                      >
                        Ver
                      </button>
                      <button
                        type="button"
                        :class="[btnFila, 'text-ink-soft hover:bg-surface-inset']"
                        :aria-label="'Editar el pase del ' + fmtFecha(p.fechaISO)"
                        @click="abrirEdicion(p)"
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        :class="[btnFila, 'text-error hover:bg-error-soft']"
                        :aria-label="'Eliminar el pase del ' + fmtFecha(p.fechaISO)"
                        @click="pedirBaja(p)"
                      >
                        Eliminar
                      </button>
                    </div>
                  </td>
                </tr>

                <tr v-if="!filasPagina.length">
                  <td colspan="7" class="px-4 py-14">
                    <div class="mx-auto max-w-[480px] text-center">
                      <template v-if="buscandoTodos">
                        <p class="text-[15px] font-semibold text-ink">Cargando la lista…</p>
                        <p class="mt-1 text-[13px] leading-5 text-ink-muted">
                          Preparando los pases para aplicar el filtro.
                        </p>
                      </template>
                      <template v-else-if="api.error">
                        <p class="text-[15px] font-semibold text-ink">
                          No se pudo cargar el historial
                        </p>
                        <p class="mt-1 text-[13px] leading-5 text-ink-muted">{{ api.error }}</p>
                        <button
                          type="button"
                          :class="btnSecundario"
                          class="mt-4"
                          @click="refrescarHistorial"
                        >
                          Reintentar
                        </button>
                      </template>
                      <template v-else-if="hayFiltrosHistorial">
                        <p class="text-[15px] font-semibold text-ink">
                          No hay pases con estos filtros
                        </p>
                        <p class="mt-1 text-[13px] leading-5 text-ink-muted">
                          Prueba con otro estudiante, tipo o motivo.
                        </p>
                        <button
                          type="button"
                          :class="btnSecundario"
                          class="mt-4"
                          @click="limpiarFiltrosHistorial"
                        >
                          Limpiar filtros
                        </button>
                      </template>
                      <template v-else>
                        <p class="text-[15px] font-semibold text-ink">
                          Todavía no hay pases registrados
                        </p>
                        <p class="mt-1 text-[13px] leading-5 text-ink-muted">
                          Los pases que se registren aparecerán aquí.
                        </p>
                      </template>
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
              Página {{ pg }} de {{ totalPaginas }}
            </p>

            <div class="flex items-center gap-2">
              <button
                type="button"
                :class="btnSecundario"
                :disabled="pg === 1 || api.loading"
                @click="irPagina(pg - 1)"
              >
                <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
                <span class="hidden sm:inline">Anterior</span>
                <span class="sr-only sm:hidden">Página anterior</span>
              </button>
              <button
                type="button"
                :class="btnSecundario"
                :disabled="pg === totalPaginas || api.loading"
                @click="irPagina(pg + 1)"
              >
                <span class="hidden sm:inline">Siguiente</span>
                <span class="sr-only sm:hidden">Página siguiente</span>
                <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </footer>
        </div>
      </section>
    </div>

    <!-- ═══════════ MODAL: Detalle completo del pase ═══════════ -->
    <div
      v-if="detalle.abierto && detalle.pase"
      class="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(27,42,47,0.5)] p-4"
      @click.self="cerrarDetalle"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="detalle-pase-titulo"
        class="flex max-h-[90dvh] w-full max-w-2xl flex-col overflow-hidden rounded-modal border border-line bg-surface shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
      >
        <header class="flex shrink-0 items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div class="min-w-0">
            <p class="text-[12px] font-semibold text-ink-muted">Detalle del pase</p>
            <h2
              id="detalle-pase-titulo"
              class="mt-0.5 text-lg font-semibold leading-tight text-ink"
            >
              Pase <span class="font-data tabular-nums">#{{ detalle.pase.id }}</span>
            </h2>
            <div class="mt-2 flex flex-wrap items-center gap-2">
              <span :class="[tagCls, tipoCls(detalle.pase.tipo)]">
                {{ tipoLabel(detalle.pase.tipo) }}
              </span>
              <span class="font-data text-[13px] tabular-nums text-ink-soft">
                {{ fmtFecha(detalle.pase.fechaISO) }} · {{ detalle.pase.hora || '—' }}
              </span>
            </div>
          </div>
          <button
            type="button"
            class="grid h-8 w-8 flex-none place-items-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
            :class="focoAnillo"
            aria-label="Cerrar detalle del pase"
            @click="cerrarDetalle"
          >
            <XMarkIcon class="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
        </header>

        <div class="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          <p v-if="detalle.cargando" :class="[alertaInfo, 'mb-4']" role="status">
            Cargando datos del estudiante…
          </p>
          <p v-if="detalle.error" role="alert" :class="[alertaError, 'mb-4']">
            {{ detalle.error }}
          </p>

          <section aria-labelledby="detalle-estudiante">
            <h3 id="detalle-estudiante" class="text-[12px] font-semibold text-ink-muted">
              Estudiante
            </h3>
            <dl class="mt-2 grid gap-x-6 gap-y-3 text-[14px] sm:grid-cols-3">
              <div class="sm:col-span-2">
                <dt class="text-[12px] font-semibold text-ink-muted">Nombre y apellido</dt>
                <dd class="mt-0.5 font-medium text-ink">
                  {{ detalle.estudiante ? nomEst(detalle.estudiante) : detalle.pase.estudiante || '—' }}
                </dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Cédula</dt>
                <dd class="mt-0.5 font-data tabular-nums text-ink">
                  {{ fmtCedula(detalle.estudiante?.cedula || detalle.pase.cedula) }}
                </dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Nivel</dt>
                <dd class="mt-0.5 text-ink">
                  {{ etiquetaNivel(detalle.estudiante?.nivel || detalle.pase.nivel) }}
                </dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Grado y sección</dt>
                <dd class="mt-0.5 text-ink">
                  {{ detalle.estudiante ? gradoSeccion(detalle.estudiante) : '—' }}
                </dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Período lectivo</dt>
                <dd class="mt-0.5 font-data tabular-nums text-ink">
                  {{ detalle.estudiante?.periodoLectivo || detalle.pase.periodoLectivo || '—' }}
                </dd>
              </div>
            </dl>
          </section>

          <section class="mt-4 border-t border-line-soft pt-4" aria-labelledby="detalle-datos">
            <h3 id="detalle-datos" class="text-[12px] font-semibold text-ink-muted">
              Datos del pase
            </h3>
            <dl class="mt-2 grid gap-x-6 gap-y-3 text-[14px] sm:grid-cols-2">
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Motivo</dt>
                <dd class="mt-0.5 font-medium text-ink">{{ detalle.pase.motivo }}</dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Docente</dt>
                <dd class="mt-0.5 text-ink">{{ detalle.pase.docente || '—' }}</dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Asignatura</dt>
                <dd class="mt-0.5 text-ink">{{ detalle.pase.asignatura || 'No aplica' }}</dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Autorizado por</dt>
                <dd class="mt-0.5 text-ink">{{ detalle.pase.autorizador || 'No aplica' }}</dd>
              </div>
              <div>
                <dt class="text-[12px] font-semibold text-ink-muted">Registrado por</dt>
                <dd class="mt-0.5 text-ink">{{ detalle.pase.usuario || '—' }}</dd>
              </div>
              <div class="sm:col-span-2">
                <dt class="text-[12px] font-semibold text-ink-muted">Adjunto</dt>
                <dd class="mt-0.5 flex flex-col gap-2">
                  <span v-if="detalle.pase.archivoNombre" class="text-ink">
                    {{ detalle.pase.archivoNombre }}
                    <span class="font-data text-[12px] tabular-nums text-ink-muted">
                      · {{ fmtTamano(detalle.pase.archivoTamano) }}
                    </span>
                  </span>
                  <span v-else class="text-ink-muted">Sin adjunto</span>

                  <p v-if="archivo.error" role="alert" :class="alertaError">
                    {{ archivo.error }}
                  </p>

                  <div class="flex flex-wrap gap-2">
                    <button
                      v-if="detalle.pase.archivoNombre"
                      type="button"
                      :class="btnMini"
                      @click="descargarAdjunto"
                    >
                      Descargar
                    </button>
                    <label
                      v-else
                      :class="[btnMini, 'cursor-pointer']"
                      :aria-disabled="archivo.subiendo"
                    >
                      <input
                        type="file"
                        class="sr-only"
                        :accept="ACEPTAR_ARCHIVOS"
                        :disabled="archivo.subiendo"
                        @change="seleccionarArchivo"
                      />
                      {{ archivo.subiendo ? 'Subiendo…' : 'Adjuntar archivo' }}
                    </label>
                    <button
                      v-if="detalle.pase.archivoNombre"
                      type="button"
                      :class="[btnMini, 'border-error text-error hover:bg-error-soft']"
                      :disabled="archivo.quitando"
                      @click="quitarAdjunto"
                    >
                      {{ archivo.quitando ? 'Quitando…' : 'Quitar' }}
                    </button>
                  </div>
                </dd>
              </div>
            </dl>
          </section>

          <section class="mt-4 border-t border-line-soft pt-4" aria-labelledby="detalle-representante">
            <h3 id="detalle-representante" class="text-[12px] font-semibold text-ink-muted">
              Representante
            </h3>
            <template v-if="detalle.representante">
              <dl class="mt-2 grid gap-x-6 gap-y-3 text-[14px] sm:grid-cols-2">
                <div>
                  <dt class="text-[12px] font-semibold text-ink-muted">Nombre</dt>
                  <dd class="mt-0.5 font-medium text-ink">
                    {{ nomPersona(detalle.representante) }}
                  </dd>
                </div>
                <div>
                  <dt class="text-[12px] font-semibold text-ink-muted">Teléfono</dt>
                  <dd class="mt-0.5 font-data tabular-nums text-ink">
                    {{ detalle.representante.telefono || '—' }}
                  </dd>
                </div>
              </dl>
            </template>
            <p v-else class="mt-2 text-[13px] text-ink-muted">
              {{
                detalle.cargando
                  ? 'Cargando representante…'
                  : 'El estudiante no tiene un representante registrado.'
              }}
            </p>
          </section>
        </div>

        <footer
          class="flex shrink-0 flex-wrap justify-end gap-2 border-t border-line px-5 py-3"
        >
          <button
            type="button"
            :class="btnSecundario"
            :disabled="archivo.exportandoPdf"
            @click="descargarPdf"
          >
            {{ archivo.exportandoPdf ? 'Generando…' : 'Exportar PDF' }}
          </button>
          <button type="button" :class="btnPrimario" @click="cerrarDetalle">Cerrar</button>
        </footer>
      </div>
    </div>

    <!-- ═══════════ MODAL: Editar pase ═══════════ -->
    <div
      v-if="edicion.abierto && edicion.pase"
      class="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(27,42,47,0.5)] p-4"
      @click.self="cerrarEdicion"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="editar-pase-titulo"
        class="flex max-h-[90dvh] w-full max-w-2xl flex-col overflow-hidden rounded-modal border border-line bg-surface shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
      >
        <header class="flex shrink-0 items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div class="min-w-0">
            <p class="text-[12px] font-semibold text-ink-muted">Editar pase</p>
            <h2
              id="editar-pase-titulo"
              class="mt-0.5 text-lg font-semibold leading-tight text-ink"
            >
              Pase <span class="font-data tabular-nums">#{{ edicion.pase.id }}</span>
            </h2>
            <p v-if="edicion.estudiante" class="mt-1 text-[13px] text-ink-soft">
              {{ nomEst(edicion.estudiante) }} ·
              <span class="font-data tabular-nums">{{ fmtCedula(edicion.estudiante.cedula) }}</span>
              · {{ gradoSeccion(edicion.estudiante) }}
            </p>
          </div>
          <button
            type="button"
            class="grid h-8 w-8 flex-none place-items-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
            :class="focoAnillo"
            aria-label="Cerrar edición del pase"
            @click="cerrarEdicion"
          >
            <XMarkIcon class="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
        </header>

        <form class="flex min-h-0 flex-1 flex-col" @submit.prevent="guardarEdicion">
          <div class="min-h-0 flex-1 overflow-y-auto px-5 py-4">
            <p v-if="edicion.cargando" :class="[alertaInfo, 'mb-4']" role="status">
              Cargando datos del pase…
            </p>
            <p v-if="edicion.error" role="alert" :class="[alertaError, 'mb-4']">
              {{ edicion.error }}
            </p>

            <fieldset
              :disabled="edicion.cargando || edicion.guardando"
              class="flex flex-col gap-4 disabled:opacity-60"
            >
              <legend class="sr-only">Datos del pase</legend>

              <fieldset>
                <legend class="text-[12px] font-semibold text-ink-soft">Tipo y motivo</legend>
                <div class="mt-1.5 flex flex-wrap items-center gap-x-5 gap-y-3">
                  <div class="flex flex-wrap gap-2" role="group" aria-label="Tipo de pase">
                    <button
                      v-for="t in TIPOS"
                      :key="`ed-tipo-${t}`"
                      type="button"
                      class="inline-flex h-10 min-w-[6rem] items-center justify-center rounded-ctl border px-3 text-[14px] font-medium transition-colors"
                      :class="[
                        focoAnillo,
                        edicion.form.tipo === t
                          ? 'border-accent bg-accent-soft text-accent'
                          : 'border-line-field bg-surface text-ink-soft hover:bg-surface-inset',
                      ]"
                      :aria-pressed="edicion.form.tipo === t"
                      @click="edicion.form.tipo = t"
                    >
                      {{ tipoLabel(t) }}
                    </button>
                  </div>

                  <div
                    class="flex flex-wrap items-center gap-x-4 gap-y-2 sm:border-l sm:border-line sm:pl-5"
                  >
                    <label
                      v-for="mo in motivosEdicion"
                      :key="`ed-${mo}`"
                      class="inline-flex cursor-pointer items-center gap-2 text-[14px] text-ink-soft"
                    >
                      <input
                        type="radio"
                        name="pases-motivo-edicion"
                        :value="mo"
                        v-model="edicion.form.motivo"
                        class="h-4 w-4 accent-[#2c4a7a]"
                        required
                      />
                      <span>{{ mo }}</span>
                    </label>
                  </div>
                </div>
              </fieldset>

              <div class="grid gap-3 sm:grid-cols-2">
                <div>
                  <label for="ed-fecha" class="block text-[12px] font-semibold text-ink-soft">
                    Fecha
                  </label>
                  <input
                    v-model="edicion.form.fecha"
                    id="ed-fecha"
                    type="date"
                    required
                    :class="campo"
                    class="mt-1.5"
                  />
                </div>
                <div>
                  <label for="ed-hora" class="block text-[12px] font-semibold text-ink-soft">
                    Hora
                  </label>
                  <input
                    v-model="edicion.form.hora"
                    id="ed-hora"
                    type="time"
                    required
                    :class="campo"
                    class="mt-1.5"
                  />
                </div>
              </div>

              <div>
                <span class="text-[12px] font-semibold text-ink-soft">
                  Asignatura y docente
                  <span class="font-normal text-ink-muted">(automático)</span>
                </span>
                <div
                  class="mt-1.5 min-h-[3.25rem] rounded-ctl bg-surface-inset px-3 py-2.5 text-[14px]"
                  aria-live="polite"
                >
                  <p v-if="derivadoEdicion.cargando" class="text-ink-muted">
                    Consultando el horario…
                  </p>
                  <template
                    v-else-if="derivadoEdicion.encontrado && derivadoEdicion.origen === 'HORARIO'"
                  >
                    <p class="font-medium text-ink">
                      {{ derivadoEdicion.asignatura || 'Asignatura sin nombre' }}
                    </p>
                    <p class="text-[13px] text-ink-soft">
                      {{ derivadoEdicion.docente || 'Docente sin nombre' }}
                      <span v-if="derivadoEdicion.bloque"> · {{ derivadoEdicion.bloque }}</span>
                      <span v-if="derivadoEdicion.horaInicio && derivadoEdicion.horaFin">
                        ({{ derivadoEdicion.horaInicio }}–{{ derivadoEdicion.horaFin }})
                      </span>
                    </p>
                  </template>
                  <template
                    v-else-if="derivadoEdicion.encontrado && derivadoEdicion.origen === 'TITULAR'"
                  >
                    <p class="font-medium text-ink">
                      {{ derivadoEdicion.docente || 'Docente sin nombre' }}
                    </p>
                    <p class="text-[13px] text-ink-soft">Docente titular de la sección · Escuela</p>
                  </template>
                  <template v-else-if="derivadoEdicion.error">
                    <p class="font-semibold text-error">{{ derivadoEdicion.error }}</p>
                    <p class="mt-0.5 text-[13px] text-ink-soft">
                      El pase se puede guardar sin asignatura ni docente.
                    </p>
                    <button
                      type="button"
                      class="mt-1 text-[13px] font-semibold text-accent underline-offset-2 hover:underline"
                      @click="derivadorEdicion.resolver"
                    >
                      Reintentar
                    </button>
                  </template>
                  <p
                    v-else-if="edicion.estudiante?.nivel === 'ESCUELA'"
                    class="text-[13px] text-ink-soft"
                  >
                    La sección no tiene docente titular; el pase se guardará sin docente.
                  </p>
                  <p v-else class="text-[13px] text-ink-soft">
                    Sin clase registrada para ese día y hora; el pase se guardará sin asignatura
                    ni docente.
                  </p>
                </div>
              </div>

              <div v-if="requiereAutorizacionEdicion">
                <label for="ed-autoriza" class="block text-[12px] font-semibold text-ink-soft">
                  Autorizado por el directivo
                </label>
                <input
                  v-model="edicion.form.autorizador"
                  id="ed-autoriza"
                  placeholder="Nombre del directivo"
                  required
                  :class="campo"
                  class="mt-1.5"
                />
                <div :class="[alertaAviso, 'mt-3']" role="status">
                  Lleva
                  <span class="font-data tabular-nums">{{ pasesEdicionTipoMes }}</span>
                  pases de {{ tipoLabel(edicion.form.tipo).toLowerCase() }} ese mes. Este pase
                  necesita el nombre del directivo que lo autoriza.
                </div>
              </div>
            </fieldset>
          </div>

          <footer
            class="flex shrink-0 flex-wrap justify-end gap-2 border-t border-line px-5 py-3"
          >
            <button
              type="button"
              :class="btnSecundario"
              :disabled="edicion.guardando"
              @click="cerrarEdicion"
            >
              Cancelar
            </button>
            <button
              type="submit"
              :class="btnPrimario"
              :disabled="edicion.cargando || edicion.guardando"
            >
              {{ edicion.guardando ? 'Guardando…' : 'Guardar cambios' }}
            </button>
          </footer>
        </form>
      </div>
    </div>

    <!-- ═══════════ MODAL: Confirmar baja del pase ═══════════ -->
    <div
      v-if="baja.abierta && baja.pase"
      class="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(27,42,47,0.5)] p-4"
      @click.self="cerrarBaja"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="baja-pase-titulo"
        class="w-full max-w-md rounded-modal border border-line bg-surface p-5 shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
      >
        <h2 id="baja-pase-titulo" class="text-lg font-semibold text-ink">Confirmar baja</h2>
        <p class="mt-2 text-[14px] leading-5 text-ink-soft">
          ¿Dar de baja el pase
          <span class="font-data tabular-nums text-ink">#{{ baja.pase.id }}</span>
          de
          <span class="font-medium text-ink">{{ baja.pase.estudiante || 'este estudiante' }}</span>
          del
          <span class="font-data tabular-nums text-ink">{{ fmtFecha(baja.pase.fechaISO) }}</span>?
          Esta acción no se puede deshacer.
        </p>
        <p v-if="baja.error" role="alert" :class="[alertaError, 'mt-3']">{{ baja.error }}</p>
        <div class="mt-4 flex flex-wrap justify-end gap-2">
          <button type="button" :class="btnSecundario" :disabled="baja.eliminando" @click="cerrarBaja">
            Cancelar
          </button>
          <button
            type="button"
            :class="btnPeligro"
            :disabled="baja.eliminando"
            @click="confirmarBaja"
          >
            {{ baja.eliminando ? 'Eliminando…' : 'Eliminar' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pases-planilla {
  scrollbar-color: var(--color-line-field) var(--color-surface-inset);
  scrollbar-width: thin;
}

.pases-planilla :deep(*) {
  scrollbar-color: var(--color-line-field) var(--color-surface-inset);
  scrollbar-width: thin;
}

.pases-planilla :deep(*)::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}

.pases-planilla :deep(*)::-webkit-scrollbar-track {
  background: var(--color-surface-inset);
}

.pases-planilla :deep(*)::-webkit-scrollbar-thumb {
  background: var(--color-line-field);
  border: 2px solid var(--color-surface-inset);
  border-radius: var(--radius-tag);
}

.pases-planilla :deep(*)::-webkit-scrollbar-thumb:hover {
  background: var(--color-ink-muted);
}
</style>

