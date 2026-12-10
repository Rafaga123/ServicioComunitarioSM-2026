<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import {
  MagnifyingGlassIcon,
  ArrowPathIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import { useRecursoPaginado } from '@/composables/useRecursoPaginado'
import {
  listarAuditorias,
  MODULOS_AUDITORIA,
  ACCIONES_AUDITORIA,
} from '@/services/auditorias'

const POR_PAGINA = 10

// Los filtros los aplica el backend (ilike en usuario/módulo/acción y fecha
// exacta). El campo de usuario se retrasa para no pedir una página por tecla;
// módulo, acción y fecha son elecciones sin ambigüedad y recargan al instante.
const filtroUsuario = ref('')
const filtroModulo = ref('')
const filtroAccion = ref('')
const filtroFecha = ref('')
const datos = reactive({ auditorias: [] })
const actualizadoA = ref('')
const busquedaRef = ref(null)

const enfocarBusqueda = () => {
  if (window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => busquedaRef.value?.focus())
  }
}

const hoyIso = () => {
  const d = new Date()
  const yyyy = d.getFullYear()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${yyyy}-${mm}-${dd}`
}
const ayerIso = () => {
  const d = new Date()
  d.setDate(d.getDate() - 1)
  const yyyy = d.getFullYear()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${yyyy}-${mm}-${dd}`
}
const maxFecha = hoyIso()

const filtrosActuales = () => ({
  usuario: filtroUsuario.value.trim() || undefined,
  modulo: filtroModulo.value || undefined,
  accion: filtroAccion.value || undefined,
  fecha: filtroFecha.value || undefined,
})

const auditorias = useRecursoPaginado({
  listar: (args) => listarAuditorias({ ...args, ...filtrosActuales() }),
  asignar: (items) => {
    datos.auditorias = items
  },
  porDefecto: POR_PAGINA,
})
const api = auditorias.estado

const cantidadFiltros = computed(
  () =>
    [filtroUsuario.value.trim(), filtroModulo.value, filtroAccion.value, filtroFecha.value].filter(
      Boolean,
    ).length,
)
const hayFiltros = computed(() => cantidadFiltros.value > 0)

let suspendiendo = false
const limpiarUsuario = () => {
  filtroUsuario.value = ''
  nextTick(() => busquedaRef.value?.focus())
}

const limpiarFiltros = () => {
  clearTimeout(temporizadorFiltros)
  suspendiendo = true
  filtroUsuario.value = ''
  filtroModulo.value = ''
  filtroAccion.value = ''
  filtroFecha.value = ''
  // Libera el flag después del flush de watchers para que el cambio masivo no
  // dispare recargas intermedias; la recarga se hace una sola vez.
  setTimeout(() => {
    suspendiendo = false
  }, 0)
  recargar(1)
  enfocarBusqueda()
}

let temporizadorFiltros
const programarRecarga = () => {
  if (suspendiendo) return
  clearTimeout(temporizadorFiltros)
  temporizadorFiltros = setTimeout(() => recargar(1), 300)
}

watch(filtroUsuario, programarRecarga)
watch([filtroModulo, filtroAccion, filtroFecha], () => {
  if (suspendiendo) return
  clearTimeout(temporizadorFiltros)
  recargar(1)
})
watch(
  () => api.size,
  () => {
    clearTimeout(temporizadorFiltros)
    recargar(1)
  },
)

const marcarActualizado = () => {
  actualizadoA.value = new Intl.DateTimeFormat('es-VE', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  }).format(new Date())
}

const recargar = async (pagina = 1) => {
  await auditorias.cargar(pagina)
  if (!api.error) marcarActualizado()
}
onMounted(() => {
  recargar(1)
  enfocarBusqueda()
})

const totalPaginas = computed(() => Math.max(1, Math.ceil(api.total / api.size)))
const pg = computed(() => Math.min(Math.max(1, api.page), totalPaginas.value))
const desde = computed(() => (api.total ? (pg.value - 1) * api.size + 1 : 0))
const hasta = computed(() => Math.min(pg.value * api.size, api.total))
const cargandoInicial = computed(() => api.loading && !datos.auditorias.length)

