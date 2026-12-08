<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import {
  ArrowRightIcon,
  InformationCircleIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import {
  esAdministrador,
  etiquetaNivel,
  nivelActual,
} from '@/services/auth'
import {
  NIVELES_CIERRE,
  cerrarAnio,
  etiquetaNivelCierre,
  etiquetaPeriodo,
  periodoActivo,
} from '@/services/promocion'
import { listarTodosGrados } from '@/services/grados'
import { listarTodosEstudiantes } from '@/services/estudiantes'
import { inp, lbl, btnP, btnS } from '@/components/gestion-academica/estilos'

const CLAVE_CIERRES = 'promocion:cierres'

const cargando = ref(true)
const error = ref('')
const aviso = ref('')
const periodos = reactive({ ESCUELA: null, LICEO: null })
const cerrando = reactive({ ESCUELA: false, LICEO: false })
const confirmacion = reactive({ abierta: false, nivel: null })
const resultado = ref(null)

// Repitientes y estado del modal.
const retenidos = ref([])
const filtroEstudiante = ref('')
const textoConfirmacion = ref('')
const errorCierre = ref('')
const modalConfirmacionRef = ref(null)
const estudiantesTerminal = reactive({ items: [], grado: null, cargando: false, error: '' })
let solicitudEstudiantes = 0
let focoAnterior = null

// El cierre deja el período nuevo activo y abierto. Este estado evita que el
// mismo navegador vuelva a cerrar dos veces seguidas (también tras un F5).
const cierreReciente = reactive({ ESCUELA: null, LICEO: null })

function leerCierres() {
  try {
    const datos = JSON.parse(sessionStorage.getItem(CLAVE_CIERRES) || '{}')
    if (datos?.ESCUELA) cierreReciente.ESCUELA = datos.ESCUELA
    if (datos?.LICEO) cierreReciente.LICEO = datos.LICEO
  } catch {
    // Almacenamiento no disponible: el bloqueo queda solo en memoria.
  }
}

function guardarCierres() {
  try {
    sessionStorage.setItem(CLAVE_CIERRES, JSON.stringify({
      ESCUELA: cierreReciente.ESCUELA,
      LICEO: cierreReciente.LICEO,
    }))
  } catch {
    // Almacenamiento no disponible: el bloqueo queda solo en memoria.
  }
}

leerCierres()

const nivelesVisibles = computed(() =>
  esAdministrador.value
    ? NIVELES_CIERRE
    : NIVELES_CIERRE.filter((opcion) => opcion.valor === nivelActual.value),
)

const anioCierre = (nivel) => cierreReciente[nivel]?.periodoCerrado ?? periodos[nivel]?.anio ?? null
const anioSiguiente = (nivel) =>
  cierreReciente[nivel]?.periodoActivado
  ?? (periodos[nivel]?.anio ? Number(periodos[nivel].anio) + 1 : null)

const nivelCerrado = (nivel) => Boolean(cierreReciente[nivel] || periodos[nivel]?.cerrado)

const puedeCerrar = (nivel) =>
  Boolean(periodos[nivel]?.anio)
  && !periodos[nivel]?.cerrado
  && !cierreReciente[nivel]
  && !cerrando[nivel]
  && !cargando.value

async function cargarPeriodos() {
  cargando.value = true
  error.value = ''
  // El backend impone el nivel del coordinador: pedir el ajeno daría 403.
  const niveles = nivelesVisibles.value.map((opcion) => opcion.valor)
  let cambios = false
  try {
    const activos = await Promise.all(niveles.map((nivel) => periodoActivo(nivel)))
    niveles.forEach((nivel, indice) => {
      periodos[nivel] = activos[indice]
      const reciente = cierreReciente[nivel]
      if (reciente && Number(reciente.periodoActivado) !== Number(activos[indice]?.anio)) {
        // Ya se operó el período siguiente: el bloqueo deja de aplicar.
        cierreReciente[nivel] = null
        cambios = true
      }
    })
    if (cambios) guardarCierres()
  } catch (e) {
    error.value = e?.message || 'No se pudieron cargar los períodos activos.'
  } finally {
    cargando.value = false
  }
}

onMounted(cargarPeriodos)

watch(
  () => confirmacion.abierta,
  async (abierta) => {
    if (abierta) {
      focoAnterior = document.activeElement
      await nextTick()
      modalConfirmacionRef.value?.focus()
      return
    }
    const anterior = focoAnterior
    focoAnterior = null
    if (anterior instanceof HTMLElement && document.contains(anterior)) {
      nextTick(() => anterior.focus())
    }
  },
)

// ───────────── Repitientes del grado terminal ─────────────
const normalizar = (valor) =>
  String(valor ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

const nombreCompleto = (estudiante) =>
  [
    estudiante.primerNombre,
    estudiante.segundoNombre,
    estudiante.primerApellido,
    estudiante.segundoApellido,
  ]
    .filter(Boolean)
    .join(' ')
    .trim() || '—'

const estudiantesFiltrados = computed(() => {
  const termino = normalizar(filtroEstudiante.value)
  if (!termino) return estudiantesTerminal.items
  return estudiantesTerminal.items.filter((estudiante) =>
    normalizar(nombreCompleto(estudiante)).includes(termino)
    || normalizar(estudiante.cedula).includes(termino)
    || normalizar(estudiante.seccionLetra).includes(termino),
  )
})

async function cargarEstudiantesTerminales(nivel) {
  const solicitud = ++solicitudEstudiantes
  estudiantesTerminal.items = []
  estudiantesTerminal.grado = null
  estudiantesTerminal.error = ''
  estudiantesTerminal.cargando = true

  const anio = periodos[nivel]?.anio
  if (!anio) {
    estudiantesTerminal.error = 'No hay un período activo para este nivel.'
    estudiantesTerminal.cargando = false
    return
  }

  try {
    const { items: grados } = await listarTodosGrados({ nivel })
    if (solicitud !== solicitudEstudiantes) return
    if (!grados.length) throw new Error('No hay grados configurados para este nivel.')

    // Los grados de Liceo van del 7 al 11 internamente (5to Año = 11), así que
    // el terminal se resuelve desde el catálogo y no con un número fijo.
    const terminal = grados.reduce((max, grado) =>
      Number(grado.numero) > Number(max.numero) ? grado : max,
    )
    const { items } = await listarTodosEstudiantes({
      nivel,
      idGrado: terminal.id,
      periodoLectivo: anio,
    })
    if (solicitud !== solicitudEstudiantes) return

    estudiantesTerminal.grado = terminal
    estudiantesTerminal.items = [...items].sort(
      (a, b) =>
        String(a.seccionLetra || '').localeCompare(String(b.seccionLetra || ''))
        || nombreCompleto(a).localeCompare(nombreCompleto(b)),
    )
  } catch (e) {
    if (solicitud !== solicitudEstudiantes) return
    estudiantesTerminal.items = []
    estudiantesTerminal.error = e?.message || 'No se pudieron cargar los estudiantes.'
  } finally {
    if (solicitud === solicitudEstudiantes) estudiantesTerminal.cargando = false
  }
}

// ───────────── Confirmación del cierre ─────────────
const confirmacionValida = computed(() => {
  const anio = anioCierre(confirmacion.nivel)
  return Boolean(anio) && textoConfirmacion.value.trim() === String(anio)
})

const puedeConfirmar = computed(() =>
  Boolean(confirmacion.nivel)
  && confirmacionValida.value
  && !estudiantesTerminal.cargando
  && !estudiantesTerminal.error
  && !cerrando[confirmacion.nivel],
)

function pedirCierre(nivel) {
  if (!puedeCerrar(nivel)) return
  aviso.value = ''
  resultado.value = null
  errorCierre.value = ''
  retenidos.value = []
  filtroEstudiante.value = ''
  textoConfirmacion.value = ''
  confirmacion.nivel = nivel
  confirmacion.abierta = true
  cargarEstudiantesTerminales(nivel)
}

function cancelarCierre() {
  if (confirmacion.nivel && cerrando[confirmacion.nivel]) return
  confirmacion.abierta = false
  confirmacion.nivel = null
  errorCierre.value = ''
  retenidos.value = []
  textoConfirmacion.value = ''
}

async function confirmarCierre() {
  const nivel = confirmacion.nivel
  if (!nivel || cerrando[nivel] || !puedeConfirmar.value) return

  const periodo = periodos[nivel]
  cerrando[nivel] = true
  error.value = ''
  errorCierre.value = ''
  aviso.value = ''
  resultado.value = null

  try {
    const respuesta = await cerrarAnio(nivel, periodo.anio, {
      estudiantesRetenidos: retenidos.value,
    })
    const periodoCerrado = respuesta.periodo_cerrado ?? periodo.anio
    const periodoActivado = respuesta.periodo_activado ?? Number(periodo.anio) + 1

    resultado.value = {
      nivel: respuesta.nivel ?? nivel,
      periodoCerrado,
      periodoActivado,
      promovidos: respuesta.estudiantes_promovidos ?? 0,
      egresados: respuesta.egresados ?? 0,
      retenidos: respuesta.estudiantes_retenidos ?? 0,
      cruzados: respuesta.estudiantes_que_entran_desde_otro_nivel ?? 0,
      secciones: respuesta.secciones_creadas ?? 0,
      asignaturas: respuesta.asignaturas_creadas ?? 0,
      advertencias: respuesta.advertencias ?? [],
    }

    cierreReciente[nivel] = { periodoCerrado, periodoActivado }
    guardarCierres()
    confirmacion.abierta = false
    confirmacion.nivel = null
    await cargarPeriodos()
  } catch (e) {
    if (e?.status === 409) {
      // El período ya estaba cerrado (antes o por otra sesión): se recarga y
      // NO se reintenta.
      const anioIntentado = Number(periodo?.anio)
      confirmacion.abierta = false
      confirmacion.nivel = null
      aviso.value = 'El período ya estaba cerrado. Se actualizó el estado.'
      await cargarPeriodos()
      const periodoActual = periodos[nivel]
      if (anioIntentado && periodoActual?.anio && Number(periodoActual.anio) !== anioIntentado) {
        cierreReciente[nivel] = {
          periodoCerrado: anioIntentado,
          periodoActivado: Number(periodoActual.anio),
          origen: 'externo',
        }
        guardarCierres()
      }
    } else {
      // 400 (ID inválido) u otros: se muestra dentro del modal y no se
      // descarta la selección para que se pueda corregir. Solo el 400 garantiza
      // que no se aplicó ningún cambio; ante un timeout conviene revisar antes.
      errorCierre.value = e?.status === 400
        ? `No se aplicó ningún cambio. ${e.message}`
        : `No se pudo completar el cierre. Revisa el estado antes de reintentar. ${e?.message || ''}`
    }
  } finally {
    cerrando[nivel] = false
  }
}

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <main
    class="prom-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <!-- Cabecera institucional -->
      <header>
        <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
          Gestión Académica
        </p>
        <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
          Promoción escolar y cierre de año
        </h1>
        <p class="mt-1.5 max-w-[75ch] text-[14px] leading-5 text-ink-soft">
          Cada cierre promueve a los estudiantes al siguiente grado, egresa a quienes terminan el
          ciclo y activa el período siguiente. Antes de confirmar puedes marcar a los repitientes de
          6.º Grado o 5.º Año. Es una operación definitiva.
        </p>
        <p class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
          <span>
            Nivel de la sesión:
            <span class="font-medium text-ink-soft">
              {{ etiquetaNivel(nivelActual) || 'Todos los niveles' }}
            </span>
          </span>
          <span class="text-line" aria-hidden="true">·</span>
          <span>
            <span class="font-data tabular-nums text-ink-soft">{{ nivelesVisibles.length }}</span>
            {{ nivelesVisibles.length === 1 ? 'nivel disponible' : 'niveles disponibles' }}
          </span>
        </p>
      </header>

      <!-- Franja de error de carga -->
      <div
        v-if="error"
        role="alert"
        class="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error"
      >
        <p><span class="font-semibold">Error de carga.</span> {{ error }}</p>
        <button
          type="button"
          class="shrink-0 text-[13px] font-semibold underline underline-offset-2"
          @click="cargarPeriodos"
        >
          Reintentar
        </button>
      </div>

      <!-- Franja de aviso -->
      <p
        v-if="aviso"
        role="status"
        class="mt-5 rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-4 py-3 text-[14px] font-medium text-warn"
      >
        {{ aviso }}
      </p>

      <!-- Resultado del cierre completado -->
      <section
        v-if="resultado"
        role="status"
        aria-live="polite"
        class="mt-5 rounded-ctl border border-line border-l-[3px] border-l-ok bg-surface p-5"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ok">
              Operación completada
            </p>
            <h2 class="mt-0.5 text-[16px] font-semibold text-ink">
              Cierre de {{ etiquetaNivelCierre(resultado.nivel) }} completado
            </h2>
            <p class="mt-0.5 font-data text-[13px] tabular-nums text-ink-soft">
              Período {{ etiquetaPeriodo(resultado.periodoCerrado) }} →
              {{ etiquetaPeriodo(resultado.periodoActivado) }}
            </p>
          </div>
          <button
            type="button"
            class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-tag border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
            :class="focoAnillo"
            aria-label="Cerrar resumen del cierre"
            @click="resultado = null"
          >
            <XMarkIcon class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <ul class="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.promovidos }}
            </span>
            estudiantes promovidos
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.egresados }}
            </span>
            egresados
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.retenidos }}
            </span>
            repitientes retenidos
          </li>
          <li
            v-if="resultado.cruzados"
            class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft"
          >
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.cruzados }}
            </span>
            estudiantes del otro nivel
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.secciones }}
            </span>
            secciones creadas
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">
              {{ resultado.asignaturas }}
            </span>
            asignaturas creadas
          </li>
        </ul>

        <p v-if="resultado.retenidos" class="mt-3 text-[13px] leading-5 text-ink-soft">
          Los repitientes conservaron su grado y se les asignó una sección disponible; no se cuentan
          como promovidos ni egresados.
        </p>

        <ul
          v-if="resultado.advertencias.length"
          class="mt-3 list-disc space-y-1 rounded-r-tag border-l-[3px] border-warn bg-warn-soft py-2.5 pl-8 pr-4 text-[13px] text-warn"
        >
          <li v-for="(advertencia, indice) in resultado.advertencias" :key="indice">
            {{ advertencia }}
          </li>
        </ul>
      </section>

      <!-- Tarjetas de cierre por nivel -->
      <div class="mt-5 grid gap-5 md:grid-cols-2">
        <section
          v-for="opcion in nivelesVisibles"
          :key="opcion.valor"
          class="flex flex-col rounded-ctl border border-line bg-surface p-5 md:p-6"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <h2 class="text-[16px] font-semibold text-ink">
                {{ opcion.etiqueta }}
              </h2>
              <p class="mt-1 text-[14px] leading-5 text-ink-soft">
                {{ opcion.descripcion }}
              </p>
            </div>

            <span
              v-if="nivelCerrado(opcion.valor)"
              class="inline-flex shrink-0 items-center gap-1.5 rounded-tag border border-line bg-surface-inset px-2 py-0.5 text-[12px] font-medium text-ink-soft"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-ink-muted" aria-hidden="true"></span>
              Cerrado
            </span>
            <span
              v-else
              class="inline-flex shrink-0 items-center gap-1.5 rounded-tag border border-ok/30 bg-ok-soft px-2 py-0.5 text-[12px] font-medium text-ok"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-ok" aria-hidden="true"></span>
              En curso
            </span>
          </div>

          <!-- Transición de períodos -->
          <div
            class="mt-5 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-3 rounded-ctl border border-line-soft bg-surface-inset px-4 py-3.5"
          >
            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Período que cierra
              </p>
              <p class="mt-1 flex min-h-[28px] items-center font-data text-[20px] font-semibold leading-tight tabular-nums text-ink sm:text-[22px]">
                <span
                  v-if="cargando"
                  class="inline-block h-5 w-28 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"
                  aria-label="Cargando período"
                ></span>
                <template v-else>{{ etiquetaPeriodo(anioCierre(opcion.valor)) }}</template>
              </p>
            </div>

            <div class="flex items-center justify-center text-ink-muted" aria-hidden="true">
              <ArrowRightIcon class="h-5 w-5" />
            </div>

            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Nuevo período
              </p>
              <p class="mt-1 flex min-h-[28px] items-center font-data text-[20px] font-semibold leading-tight tabular-nums text-accent sm:text-[22px]">
                <span
                  v-if="cargando"
                  class="inline-block h-5 w-28 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"
                  aria-hidden="true"
                ></span>
                <template v-else>{{ etiquetaPeriodo(anioSiguiente(opcion.valor)) }}</template>
              </p>
            </div>
          </div>

          <!-- Mensajes operativos de estado -->
          <p
            v-if="cierreReciente[opcion.valor]"
            class="mt-3.5 rounded-r-tag border-l-[3px] border-ok bg-ok-soft px-3.5 py-2.5 text-[13px] leading-5 text-ok"
          >
            {{
              cierreReciente[opcion.valor].origen === 'externo'
                ? 'El período ya estaba cerrado; se actualizó el estado:'
                : 'Cierre realizado en este navegador:'
            }}
            <span class="font-data font-semibold tabular-nums">
              {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoCerrado) }} →
              {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoActivado) }}
            </span>.
            El botón queda bloqueado para evitar un doble cierre.
          </p>

          <p
            v-else-if="!cargando && !periodos[opcion.valor]?.anio"
            class="mt-3.5 text-[13px] leading-5 text-ink-muted"
          >
            No hay un período lectivo activo configurado para {{ etiquetaNivelCierre(opcion.valor).toLowerCase() }}.
          </p>

          <p
            v-if="!esAdministrador && nivelActual !== opcion.valor"
            class="mt-3 text-[13px] text-ink-muted"
          >
            Solo el coordinador de {{ etiquetaNivelCierre(opcion.valor) }} puede cerrar este nivel.
          </p>

          <div class="mt-auto pt-5">
            <button
              type="button"
              :class="[btnP, 'w-full']"
              :disabled="!puedeCerrar(opcion.valor)"
              @click="pedirCierre(opcion.valor)"
            >
              {{
                cerrando[opcion.valor]
                  ? 'Cerrando…'
                  : cierreReciente[opcion.valor]
                    ? 'Cierre completado'
                    : 'Cerrar año'
              }}
            </button>
          </div>
        </section>
      </div>

      <!-- Nota operativa -->
      <div
        class="mt-5 flex items-start gap-2.5 rounded-ctl border border-line bg-surface px-4 py-3 text-[13px] leading-5 text-ink-soft"
      >
        <InformationCircleIcon
          class="mt-0.5 h-[18px] w-[18px] shrink-0 text-ink-muted"
          aria-hidden="true"
        />
        <p>
          El cierre de año no genera archivos PDF automáticamente; los listados y constancias del
          nuevo período se descargan desde el módulo de Gestión Académica.
        </p>
      </div>
    </div>

    <!-- Modal de confirmación y selección de repitientes -->
    <Teleport to="body">
      <div
        v-if="confirmacion.abierta"
        class="fixed inset-0 z-50 grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cancelarCierre"
        @keydown.esc="cancelarCierre"
      >
        <div
          ref="modalConfirmacionRef"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="prom-modal-titulo"
          tabindex="-1"
          class="flex max-h-[calc(100dvh-2rem)] w-full max-w-[660px] flex-col overflow-hidden rounded-modal border border-line bg-surface text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
          @keydown.esc="cancelarCierre"
        >
          <!-- Cabecera del modal -->
          <header class="flex items-start justify-between gap-4 border-b border-line bg-surface px-6 py-4">
            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-error">
                Confirmación definitiva
              </p>
              <h2 id="prom-modal-titulo" class="mt-0.5 text-[18px] font-semibold text-ink">
                Cerrar {{ etiquetaNivelCierre(confirmacion.nivel) }}
              </h2>
              <p class="mt-1.5 text-[14px] leading-5 text-ink-soft">
                Se cerrará el período
                <span class="font-data font-semibold tabular-nums text-ink">
                  {{ etiquetaPeriodo(anioCierre(confirmacion.nivel)) }}
                </span>
                y se activará el
                <span class="font-data font-semibold tabular-nums text-ink">
                  {{ etiquetaPeriodo(anioSiguiente(confirmacion.nivel)) }}
                </span>.
                Esta acción no se puede deshacer.
              </p>
            </div>

            <button
              type="button"
              aria-label="Cerrar ventana"
              :disabled="cerrando[confirmacion.nivel]"
              class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink disabled:opacity-50"
              :class="focoAnillo"
              @click="cancelarCierre"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </header>

          <!-- Cuerpo desplazable: repitientes -->
          <div class="flex-1 overflow-y-auto overscroll-contain px-6 py-5">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="min-w-0">
                <p class="text-[15px] font-semibold text-ink">Repitientes (opcional)</p>
                <p class="mt-0.5 text-[12px] text-ink-muted">
                  Solo se muestran estudiantes activos de
                  {{ estudiantesTerminal.grado?.nombre || 'grado terminal' }}
                  del período
                  <span class="font-data tabular-nums">{{ anioCierre(confirmacion.nivel) }}</span>.
                </p>
              </div>
              <div class="flex items-center gap-2">
                <button
                  v-if="retenidos.length"
                  type="button"
                  class="rounded-tag px-2 py-1 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
                  :class="focoAnillo"
                  @click="retenidos = []"
                >
                  Limpiar
                </button>
                <span
                  class="inline-flex items-center rounded-tag border border-line bg-surface-inset px-2.5 py-0.5 font-data text-[12px] font-medium tabular-nums text-ink-soft"
                >
                  {{ retenidos.length }} {{ retenidos.length === 1 ? 'seleccionado' : 'seleccionados' }}
                </span>
              </div>
            </div>

            <div class="relative mt-3">
              <MagnifyingGlassIcon
                class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
              <input
                v-model="filtroEstudiante"
                type="search"
                autocomplete="off"
                spellcheck="false"
                aria-label="Filtrar estudiantes del grado terminal"
                placeholder="Buscar por nombre, cédula o sección"
                class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                :class="inp"
              />
              <button
                v-if="filtroEstudiante"
                type="button"
                class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                :class="focoAnillo"
                aria-label="Limpiar búsqueda de estudiante"
                @click="filtroEstudiante = ''"
              >
                <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>

            <p v-if="estudiantesTerminal.cargando" class="py-8 text-center text-[14px] text-ink-muted">
              Cargando estudiantes…
            </p>
            <div
              v-else-if="estudiantesTerminal.error"
              role="alert"
              class="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
            >
              <span>{{ estudiantesTerminal.error }}</span>
              <button
                type="button"
                class="text-[13px] font-semibold underline underline-offset-2"
                @click="cargarEstudiantesTerminales(confirmacion.nivel)"
              >
                Reintentar
              </button>
            </div>
            <p v-else-if="!estudiantesFiltrados.length" class="py-8 text-center text-[14px] text-ink-muted">
              {{
                filtroEstudiante
                  ? 'Ningún estudiante coincide con la búsqueda.'
                  : 'No hay estudiantes activos en este grado para el período.'
              }}
            </p>
            <div
              v-else
              class="mt-3 max-h-60 divide-y divide-line-soft overflow-y-auto overscroll-contain rounded-ctl border border-line bg-surface"
            >
              <label
                v-for="estudiante in estudiantesFiltrados"
                :key="estudiante.id"
                class="flex cursor-pointer items-center gap-3 px-3.5 py-2.5 transition-colors hover:bg-surface-inset"
              >
                <input
                  v-model="retenidos"
                  type="checkbox"
                  :value="estudiante.id"
                  class="h-4 w-4 shrink-0 rounded-tag border-line-field accent-accent focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus"
                />
                <span class="min-w-0 flex-1">
                  <span
                    class="block truncate text-[14px] font-medium text-ink"
                    :title="nombreCompleto(estudiante)"
                  >
                    {{ nombreCompleto(estudiante) }}
                  </span>
                  <span class="block truncate font-data text-[12px] tabular-nums text-ink-muted">
                    {{ estudiante.cedula ? `V-${estudiante.cedula}` : '—' }} · Sección {{ estudiante.seccionLetra || '—' }}
                  </span>
                </span>
              </label>
            </div>

            <p class="mt-3 text-[12px] leading-5 text-ink-muted">
              Los marcados repetirán el mismo grado. En el período siguiente se les asignará una
              sección disponible: la misma letra si existe, o la que tenga menos estudiantes. No
              serán promovidos ni egresados; el resto sigue el flujo normal.
            </p>
          </div>

          <!-- Pie del modal: validación por año y acciones -->
          <footer class="border-t border-line bg-surface-inset px-6 py-4">
            <label for="prom-confirmar-anio" :class="lbl">
              Para confirmar, escribe el año
              <span class="font-data font-semibold tabular-nums text-ink">
                {{ anioCierre(confirmacion.nivel) }}
              </span>
            </label>
            <input
              id="prom-confirmar-anio"
              v-model="textoConfirmacion"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              :placeholder="String(anioCierre(confirmacion.nivel) || '')"
              class="mt-1.5 font-data tabular-nums"
              :class="inp"
              @keydown.enter.prevent="confirmarCierre"
            />

            <p
              v-if="errorCierre"
              role="alert"
              class="mt-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
            >
              {{ errorCierre }}
            </p>

            <div class="mt-4 flex flex-wrap justify-end gap-3">
              <button
                type="button"
                :class="btnS"
                :disabled="cerrando[confirmacion.nivel]"
                @click="cancelarCierre"
              >
                Cancelar
              </button>
              <button
                type="button"
                class="inline-flex h-10 items-center justify-center rounded-ctl bg-error px-4 text-[15px] font-medium text-surface transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                :class="focoAnillo"
                :disabled="!puedeConfirmar"
                @click="confirmarCierre"
              >
                {{ cerrando[confirmacion.nivel] ? 'Cerrando…' : 'Confirmar cierre' }}
              </button>
            </div>
          </footer>
        </div>
      </div>
    </Teleport>
  </main>
</template>

<style scoped>
.prom-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.prom-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.prom-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.prom-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.prom-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.prom-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>