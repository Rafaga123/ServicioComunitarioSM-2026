<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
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
    if (!abierta) return
    await nextTick()
    modalConfirmacionRef.value?.focus()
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
</script>

<template>
  <main class="prom-view mx-auto w-full max-w-[1100px] font-sans">
    <header class="prom-page-head">
      <p class="prom-eyebrow">Gestión Académica</p>
      <h1 class="prom-page-title">Promoción escolar y cierre de año</h1>
      <p class="prom-page-desc">
        Cada cierre promueve a los estudiantes al siguiente grado, egresa a quienes
        terminan el ciclo y activa el período siguiente. Antes de confirmar puedes
        marcar a los repitientes de 6° Grado o 5° Año. Es una operación definitiva.
      </p>
    </header>

    <div v-if="error" role="alert" class="prom-alert prom-alert--error">
      <span>{{ error }}</span>
      <button type="button" class="prom-alert-retry" @click="cargarPeriodos">
        Reintentar
      </button>
    </div>

    <p v-if="aviso" role="status" class="prom-alert prom-alert--warn">
      {{ aviso }}
    </p>

    <section
      v-if="resultado"
      role="status"
      aria-live="polite"
      class="prom-result"
    >
      <div class="prom-result-head">
        <div>
          <h2 class="m-0 text-base font-bold text-[#285d3b]">
            Cierre de {{ etiquetaNivelCierre(resultado.nivel) }} completado
          </h2>
          <p class="mt-0.5 text-sm text-[#285d3b] tabular-nums">
            Período {{ etiquetaPeriodo(resultado.periodoCerrado) }} →
            {{ etiquetaPeriodo(resultado.periodoActivado) }}
          </p>
        </div>
        <button
          type="button"
          class="prom-result-close"
          aria-label="Cerrar resumen del cierre"
          @click="resultado = null"
        >
          ×
        </button>
      </div>
      <ul class="mt-3 grid gap-2 text-sm text-[#233E47] tabular-nums sm:grid-cols-2 lg:grid-cols-3">
        <li><b>{{ resultado.promovidos }}</b> estudiantes promovidos</li>
        <li><b>{{ resultado.egresados }}</b> egresados</li>
        <li><b>{{ resultado.retenidos }}</b> repitientes retenidos</li>
        <li v-if="resultado.cruzados"><b>{{ resultado.cruzados }}</b> estudiantes del otro nivel</li>
        <li><b>{{ resultado.secciones }}</b> secciones creadas</li>
        <li><b>{{ resultado.asignaturas }}</b> asignaturas creadas</li>
      </ul>
      <p v-if="resultado.retenidos" class="mt-2.5 text-xs text-[#285d3b]">
        Los repitientes conservaron su grado y se les asignó una sección disponible;
        no se cuentan como promovidos ni egresados.
      </p>
      <ul v-if="resultado.advertencias.length" class="mt-3 list-disc pl-5 text-xs text-[#72520b]">
        <li v-for="(advertencia, indice) in resultado.advertencias" :key="indice">
          {{ advertencia }}
        </li>
      </ul>
    </section>

    <div class="grid gap-5 md:grid-cols-2">
      <section
        v-for="opcion in nivelesVisibles"
        :key="opcion.valor"
        class="prom-card"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="prom-card-head">
            <div
              class="prom-card-icon"
              :class="opcion.valor === 'ESCUELA' ? 'prom-card-icon--escuela' : 'prom-card-icon--liceo'"
            >
              <svg
                v-if="opcion.valor === 'ESCUELA'"
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              >
                <path d="M12 3 9.8 8.6 4 9.5v5.4c0 .8.9 1.4 1.8 1.9L12 17l5.2-.9c.9-.5 1.8-1.1 1.8-1.9V9.5l-5.8-.9z" />
                <path d="M12 17v5" />
              </svg>
              <svg
                v-else
                width="22"
                height="22"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
                aria-hidden="true"
              >
                <path d="M22 10 12 5 2 10l10 5 10-5z" />
                <path d="M6 12v5c0 1.7 2.7 3 6 3s6-1.3 6-3v-5" />
              </svg>
            </div>
            <div class="min-w-0">
              <h2 class="m-0 text-lg font-bold text-[#1b2a47]">
                {{ opcion.etiqueta }}
              </h2>
              <p class="mt-1 text-sm leading-relaxed text-[#4a5a63]">
                {{ opcion.descripcion }}
              </p>
            </div>
          </div>
          <span
            class="prom-badge"
            :class="nivelCerrado(opcion.valor) ? 'prom-badge--cerrado' : 'prom-badge--activo'"
          >
            {{ nivelCerrado(opcion.valor) ? 'Cerrado' : 'En curso' }}
          </span>
        </div>

        <div class="prom-periodo">
          <div class="prom-periodo-col">
            <p>Período que cierra</p>
            <p class="prom-periodo-year">
              <span v-if="cargando" class="prom-skeleton-year" aria-label="Cargando período"></span>
              <template v-else>{{ etiquetaPeriodo(anioCierre(opcion.valor)) }}</template>
            </p>
          </div>
          <div class="prom-periodo-arrow" aria-hidden="true">→</div>
          <div class="prom-periodo-col prom-periodo-col--nuevo">
            <p>Nuevo período</p>
            <p class="prom-periodo-year prom-periodo-year--nuevo">
              <span v-if="cargando" class="prom-skeleton-year" aria-hidden="true"></span>
              <template v-else>{{ etiquetaPeriodo(anioSiguiente(opcion.valor)) }}</template>
            </p>
          </div>
        </div>

        <p v-if="cierreReciente[opcion.valor]" class="mt-3.5 text-xs leading-relaxed text-[#285d3b]">
          {{ cierreReciente[opcion.valor].origen === 'externo'
            ? 'El período ya estaba cerrado; se actualizó el estado:'
            : 'Cierre realizado en este navegador:' }}
          {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoCerrado) }} →
          {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoActivado) }}.
          El botón queda bloqueado para evitar un doble cierre.
        </p>

        <p
          v-else-if="!cargando && !periodos[opcion.valor]?.anio"
          class="mt-3.5 text-xs leading-relaxed text-[#5b6a72]"
        >
          No hay un período lectivo activo configurado para {{ etiquetaNivelCierre(opcion.valor).toLowerCase() }}.
        </p>

        <p v-if="!esAdministrador && nivelActual !== opcion.valor" class="mt-3 text-xs text-[#5b6a72]">
          Solo el coordinador de {{ etiquetaNivelCierre(opcion.valor) }} puede cerrar este nivel.
        </p>

        <button
          type="button"
          class="prom-btn-cerrar"
          :disabled="!puedeCerrar(opcion.valor)"
          @click="pedirCierre(opcion.valor)"
        >
          {{ cerrando[opcion.valor]
            ? 'Cerrando…'
            : cierreReciente[opcion.valor]
              ? 'Cierre completado'
              : 'Cerrar año' }}
        </button>
      </section>
    </div>

    <div class="prom-nota">
      <svg
        class="prom-nota-icon"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <circle cx="12" cy="12" r="10" />
        <path d="M12 16v-4" />
        <path d="M12 8h.01" />
      </svg>
      <p class="m-0 text-xs leading-relaxed text-[#334155]">
        Nivel de la sesión: {{ etiquetaNivel(nivelActual) || 'Todos los niveles' }}.
        El cierre no genera PDFs; los listados se descargan desde Gestión Académica.
      </p>
    </div>

    <Teleport to="body">
      <div
        v-if="confirmacion.abierta"
        class="prom-backdrop"
        @click.self="cancelarCierre"
        @keydown.esc="cancelarCierre"
      >
        <div
          ref="modalConfirmacionRef"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="prom-modal-titulo"
          tabindex="-1"
          class="prom-modal focus:outline-none"
          @keydown.esc="cancelarCierre"
        >
          <div class="border-b border-[#e3e8ee] px-6 pb-4 pt-6">
            <h2 id="prom-modal-titulo" class="m-0 text-lg font-bold text-[#1b2a47]">
              Cerrar {{ etiquetaNivelCierre(confirmacion.nivel) }}
            </h2>
            <p class="mt-2 text-sm leading-relaxed text-[#4a5a63]">
              Se cerrará el período
              <b>{{ etiquetaPeriodo(anioCierre(confirmacion.nivel)) }}</b>
              y se activará el
              <b>{{ etiquetaPeriodo(anioSiguiente(confirmacion.nivel)) }}.</b>
              Esta acción es definitiva y no se puede deshacer.
            </p>
          </div>

          <div class="flex-1 overflow-y-auto overscroll-contain px-6 py-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="min-w-0">
                <p class="m-0 text-sm font-bold text-[#1b2a47]">Repitientes (opcional)</p>
                <p class="mt-0.5 text-xs text-[#5b6a72]">
                  Solo se muestran estudiantes activos de
                  {{ estudiantesTerminal.grado?.nombre || 'grado terminal' }}
                  del período {{ anioCierre(confirmacion.nivel) }}.
                </p>
              </div>
              <div class="flex items-center gap-2">
                <button
                  v-if="retenidos.length"
                  type="button"
                  class="text-xs font-semibold text-[#304bbc] underline hover:text-[#253d9f]"
                  @click="retenidos = []"
                >
                  Limpiar
                </button>
                <span class="rounded-full bg-[#eef1fa] px-3 py-1 text-xs font-bold text-[#253d9f] tabular-nums">
                  {{ retenidos.length }} {{ retenidos.length === 1 ? 'seleccionado' : 'seleccionados' }}
                </span>
              </div>
            </div>

            <input
              v-model="filtroEstudiante"
              type="search"
              autocomplete="off"
              aria-label="Filtrar estudiantes del grado terminal"
              placeholder="Buscar por nombre, cédula o sección"
              class="prom-input mt-3"
            />

            <p v-if="estudiantesTerminal.cargando" class="py-8 text-center text-sm text-[#5b6a72]">
              Cargando estudiantes…
            </p>
            <div v-else-if="estudiantesTerminal.error" role="alert" class="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#fdf1f0] px-3 py-2 text-sm font-semibold text-[#8a1c14]">
              <span>{{ estudiantesTerminal.error }}</span>
              <button
                type="button"
                class="font-bold underline"
                @click="cargarEstudiantesTerminales(confirmacion.nivel)"
              >
                Reintentar
              </button>
            </div>
            <p v-else-if="!estudiantesFiltrados.length" class="py-8 text-center text-sm text-[#5b6a72]">
              {{ filtroEstudiante
                ? 'Ningún estudiante coincide con la búsqueda.'
                : 'No hay estudiantes activos en este grado para el período.' }}
            </p>
            <div
              v-else
              class="mt-3 max-h-64 divide-y divide-[#e3e8ee] overflow-y-auto overscroll-contain rounded-xl border border-[#d5dbe6] bg-white"
            >
              <label
                v-for="estudiante in estudiantesFiltrados"
                :key="estudiante.id"
                class="flex cursor-pointer items-center gap-3 px-3 py-2.5 transition-colors hover:bg-[#f6f9fe]"
              >
                <input
                  v-model="retenidos"
                  type="checkbox"
                  :value="estudiante.id"
                  class="h-4 w-4 shrink-0 accent-[#304bbc]"
                />
                <span class="min-w-0 flex-1">
                  <span
                    class="block truncate text-sm font-semibold text-[#16202b]"
                    :title="nombreCompleto(estudiante)"
                  >
                    {{ nombreCompleto(estudiante) }}
                  </span>
                  <span class="block truncate text-xs text-[#5b6a72] tabular-nums">
                    {{ estudiante.cedula ? `V-${estudiante.cedula}` : '—' }} · Sección {{ estudiante.seccionLetra || '—' }}
                  </span>
                </span>
              </label>
            </div>

            <p class="mt-2.5 text-xs leading-relaxed text-[#5b6a72]">
              Los marcados repetirán el mismo grado. En el período siguiente se les
              asignará una sección disponible: la misma letra si existe, o la que
              tenga menos estudiantes. No serán promovidos ni egresados; el resto
              sigue el flujo normal.
            </p>
          </div>

          <div class="border-t border-[#e3e8ee] px-6 pb-6 pt-4">
            <label class="block">
              <span class="text-xs font-semibold text-[#414752]">
                Para confirmar, escribe el año
                <b class="text-[#16202b] tabular-nums">{{ anioCierre(confirmacion.nivel) }}</b>
              </span>
              <input
                v-model="textoConfirmacion"
                type="text"
                inputmode="numeric"
                autocomplete="off"
                :placeholder="String(anioCierre(confirmacion.nivel) || '')"
                class="prom-input mt-1 tabular-nums"
                @keydown.enter.prevent="confirmarCierre"
              />
            </label>

            <p v-if="errorCierre" role="alert" class="mt-3 rounded-lg bg-[#fdf1f0] px-3 py-2 text-sm font-semibold text-[#8a1c14]">
              {{ errorCierre }}
            </p>

            <div class="mt-5 flex flex-wrap justify-end gap-3">
              <button
                type="button"
                class="prom-btn-cancelar"
                :disabled="cerrando[confirmacion.nivel]"
                @click="cancelarCierre"
              >
                Cancelar
              </button>
              <button
                type="button"
                class="prom-btn-confirmar"
                :disabled="!puedeConfirmar"
                @click="confirmarCierre"
              >
                {{ cerrando[confirmacion.nivel] ? 'Cerrando…' : 'Confirmar cierre' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </main>
</template>

<style scoped>
/* ───────────── Tokens ───────────── */
.prom-view {
  --line: rgba(15, 23, 42, 0.08);
  --line-strong: rgba(15, 23, 42, 0.14);
  --ink: #16202b;
  --ink-soft: #64748b;
  --brand: #304bbc;
  --brand-strong: #253d9f;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --shadow-clay:
    0 16px 32px -8px rgba(30, 41, 59, 0.11),
    0 4px 12px -2px rgba(48, 75, 188, 0.06),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  color: var(--ink);
  padding-top: 88px;
}

/* ───────────── Encabezado ───────────── */
.prom-page-head {
  margin-bottom: 20px;
}

.prom-eyebrow {
  margin: 0;
  color: var(--ink-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
}

.prom-page-title {
  margin: 2px 0 0;
  color: var(--ink);
  font-size: 26px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.024em;
}

.prom-page-desc {
  max-width: 72ch;
  margin: 6px 0 0;
  color: #4a5a63;
  font-size: 13.5px;
  line-height: 1.55;
}

/* ───────────── Avisos y resultado ───────────── */
.prom-alert {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 16px;
  padding: 11px 15px;
  border: 1px solid transparent;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
}

.prom-alert--error {
  border-color: rgba(178, 59, 50, 0.22);
  background: #fdf1f0;
  color: #8a1c14;
}

.prom-alert--warn {
  border-color: rgba(114, 82, 11, 0.2);
  background: #faedc8;
  color: #72520b;
}

.prom-alert-retry {
  border: 0;
  background: transparent;
  color: inherit;
  font-weight: 700;
  text-decoration: underline;
  cursor: pointer;
}

.prom-result {
  margin-bottom: 20px;
  padding: 18px 20px;
  border: 1px solid #b7d8c4;
  border-radius: 20px;
  background: #f2fbf5;
  box-shadow: 0 10px 24px -18px rgba(40, 93, 59, 0.35);
}

.prom-result-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.prom-result-close {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #285d3b;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 150ms ease;
}

.prom-result-close:active {
  transform: scale(0.92);
}

@media (hover: hover) and (pointer: fine) {
  .prom-result-close:hover {
    background: rgba(40, 93, 59, 0.1);
  }
}

/* ───────────── Tarjetas de cierre (Claymorphism) ───────────── */
.prom-card {
  display: flex;
  flex-direction: column;
  padding: 24px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
  box-shadow: var(--shadow-clay);
}

.prom-card-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  min-width: 0;
}

.prom-card-icon {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  flex-shrink: 0;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  background: rgba(255, 255, 255, 0.92);
  box-shadow:
    0 10px 18px -10px rgba(30, 41, 59, 0.18),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
}

.prom-card-icon--escuela {
  color: #304bbc;
}

.prom-card-icon--liceo {
  color: #3b4a5a;
}

.prom-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  white-space: nowrap;
  padding: 4px 12px;
  border-radius: 9999px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  background: rgba(255, 255, 255, 0.92);
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
  font-size: 12px;
  font-weight: 700;
  color: #253d9f;
}

.prom-badge::before {
  content: '';
  width: 6px;
  height: 6px;
  border-radius: 9999px;
  background: #8fa3b8;
}

.prom-badge--activo::before {
  background: #059669;
}

.prom-badge--cerrado {
  color: #5b6a72;
}

/* ───────────── Período (Clay inset) ───────────── */
.prom-periodo {
  margin-top: 20px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  align-items: center;
  gap: 14px;
  border-radius: 14px;
  background: #eef2f8;
  box-shadow:
    inset 0 2px 4px rgba(15, 23, 42, 0.08),
    inset 0 -1px 2px rgba(255, 255, 255, 0.85);
  padding: 18px;
}

.prom-periodo-col {
  min-width: 0;
}

.prom-periodo-col p:first-child {
  margin: 0 0 4px;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: #5b6a72;
}

.prom-periodo-year {
  margin: 0;
  min-height: 32px;
  display: flex;
  align-items: center;
  font-size: clamp(20px, 3vw, 26px);
  font-weight: 700;
  line-height: 1.2;
  color: #1b2a47;
  font-variant-numeric: tabular-nums;
}

.prom-periodo-year--nuevo {
  color: #304bbc;
}

.prom-skeleton-year {
  display: inline-block;
  width: 112px;
  height: 22px;
  border-radius: 7px;
  background: rgba(148, 163, 184, 0.28);
  animation: prom-pulse 1.4s ease-in-out infinite;
}

.prom-periodo-arrow {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 9999px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow:
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  color: #304bbc;
  font-size: 18px;
  font-weight: 700;
}

/* ───────────── Botón Cerrar año (Clay) ───────────── */
.prom-btn-cerrar {
  margin-top: auto;
  padding-top: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  border: 0;
  border-radius: 14px;
  background: linear-gradient(135deg, #3a57cf, #253d9f);
  color: #fff;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  box-shadow:
    0 10px 20px -10px rgba(48, 75, 188, 0.55),
    inset 0 2px 2px rgba(255, 255, 255, 0.3),
    inset 0 -3px 5px rgba(15, 23, 42, 0.25);
  transition:
    transform 160ms var(--ease-out),
    filter 180ms ease,
    box-shadow 180ms var(--ease-out),
    opacity 180ms ease;
}

.prom-btn-cerrar:active:not(:disabled) {
  transform: scale(0.97);
}

.prom-btn-cerrar:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

.prom-btn-cerrar:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
}

@media (hover: hover) and (pointer: fine) {
  .prom-btn-cerrar:hover:not(:disabled) {
    filter: brightness(1.05);
    box-shadow:
      0 14px 24px -10px rgba(48, 75, 188, 0.65),
      inset 0 2px 2px rgba(255, 255, 255, 0.35),
      inset 0 -3px 5px rgba(15, 23, 42, 0.25);
  }
}

.prom-card > .prom-btn-cerrar {
  margin-top: 20px;
}

/* ───────────── Nota inferior (Clay strip) ───────────── */
.prom-nota {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 20px;
  padding: 12px 16px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(10px);
}

.prom-nota-icon {
  flex-shrink: 0;
  margin-top: 1px;
  color: #414b57;
}

.prom-nota p {
  margin: 0;
  font-size: 12px;
  color: #334155;
}

/* ───────────── Modal confirmación (Clay) ───────────── */
.prom-backdrop {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  position: fixed;
  inset: 0;
  z-index: 50;
  display: grid;
  place-items: center;
  padding: 16px;
  background: rgba(12, 28, 34, 0.55);
  font-family: inherit;
  animation: prom-backdrop-in 180ms ease-out both;
}

.prom-modal {
  display: flex;
  flex-direction: column;
  max-height: calc(100dvh - 2rem);
  width: 100%;
  max-width: 42rem;
  overflow: hidden;
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.9);
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(14px);
  box-shadow:
    0 16px 32px -8px rgba(30, 41, 59, 0.14),
    0 4px 12px -2px rgba(48, 75, 188, 0.08),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  animation: prom-modal-in 220ms var(--ease-out) both;
}