const irPagina = (n) => {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  if (destino !== api.page) {
    recargar(destino)
    nextTick(() => {
      document.getElementById('aud-tabla')?.scrollIntoView({ block: 'nearest' })
    })
  }
}

const paginas = computed(() => {
  const total = totalPaginas.value
  const actual = pg.value
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1)

  const numeros = new Set([1, total, actual - 1, actual, actual + 1])
  if (actual <= 4) [2, 3, 4, 5].forEach((n) => numeros.add(n))
  if (actual >= total - 3) [total - 4, total - 3, total - 2, total - 1].forEach((n) => numeros.add(n))

  const ordenados = [...numeros].filter((n) => n >= 1 && n <= total).sort((a, b) => a - b)
  return ordenados.flatMap((n, i) => (i && n - ordenados[i - 1] > 1 ? ['…', n] : [n]))
})

const fmtCompleto = new Intl.DateTimeFormat('es-VE', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})
const fmtDia = new Intl.DateTimeFormat('es-VE', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
})
const fmtHora = new Intl.DateTimeFormat('es-VE', {
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

const formatearFecha = (iso) => {
  if (!iso) return '—'
  const fecha = new Date(iso)
  if (Number.isNaN(fecha.getTime())) return iso
  return fmtCompleto.format(fecha)
}

const partesFecha = (iso) => {
  if (!iso) return { fecha: '—', hora: '' }
  const fecha = new Date(iso)
  if (Number.isNaN(fecha.getTime())) return { fecha: iso, hora: '' }
  return {
    fecha: fmtDia.format(fecha).replace('.', ''),
    hora: fmtHora.format(fecha),
  }
}

const filas = computed(() =>
  datos.auditorias.map((log, index) => ({
    ...log,
    numero: (pg.value - 1) * api.size + index + 1,
    fecha: partesFecha(log.fechaCreacion),
  })),
)

const esDestructiva = (accion) => {
  if (!accion) return false
  const texto = accion.toUpperCase()
  return texto.startsWith('ELIMINAR') || texto.startsWith('QUITAR')
}

const aplicarFechaPreset = (iso) => {
  filtroFecha.value = iso && filtroFecha.value === iso ? '' : iso
}

const estadoVacioTitulo = computed(() =>
  hayFiltros.value ? 'No hay registros para estos filtros' : 'Aún no hay registros de auditoría',
)
const estadoVacioDetalle = computed(() =>
  hayFiltros.value
    ? 'Prueba ampliar la fecha, quitar un filtro o escribir solo una parte del nombre.'
    : 'Las acciones del sistema aparecerán aquí cuando se registren.',
)

const anchosEsqueleto = ['w-6', 'w-28', 'w-24', 'w-20', 'w-24', 'w-full max-w-[320px]']
const claseCampo =
  'h-10 w-full rounded-ctl border border-line-field bg-surface text-[15px] text-ink transition-colors placeholder:text-ink-muted focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus'
const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'

onBeforeUnmount(() => {
  clearTimeout(temporizadorFiltros)
})
</script>

<template>
  <div
    class="auditoria-planilla -m-6 min-h-[calc(100dvh-4rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <header class="flex flex-wrap items-start justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Auditoría
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            Historial de auditoría
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <span>
              <span class="font-data tabular-nums text-ink-soft">{{ api.total }}</span>
              {{ api.total === 1 ? 'registro' : 'registros' }}
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span v-if="hayFiltros">
              <span class="font-data tabular-nums text-ink-soft">{{ cantidadFiltros }}</span>
              {{ cantidadFiltros === 1 ? 'filtro activo' : 'filtros activos' }}
            </span>
            <span v-else>Todas las fechas</span>
            <span class="text-line" aria-hidden="true">·</span>
            <span>
              {{ actualizadoA ? 'Actualizado' : 'Sin actualizar' }}
              <span v-if="actualizadoA" class="font-data tabular-nums text-ink-soft">
                {{ actualizadoA }}
              </span>
            </span>
          </p>
        </div>

        <button
          type="button"
          class="ml-auto inline-flex h-10 shrink-0 items-center justify-center gap-2 rounded-ctl border border-line-field bg-surface px-3.5 text-[15px] font-medium text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-50"
          :class="focoAnillo"
          :disabled="api.loading"
          @click="recargar(pg)"
        >
          <ArrowPathIcon
            class="h-[18px] w-[18px]"
            :class="{ 'animate-spin motion-reduce:animate-none': api.loading }"
            aria-hidden="true"
          />
          <span class="hidden sm:inline">{{ api.loading ? 'Cargando…' : 'Actualizar' }}</span>
          <span class="sr-only sm:hidden">
            {{ api.loading ? 'Cargando auditoría' : 'Actualizar auditoría' }}
          </span>
        </button>
      </header>

      <div
        v-if="api.error && datos.auditorias.length"
        role="alert"
        class="mt-4 flex flex-wrap items-start justify-between gap-3 rounded-r-sm border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] leading-5 text-error"
      >
        <p><span class="font-semibold">Error de consulta.</span> {{ api.error }}</p>
        <button
          type="button"
          class="shrink-0 text-[13px] font-semibold underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-error"
          @click="recargar(pg)"
        >
          Reintentar
        </button>
      </div>

      <section
        class="mt-5 rounded-ctl border border-line bg-surface"
        aria-label="Consulta del historial de auditoría"
      >
        <div class="p-4 md:p-5">
          <div
            class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(260px,1fr)_180px_200px_190px] xl:items-end"
          >
            <div class="min-w-0">
              <label
                for="aud-usuario"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Usuario
              </label>
              <div class="relative">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="aud-usuario"
                  ref="busquedaRef"
                  v-model="filtroUsuario"
                  type="search"
                  class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                  :class="claseCampo"
                  placeholder="Nombre o parte del usuario"
                  autocomplete="off"
                  spellcheck="false"
                />
                <button
                  v-if="filtroUsuario"
                  type="button"
                  class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                  aria-label="Borrar el filtro de usuario"
                  @click="limpiarUsuario"
                >
                  <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>

            <div class="min-w-0">
              <label
                for="aud-modulo"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Módulo
              </label>
              <div class="relative">
                <select
                  id="aud-modulo"
                  v-model="filtroModulo"
                  class="appearance-none pl-3 pr-9"
                  :class="claseCampo"
                >
                  <option value="">Todos los módulos</option>
                  <option v-for="modulo in MODULOS_AUDITORIA" :key="modulo" :value="modulo">
                    {{ modulo }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label
                for="aud-accion"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Acción
              </label>
              <div class="relative">
                <select
                  id="aud-accion"
                  v-model="filtroAccion"
                  class="appearance-none pl-3 pr-9"
                  :class="claseCampo"
                >
                  <option value="">Todas las acciones</option>
                  <option v-for="accion in ACCIONES_AUDITORIA" :key="accion" :value="accion">
                    {{ accion }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label
                for="aud-fecha"
                class="mb-1.5 block text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
              >
                Fecha exacta
              </label>
              <input
                id="aud-fecha"
                v-model="filtroFecha"
                type="date"
                class="px-3 [color-scheme:light]"
                :class="claseCampo"
                :max="maxFecha"
              />
            </div>
          </div>

          <div
            class="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-line-soft pt-3"
          >
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="mr-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted"
              >
                Fecha rápida
              </span>
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2 text-[12px] font-medium transition-colors"
                :class="[
                  focoAnillo,
                  filtroFecha === maxFecha
                    ? 'bg-accent-soft font-semibold text-accent'
                    : 'text-ink-muted hover:bg-surface-inset hover:text-ink',
                ]"
                :aria-pressed="filtroFecha === maxFecha"
                @click="aplicarFechaPreset(maxFecha)"
              >
                Hoy
              </button>
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2 text-[12px] font-medium transition-colors"
                :class="[
                  focoAnillo,
                  filtroFecha === ayerIso()
                    ? 'bg-accent-soft font-semibold text-accent'
                    : 'text-ink-muted hover:bg-surface-inset hover:text-ink',
                ]"
                :aria-pressed="filtroFecha === ayerIso()"
                @click="aplicarFechaPreset(ayerIso())"
              >
                Ayer
              </button>
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2 text-[12px] font-medium transition-colors"
                :class="[
                  focoAnillo,
                  !filtroFecha
                    ? 'bg-accent-soft font-semibold text-accent'
                    : 'text-ink-muted hover:bg-surface-inset hover:text-ink',
                ]"
                :aria-pressed="!filtroFecha"
                @click="aplicarFechaPreset('')"
              >
                Cualquier fecha
              </button>
            </div>

            <div v-if="hayFiltros" class="ml-auto flex flex-wrap items-center gap-2">
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
                :class="focoAnillo"
                @click="limpiarFiltros"
              >
                Limpiar filtros
              </button>
            </div>
          </div>
        </div>

        <div
          class="flex flex-wrap items-center justify-between gap-2 border-y border-line-soft bg-surface-inset px-4 py-2 md:px-5"
        >
          <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
            <span v-if="api.loading && datos.auditorias.length" class="font-medium text-ink">
              Actualizando…
            </span>
            <span v-else-if="api.loading" class="font-medium text-ink">Cargando registros…</span>
            <span v-else-if="api.total">
              Mostrando
              <span class="font-data tabular-nums text-ink-soft">{{ desde }}–{{ hasta }}</span>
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

        <p class="border-b border-line-soft px-4 py-1.5 text-[11px] text-ink-muted md:px-5 xl:hidden">
          Desliza horizontalmente para ver todas las columnas.
        </p>

        <div
          id="aud-tabla"
          class="overflow-auto xl:max-h-[calc(100dvh-23rem)]"
          :aria-busy="api.loading"
        >
          <table class="w-full min-w-[940px] table-fixed border-collapse text-left">
            <caption class="sr-only">
              Registros de auditoría ordenados del más reciente al más antiguo. Columnas: número,
              fecha y hora, usuario, acción, módulo y detalle.
            </caption>
            <colgroup>
              <col class="w-[48px]" />
              <col class="w-[165px]" />
              <col class="w-[170px]" />
              <col class="w-[165px]" />
              <col class="w-[160px]" />
              <col />
            </colgroup>
            <thead>
              <tr>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-right text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  N.º
                </th>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Fecha y hora
                </th>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Usuario
                </th>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Acción
                </th>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Módulo
                </th>
                <th
                  scope="col"
                  class="sticky top-0 z-10 border-b border-line bg-surface-head px-3 py-2.5 text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
                >
                  Detalle
                </th>
              </tr>
            </thead>

            <tbody v-if="cargandoInicial" aria-hidden="true">
              <tr v-for="fila in 8" :key="fila" class="border-b border-line-soft">
                <td v-for="col in 6" :key="col" class="px-3 py-[15px]">
                  <div
                    class="h-3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"
                    :class="[anchosEsqueleto[col - 1], col === 1 ? 'ml-auto' : '']"
                  ></div>
                </td>
              </tr>
            </tbody>

            <tbody v-else class="[&>tr:last-child>td]:border-b-0">
              <tr
                v-for="fila in filas"
                :key="fila.id"
                class="transition-colors hover:bg-surface-inset"
              >
                <td
                  class="border-b border-line-soft px-3 py-3 text-right align-top font-data text-[12px] tabular-nums text-ink-muted"
                >
                  {{ fila.numero }}
                </td>
                <td class="whitespace-nowrap border-b border-line-soft px-3 py-3 align-top">
                  <span class="font-data text-[13px] tabular-nums text-ink">
                    {{ fila.fecha.fecha }}
                  </span>
                  <span class="ml-2 font-data text-[12px] tabular-nums text-ink-muted">
                    {{ fila.fecha.hora }}
                  </span>
                </td>
                <td class="overflow-hidden border-b border-line-soft px-3 py-3 align-top">
                  <span
                    v-if="fila.usuario"
                    class="block truncate text-[14px] font-medium leading-5 text-ink"
                    :title="fila.usuario"
                  >
                    {{ fila.usuario }}
                  </span>
                  <span v-else class="text-ink-muted">—</span>
                </td>
                <td class="whitespace-nowrap border-b border-line-soft px-3 py-3 align-top">
                  <template v-if="fila.accion">
                    <span
                      v-if="esDestructiva(fila.accion)"
                      class="inline-flex rounded-tag bg-error-soft px-2 py-0.5 text-[12px] font-semibold text-error"
                    >
                      {{ fila.accion }}
                    </span>
                    <span v-else class="text-[12px] font-semibold text-ink-soft">
                      {{ fila.accion }}
                    </span>
                  </template>
                  <span v-else class="text-ink-muted">—</span>
                </td>
                <td class="overflow-hidden border-b border-line-soft px-3 py-3 align-top">
                  <span
                    class="block truncate text-[12px] font-medium tracking-[0.02em] text-ink-soft"
                    :title="fila.modulo"
                  >
                    {{ fila.modulo || '—' }}
                  </span>
                </td>
                <td class="border-b border-line-soft px-3 py-3 align-top">
                  <p class="max-w-[72ch] text-[14px] leading-5 text-ink-soft">
                    {{ fila.descripcion || '—' }}
                  </p>
                </td>
              </tr>

              <tr v-if="api.error && !datos.auditorias.length">
                <td colspan="6" class="px-4 py-14">
                  <div class="mx-auto max-w-[480px] text-center">
                    <p class="text-[15px] font-semibold text-ink">No se pudo cargar el historial</p>
                    <p class="mt-1 text-[13px] leading-5 text-ink-muted">
                      Revisa la conexión y vuelve a intentar la consulta.
                    </p>
                    <button
                      type="button"
                      class="mt-4 inline-flex h-10 items-center rounded-tag border border-line-field bg-surface px-3.5 text-[13px] font-semibold text-ink transition-colors hover:bg-surface-inset"
                      :class="focoAnillo"
                      @click="recargar(pg)"
                    >
                      Reintentar
                    </button>
                  </div>
                </td>
              </tr>

              <tr v-else-if="!datos.auditorias.length">
                <td colspan="6" class="px-4 py-14">
                  <div class="mx-auto max-w-[480px] text-center">
                    <p class="text-[15px] font-semibold text-ink">{{ estadoVacioTitulo }}</p>
                    <p class="mt-1 text-[13px] leading-5 text-ink-muted">
                      {{ estadoVacioDetalle }}
                    </p>
                    <button
                      v-if="hayFiltros"
                      type="button"
                      class="mt-4 inline-flex h-10 items-center rounded-tag border border-line-field bg-surface px-3.5 text-[13px] font-semibold text-ink transition-colors hover:bg-surface-inset"
                      :class="focoAnillo"
                      @click="limpiarFiltros"
                    >
                      Limpiar filtros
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
            Página {{ pg }} de {{ totalPaginas }}
          </p>

          <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
            <nav class="flex items-center gap-1" aria-label="Paginación de la auditoría">
              <button
                type="button"
                class="inline-flex h-10 w-10 items-center justify-center rounded-tag border border-line-field bg-surface text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-40"
                :class="focoAnillo"
                :disabled="pg === 1 || api.loading"
                aria-label="Página anterior"
                @click="irPagina(pg - 1)"
              >
                <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
              </button>

              <template v-for="(p, i) in paginas" :key="typeof p === 'number' ? `p-${p}` : `gap-${i}`">
                <span
                  v-if="p === '…'"
                  class="hidden h-10 w-6 items-center justify-center text-[12px] text-ink-muted sm:inline-flex"
                  aria-hidden="true"
                  >…</span
                >
                <button
                  v-else
                  type="button"
                  class="hidden h-10 min-w-10 items-center justify-center rounded-tag border px-2 font-data text-[12px] tabular-nums transition-colors sm:inline-flex"
                  :class="[
                    focoAnillo,
                    p === pg
                      ? 'border-shell bg-shell font-semibold text-surface'
                      : 'border-line-field bg-surface text-ink hover:bg-surface-inset',
                  ]"
                  :aria-label="`Ir a la página ${p}`"
                  :aria-current="p === pg ? 'page' : undefined"
                  @click="irPagina(p)"
                >
                  {{ p }}
                </button>
              </template>

              <button
                type="button"
                class="inline-flex h-10 w-10 items-center justify-center rounded-tag border border-line-field bg-surface text-ink transition-colors hover:bg-surface-inset disabled:cursor-not-allowed disabled:opacity-40"
                :class="focoAnillo"
                :disabled="pg === totalPaginas || api.loading"
                aria-label="Página siguiente"
                @click="irPagina(pg + 1)"
              >
                <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </nav>
          </div>
        </footer>      </section>
    </div>
  </div>
</template>




