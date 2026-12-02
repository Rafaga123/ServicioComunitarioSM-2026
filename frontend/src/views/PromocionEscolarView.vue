<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import {
  esAdministrador,
  nivelActual,
  etiquetaNivel,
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
const estudiantesTerminal = reactive({ items: [], grado: null, cargando: false, error: '' })
let solicitudEstudiantes = 0

// El cierra deja el período nuevo activo y abierto. Este estado evita que el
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
        : `No se pudo completar el cierre. Revisá el estado antes de reintentar. ${e?.message || ''}`
    }
  } finally {
    cerrando[nivel] = false
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-[1100px] font-sans text-[#1b2a2f]">
    <header class="mb-5">
      <p class="m-0 text-xs font-bold uppercase tracking-[0.14em] text-[#5b6a72]">
        Gestión Académica
      </p>
      <h1 class="mt-1 text-2xl font-bold text-[#1b2a47]">
        Promoción escolar y cierre de año
      </h1>
      <p class="mt-1 text-sm text-[#4a5a63]">
        Cada cierre promueve a los estudiantes al siguiente grado, egresa a quienes
        terminan el ciclo y activa el período siguiente. Antes de confirmar podés
        marcar a los repitientes de 6° Grado o 5° Año. Es una operación definitiva.
      </p>
    </header>

    <p v-if="error" role="alert" class="mb-4 rounded-xl bg-[#fbd5d2] px-4 py-3 text-sm font-semibold text-[#8a1c14]">
      {{ error }}
      <button type="button" class="ml-2 font-bold underline" @click="cargarPeriodos">Reintentar</button>
    </p>

    <p v-if="aviso" role="status" class="mb-4 rounded-xl bg-[#faedc8] px-4 py-3 text-sm font-semibold text-[#72520b]">
      {{ aviso }}
    </p>

    <div
      v-if="resultado"
      role="status"
      class="mb-5 rounded-2xl border border-[#b7d8c4] bg-[#f2fbf5] p-5"
    >
      <h2 class="m-0 text-base font-bold text-[#285d3b]">
        Cierre de {{ etiquetaNivelCierre(resultado.nivel) }} completado
      </h2>
      <p class="mt-1 text-sm text-[#285d3b]">
        Período {{ etiquetaPeriodo(resultado.periodoCerrado) }} →
        {{ etiquetaPeriodo(resultado.periodoActivado) }}
      </p>
      <ul class="mt-3 grid gap-2 text-sm text-[#233E47] sm:grid-cols-2 lg:grid-cols-3">
        <li><b>{{ resultado.promovidos }}</b> estudiantes promovidos</li>
        <li><b>{{ resultado.egresados }}</b> egresados</li>
        <li><b>{{ resultado.retenidos }}</b> repitientes retenidos</li>
        <li v-if="resultado.cruzados"><b>{{ resultado.cruzados }}</b> estudiantes del otro nivel</li>
        <li><b>{{ resultado.secciones }}</b> secciones creadas</li>
        <li><b>{{ resultado.asignaturas }}</b> asignaturas creadas</li>
      </ul>
      <p v-if="resultado.retenidos" class="mt-2 text-xs text-[#285d3b]">
        Los repitientes conservaron su grado y se les asignó una sección disponible;
        no se cuentan como promovidos ni egresados.
      </p>
      <ul v-if="resultado.advertencias.length" class="mt-3 list-disc pl-5 text-xs text-[#72520b]">
        <li v-for="(advertencia, indice) in resultado.advertencias" :key="indice">
          {{ advertencia }}
        </li>
      </ul>
    </div>

    <div class="grid gap-5 md:grid-cols-2">
      <section
        v-for="opcion in nivelesVisibles"
        :key="opcion.valor"
        class="flex flex-col rounded-2xl border border-[#e3e8ee] bg-white p-6 shadow-sm"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="m-0 text-lg font-bold text-[#1b2a47]">
              {{ opcion.etiqueta }}
            </h2>
            <p class="mt-1 text-sm text-[#4a5a63]">{{ opcion.descripcion }}</p>
          </div>
          <span
            class="rounded-full px-3 py-1 text-xs font-bold"
            :class="nivelCerrado(opcion.valor)
              ? 'bg-[#e4e7ee] text-[#5b6a72]'
              : 'bg-[#eef1fa] text-[#253d9f]'"
          >
            {{ nivelCerrado(opcion.valor) ? 'Cerrado' : 'En curso' }}
          </span>
        </div>

        <div class="mt-5 rounded-xl border border-[#d5dbe6] bg-[#f6f9fe] px-4 py-3">
          <p class="m-0 text-xs font-semibold text-[#5b6a72]">Período que cierra</p>
          <p class="m-0 text-lg font-bold text-[#1b2a47]">
            {{ cargando ? 'Cargando…' : etiquetaPeriodo(anioCierre(opcion.valor)) }}
          </p>
          <p class="mt-1 text-xs text-[#5b6a72]">
            Nuevo período: {{ etiquetaPeriodo(anioSiguiente(opcion.valor)) }}
          </p>
        </div>

        <p v-if="cierreReciente[opcion.valor]" class="mt-3 text-xs text-[#285d3b]">
          {{ cierreReciente[opcion.valor].origen === 'externo'
            ? 'El período ya estaba cerrado; se actualizó el estado:'
            : 'Cierre realizado en este navegador:' }}
          {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoCerrado) }} →
          {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoActivado) }}.
          El botón queda bloqueado para evitar un doble cierre.
        </p>

        <p v-if="!esAdministrador && nivelActual !== opcion.valor" class="mt-3 text-xs text-[#5b6a72]">
          Solo el coordinador de {{ etiquetaNivelCierre(opcion.valor) }} puede cerrar este nivel.
        </p>

        <button
          type="button"
          class="mt-auto min-h-11 rounded-xl bg-[#2c4a7a] px-4 pt-3 pb-3 text-sm font-bold text-white transition hover:bg-[#233d68] disabled:cursor-not-allowed disabled:opacity-50"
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

    <p class="mt-5 text-xs text-[#5b6a72]">
      Nivel de la sesión: {{ etiquetaNivel(nivelActual) || 'Todos los niveles' }}.
      El cierre no genera PDFs; los listados se descargan desde Gestión Académica.
    </p>

    <Teleport to="body">
      <div
        v-if="confirmacion.abierta"
        class="fixed inset-0 z-50 grid place-items-center bg-[#0f1f24]/60 p-4 font-sans"
        @keydown.esc="cancelarCierre"
      >
        <div
          role="alertdialog"
          aria-modal="true"
          aria-label="Confirmar cierre de año"
          class="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl bg-white shadow-2xl"
        >
          <div class="border-b border-[#e3e8ee] px-6 pb-4 pt-6">
            <h2 class="m-0 text-lg font-bold text-[#233E47]">
              Cerrar {{ etiquetaNivelCierre(confirmacion.nivel) }}
            </h2>
            <p class="mt-2 text-sm text-[#4a5a63]">
              Se cerrará el período
              <b>{{ etiquetaPeriodo(anioCierre(confirmacion.nivel)) }}</b>
              y se activará el
              <b>{{ etiquetaPeriodo(anioSiguiente(confirmacion.nivel)) }}.</b>
              Esta acción es definitiva y no se puede deshacer.
            </p>
          </div>

          <div class="flex-1 overflow-y-auto px-6 py-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="m-0 text-sm font-bold text-[#233E47]">Repitientes (opcional)</p>
                <p class="mt-0.5 text-xs text-[#5b6a72]">
                  Solo se muestran estudiantes activos de
                  {{ estudiantesTerminal.grado?.nombre || 'grado terminal' }}
                  del período {{ anioCierre(confirmacion.nivel) }}.
                </p>
              </div>
              <span class="rounded-full bg-[#eef1fa] px-3 py-1 text-xs font-bold text-[#253d9f]">
                {{ retenidos.length }} seleccionado(s)
              </span>
            </div>

            <input
              v-model="filtroEstudiante"
              type="search"
              placeholder="Buscar por nombre, cédula o sección"
              class="mt-3 w-full rounded-lg border border-[#c8cbd1] px-3 py-2 text-sm outline-none focus:border-[#2c4a7a]"
            />

            <p v-if="estudiantesTerminal.cargando" class="py-8 text-center text-sm text-[#5b6a72]">
              Cargando estudiantes…
            </p>
            <p v-else-if="estudiantesTerminal.error" role="alert" class="mt-3 rounded-lg bg-[#fbd5d2] px-3 py-2 text-sm font-semibold text-[#8a1c14]">
              {{ estudiantesTerminal.error }}
              <button
                type="button"
                class="ml-2 font-bold underline"
                @click="cargarEstudiantesTerminales(confirmacion.nivel)"
              >
                Reintentar
              </button>
            </p>
            <p v-else-if="!estudiantesFiltrados.length" class="py-8 text-center text-sm text-[#5b6a72]">
              {{ filtroEstudiante
                ? 'Ningún estudiante coincide con la búsqueda.'
                : 'No hay estudiantes activos en este grado para el período.' }}
            </p>
            <div v-else class="mt-3 max-h-64 divide-y divide-[#e3e8ee] overflow-y-auto rounded-xl border border-[#d5dbe6]">
              <label
                v-for="estudiante in estudiantesFiltrados"
                :key="estudiante.id"
                class="flex cursor-pointer items-center gap-3 px-3 py-2 hover:bg-[#f6f9fe]"
              >
                <input
                  v-model="retenidos"
                  type="checkbox"
                  :value="estudiante.id"
                  class="h-4 w-4 shrink-0 accent-[#2c4a7a]"
                />
                <span class="min-w-0 flex-1">
                  <span class="block truncate text-sm font-semibold text-[#233E47]">
                    {{ nombreCompleto(estudiante) }}
                  </span>
                  <span class="block text-xs text-[#5b6a72]">
                    {{ estudiante.cedula || '—' }} · Sección {{ estudiante.seccionLetra || '—' }}
                  </span>
                </span>
              </label>
            </div>

            <p class="mt-2 text-xs text-[#5b6a72]">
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
                <b class="text-[#233E47]">{{ anioCierre(confirmacion.nivel) }}</b>
              </span>
              <input
                v-model="textoConfirmacion"
                type="text"
                inputmode="numeric"
                :placeholder="String(anioCierre(confirmacion.nivel) || '')"
                class="mt-1 w-full rounded-lg border border-[#c8cbd1] px-3 py-2 text-sm outline-none focus:border-[#2c4a7a]"
              />
            </label>

            <p v-if="errorCierre" role="alert" class="mt-3 rounded-lg bg-[#fbd5d2] px-3 py-2 text-sm font-semibold text-[#8a1c14]">
              {{ errorCierre }}
            </p>

            <div class="mt-5 flex justify-end gap-3">
              <button
                type="button"
                class="min-h-10 rounded-lg border border-[#c8cbd1] bg-white px-4 text-sm font-semibold text-[#414752] hover:bg-[#f4f5f7]"
                :disabled="cerrando[confirmacion.nivel]"
                @click="cancelarCierre"
              >
                Cancelar
              </button>
              <button
                type="button"
                class="min-h-10 rounded-lg bg-[#b42318] px-4 text-sm font-bold text-white hover:bg-[#8f1c12] disabled:cursor-not-allowed disabled:opacity-60"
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
  </div>
</template>