.prom-input {
  width: 100%;
  min-height: 38px;
  padding: 8px 12px;
  border: 1px solid rgba(15, 23, 42, 0.16);
  border-radius: 10px;
  background: #fff;
  color: #16202b;
  font-size: 13.5px;
  transition:
    border-color 150ms ease,
    box-shadow 150ms ease;
}

.prom-input:focus {
  outline: none;
  border-color: #3454c5;
  box-shadow: 0 0 0 3px rgba(52, 84, 197, 0.14);
}

.prom-btn-cancelar {
  min-height: 42px;
  padding: 0 18px;
  border: 1px solid rgba(15, 23, 42, 0.12);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.92);
  color: #414752;
  font-size: 13.5px;
  font-weight: 600;
}

.prom-btn-confirmar {
  min-height: 42px;
  padding: 0 18px;
  border: 0;
  border-radius: 12px;
  background: linear-gradient(135deg, #c12b20, #8f1c12);
  color: #fff;
  font-size: 13.5px;
  font-weight: 700;
  box-shadow:
    0 10px 20px -10px rgba(180, 35, 24, 0.55),
    inset 0 2px 2px rgba(255, 255, 255, 0.3),
    inset 0 -3px 5px rgba(15, 23, 42, 0.25);
}

.prom-btn-cancelar:active:not(:disabled),
.prom-btn-confirmar:active:not(:disabled) {
  transform: scale(0.97);
}

.prom-btn-cancelar,
.prom-btn-confirmar {
  cursor: pointer;
  transition:
    transform 160ms var(--ease-out),
    background-color 180ms ease,
    filter 180ms ease,
    box-shadow 180ms var(--ease-out),
    opacity 180ms ease;
}

@media (hover: hover) and (pointer: fine) {
  .prom-btn-cancelar:hover:not(:disabled) {
    background: #f6f8fb;
    border-color: rgba(15, 23, 42, 0.2);
  }

  .prom-btn-confirmar:hover:not(:disabled) {
    filter: brightness(1.06);
  }
}

.prom-btn-cancelar:disabled,
.prom-btn-confirmar:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.prom-btn-cancelar:focus-visible,
.prom-btn-confirmar:focus-visible {
  outline: 2px solid #3454c5;
  outline-offset: 2px;
}

/* ───────────── Animaciones y accesibilidad ───────────── */
@keyframes prom-backdrop-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes prom-modal-in {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes prom-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.45;
  }
}

@media (prefers-reduced-motion: reduce) {
  .prom-btn-cerrar,
  .prom-btn-cancelar,
  .prom-btn-confirmar,
  .prom-result-close {
    transition-duration: 1ms;
  }

  .prom-btn-cerrar:active,
  .prom-btn-cancelar:active,
  .prom-btn-confirmar:active,
  .prom-result-close:active {
    transform: none;
  }

  .prom-backdrop,
  .prom-modal {
    animation: prom-backdrop-in 180ms ease both;
  }

  .prom-skeleton-year {
    animation: none;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .prom-card,
  .prom-nota,
  .prom-modal {
    background: #fff;
    backdrop-filter: none;
  }
}
</style>