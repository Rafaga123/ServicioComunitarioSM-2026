<script setup>
import { computed, reactive, ref, watch } from 'vue'
import {
  ChevronDownIcon,
  InformationCircleIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import {
  sesion,
  etiquetaRol,
  etiquetaNivel,
  etiquetaEspecialidad,
  puedeAccederRuta,
} from '@/services/auth'
import { MODULO_GENERAL, MODULOS_AYUDA } from '@/content/ayuda'
import { card, inp, lbl, btnS, tag } from '@/components/gestion-academica/estilos'
import { norm } from '@/components/gestion-academica/helpers'

const filtroBusqueda = ref('')
const abiertos = reactive({})

const rol = computed(() => sesion.usuario?.rol ?? null)
const nivel = computed(() => sesion.usuario?.nivel ?? null)
const especialidad = computed(() => sesion.usuario?.especialidad ?? null)
const nombreRol = computed(() => etiquetaRol())
const nombreNivel = computed(() => etiquetaNivel() || 'Todos los niveles')
const nombreEspecialidad = computed(() => etiquetaEspecialidad())

// Un proceso puede limitarse por rol, especialidad y/o nivel. El
// administrador no tiene nivel (null), así que ve los procesos de ambos
// niveles. Si un proceso no declara la restricción, la ve todo el que tenga
// acceso al módulo.
const procesoVisible = (proceso) =>
  (!proceso.roles || proceso.roles.includes(rol.value)) &&
  (!proceso.especialidades || proceso.especialidades.includes(especialidad.value)) &&
  (!proceso.niveles || !nivel.value || proceso.niveles.includes(nivel.value))

const filtrarProcesos = (procesos) => procesos.filter(procesoVisible)

const modulosVisibles = computed(() => {
  const general = {
    ...MODULO_GENERAL,
    procesos: filtrarProcesos(MODULO_GENERAL.procesos),
  }

  const modulos = MODULOS_AYUDA
    .filter((modulo) => puedeAccederRuta(modulo.ruta))
    .map((modulo) => ({
      ...modulo,
      procesos: filtrarProcesos(modulo.procesos),
    }))
    .filter((modulo) => modulo.procesos.length)

  return general.procesos.length ? [general, ...modulos] : modulos
})

const terminoBusqueda = computed(() => norm(filtroBusqueda.value).trim())
const hayBusqueda = computed(() => terminoBusqueda.value !== '')

const coincideProceso = (proceso, termino) => {
  if (norm(proceso.titulo).includes(termino)) return true
  if (norm(proceso.resumen).includes(termino)) return true
  if (proceso.pasos?.some((paso) => norm(paso).includes(termino))) return true
  if (proceso.notas?.some((nota) => norm(nota).includes(termino))) return true
  return false
}

const modulosFiltrados = computed(() => {
  const termino = terminoBusqueda.value
  if (!termino) return modulosVisibles.value

  return modulosVisibles.value
    .map((modulo) => {
      if (norm(modulo.nombre).includes(termino) || norm(modulo.descripcion).includes(termino)) {
        return modulo
      }
      return {
        ...modulo,
        procesos: modulo.procesos.filter((proceso) => coincideProceso(proceso, termino)),
      }
    })
    .filter((modulo) => modulo.procesos.length)
})

const totalModulos = computed(
  () => modulosVisibles.value.filter((modulo) => modulo.id !== 'general').length,
)

const totalProcesosDisponibles = computed(() =>
  modulosVisibles.value.reduce((acc, modulo) => acc + modulo.procesos.length, 0),
)

const totalProcesosFiltrados = computed(() =>
  modulosFiltrados.value.reduce((acc, modulo) => acc + modulo.procesos.length, 0),
)

const plural = (cantidad, singular, pluralTexto) =>
  `${cantidad} ${cantidad === 1 ? singular : pluralTexto}`

// Abre el primer proceso de cada módulo por defecto y expande todas las
// coincidencias mientras exista un término de búsqueda activo.
watch(
  [modulosFiltrados, hayBusqueda],
  ([lista, buscando]) => {
    if (buscando) {
      lista.forEach((modulo) => {
        modulo.procesos.forEach((proceso) => {
          abiertos[proceso.id] = true
        })
      })
      return
    }

    lista.forEach((modulo) => {
      modulo.procesos.forEach((proceso, indice) => {
        if (!(proceso.id in abiertos)) {
          abiertos[proceso.id] = indice === 0
        }
      })
    })
  },
  { immediate: true },
)

const estaAbierto = (id) => Boolean(abiertos[id])

const alAlternar = (id, evento) => {
  abiertos[id] = Boolean(evento.target?.open)
}

const todosAbiertosEnModulo = (modulo) =>
  modulo.procesos.length > 0 && modulo.procesos.every((proceso) => Boolean(abiertos[proceso.id]))

const alternarTodosModulo = (modulo) => {
  const abrir = !todosAbiertosEnModulo(modulo)
  modulo.procesos.forEach((proceso) => {
    abiertos[proceso.id] = abrir
  })
}

const limpiarBusqueda = () => {
  filtroBusqueda.value = ''
  modulosVisibles.value.forEach((modulo) => {
    modulo.procesos.forEach((proceso, indice) => {
      abiertos[proceso.id] = indice === 0
    })
  })
}

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <main
    class="ayuda-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <!-- Cabecera institucional -->
      <header>
        <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
          Centro de ayuda
        </p>
        <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
          ¿Cómo funciona el sistema?
        </h1>
        <p class="mt-1.5 max-w-[75ch] text-[14px] leading-5 text-ink-soft">
          Esta guía explica en lenguaje sencillo cada módulo y cada proceso disponible. La
          información se adapta automáticamente a tu rol, mostrando únicamente las funciones a tu
          alcance.
        </p>
        <p class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
          <span>
            Rol: <span class="font-medium text-ink-soft">{{ nombreRol }}</span>
          </span>
          <span class="text-line" aria-hidden="true">·</span>
          <span>
            Nivel: <span class="font-medium text-ink-soft">{{ nombreNivel }}</span>
          </span>
          <template v-if="nombreEspecialidad">
            <span class="text-line" aria-hidden="true">·</span>
            <span>
              Especialidad:
              <span class="font-medium text-ink-soft">{{ nombreEspecialidad }}</span>
            </span>
          </template>
          <span class="text-line" aria-hidden="true">·</span>
          <span>
            <span class="font-data tabular-nums text-ink-soft">{{ totalModulos }}</span>
            {{ totalModulos === 1 ? 'módulo' : 'módulos' }} ·
            <span class="font-data tabular-nums text-ink-soft">
              {{ totalProcesosDisponibles }}
            </span>
            {{ totalProcesosDisponibles === 1 ? 'proceso' : 'procesos' }}
          </span>
        </p>
      </header>

      <!-- Barra de búsqueda -->
      <section :class="[card, 'mt-5 p-4 md:p-5']" aria-label="Buscar en la guía">
        <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div class="min-w-0 flex-1 max-w-[640px]">
            <label for="ayuda-buscar" :class="[lbl, 'mb-1.5']">
              Buscar proceso o tarea
            </label>
            <div class="relative">
              <MagnifyingGlassIcon
                class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
              <input
                id="ayuda-buscar"
                v-model="filtroBusqueda"
                type="search"
                autocomplete="off"
                spellcheck="false"
                placeholder="Ej: retardo, reporte conductual, horario, cierre de año, contraseña"
                class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                :class="inp"
              />
              <button
                v-if="filtroBusqueda"
                type="button"
                class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                :class="focoAnillo"
                aria-label="Limpiar búsqueda"
                @click="limpiarBusqueda"
              >
                <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
            <template v-if="hayBusqueda">
              <span class="font-data tabular-nums text-ink-soft">
                {{ totalProcesosFiltrados }}
              </span>
              {{ totalProcesosFiltrados === 1 ? 'proceso encontrado' : 'procesos encontrados' }}
            </template>
            <template v-else>
              Mostrando todos los procesos permitidos para tu cuenta
            </template>
          </p>
        </div>
      </section>

      <!-- Navegación rápida en móvil y tableta -->
      <nav
        v-if="modulosFiltrados.length"
        aria-label="Ir a un módulo de la ayuda"
        class="mt-4 flex flex-wrap gap-2 lg:hidden"
      >
        <a
          v-for="modulo in modulosFiltrados"
          :key="`nav-movil-${modulo.id}`"
          :href="`#modulo-${modulo.id}`"
          class="inline-flex items-center gap-1.5 rounded-tag border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink transition-colors hover:bg-surface-inset"
          :class="focoAnillo"
        >
          <span>{{ modulo.nombre }}</span>
          <span class="font-data text-[11px] tabular-nums text-ink-muted">
            {{ modulo.procesos.length }}
          </span>
        </a>
      </nav>

      <!-- Estado vacío por búsqueda -->
      <section
        v-if="!modulosFiltrados.length"
        :class="[card, 'mt-5 px-4 py-14']"
      >
        <div class="mx-auto max-w-[460px] text-center">
          <p class="text-[15px] font-semibold text-ink">
            Ningún proceso coincide con «{{ filtroBusqueda.trim() }}»
          </p>
          <p class="mt-1 text-[13px] leading-5 text-ink-muted">
            Prueba con otras palabras clave como «pase», «reporte», «estudiante», «PDF» o «sesión».
          </p>
          <button
            type="button"
            :class="[btnS, 'mt-4']"
            @click="limpiarBusqueda"
          >
            Limpiar búsqueda
          </button>
        </div>
      </section>

      <!-- Cuerpo principal: índice lateral + módulos -->
      <div
        v-else
        class="mt-5 grid gap-5 lg:grid-cols-[248px_minmax(0,1fr)] lg:items-start"
      >
        <!-- Índice lateral fijo en escritorio -->
        <aside class="hidden lg:sticky lg:top-6 lg:block">
          <nav :class="[card, 'overflow-hidden']" aria-label="Índice de módulos">
            <div class="border-b border-line bg-surface-head px-4 py-2.5">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Módulos disponibles
              </p>
            </div>
            <ul class="divide-y divide-line-soft">
              <li v-for="modulo in modulosFiltrados" :key="`nav-desk-${modulo.id}`">
                <a
                  :href="`#modulo-${modulo.id}`"
                  class="flex items-center justify-between gap-2 px-4 py-2.5 text-[13px] font-medium text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                >
                  <span class="truncate">{{ modulo.nombre }}</span>
                  <span
                    class="shrink-0 rounded-tag border border-line bg-surface-inset px-1.5 py-0.5 font-data text-[11px] tabular-nums text-ink-muted"
                  >
                    {{ modulo.procesos.length }}
                  </span>
                </a>
              </li>
            </ul>
          </nav>
        </aside>

        <!-- Listado de módulos y procesos -->
        <div class="min-w-0 space-y-5">
          <section
            v-for="modulo in modulosFiltrados"
            :id="`modulo-${modulo.id}`"
            :key="modulo.id"
            :class="[card, 'scroll-mt-6 overflow-hidden']"
          >
            <!-- Cabecera de módulo -->
            <header class="border-b border-line bg-surface-head px-5 py-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex flex-wrap items-center gap-2.5">
                  <h2 class="text-[16px] font-semibold text-ink">
                    {{ modulo.nombre }}
                  </h2>
                  <span :class="[tag, 'font-data tabular-nums']">
                    {{ plural(modulo.procesos.length, 'proceso', 'procesos') }}
                  </span>
                </div>

                <button
                  v-if="modulo.procesos.length > 1 && !hayBusqueda"
                  type="button"
                  class="rounded-tag px-2 py-1 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
                  :class="focoAnillo"
                  @click="alternarTodosModulo(modulo)"
                >
                  {{ todosAbiertosEnModulo(modulo) ? 'Contraer todos' : 'Expandir todos' }}
                </button>
              </div>
              <p class="mt-1 text-[13px] leading-5 text-ink-soft">
                {{ modulo.descripcion }}
              </p>
            </header>

            <!-- Procesos del módulo -->
            <div class="divide-y divide-line-soft">
              <details
                v-for="(proceso, indice) in modulo.procesos"
                :key="proceso.id"
                class="ayuda-proceso"
                :open="estaAbierto(proceso.id)"
                @toggle="alAlternar(proceso.id, $event)"
              >
                <summary
                  class="flex cursor-pointer list-none items-start gap-3.5 px-5 py-4 transition-colors hover:bg-surface-inset focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent-focus"
                >
                  <span
                    class="mt-0.5 inline-flex h-6 min-w-[1.75rem] shrink-0 items-center justify-center rounded-tag border border-line bg-surface-inset px-1.5 font-data text-[12px] font-semibold tabular-nums text-ink-soft"
                    aria-hidden="true"
                  >
                    {{ String(indice + 1).padStart(2, '0') }}
                  </span>

                  <span class="min-w-0 flex-1">
                    <span class="block text-[15px] font-semibold leading-6 text-ink">
                      {{ proceso.titulo }}
                    </span>
                    <span class="mt-0.5 block text-[13px] leading-5 text-ink-soft">
                      {{ proceso.resumen }}
                    </span>
                  </span>

                  <ChevronDownIcon
                    class="ayuda-chevron mt-1 h-4 w-4 shrink-0 text-ink-muted transition-transform duration-150"
                    aria-hidden="true"
                  />
                </summary>

                <div class="border-t border-line-soft bg-surface-inset/50 px-5 py-4 sm:pl-[3.375rem]">
                  <h3 class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Paso a paso
                  </h3>

                  <ol class="mt-2.5 space-y-2.5">
                    <li
                      v-for="(paso, numero) in proceso.pasos"
                      :key="`${proceso.id}-paso-${numero}`"
                      class="flex items-start gap-2.5"
                    >
                      <span
                        class="mt-0.5 w-5 shrink-0 font-data text-[12px] font-semibold tabular-nums text-accent"
                        aria-hidden="true"
                      >
                        {{ numero + 1 }}.
                      </span>
                      <p class="text-[14px] leading-6 text-ink">
                        {{ paso }}
                      </p>
                    </li>
                  </ol>

                  <div
                    v-if="proceso.notas?.length"
                    class="mt-4 rounded-r-tag border-l-[3px] border-accent bg-surface-inset px-4 py-3"
                  >
                    <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-soft">
                      Ten en cuenta
                    </p>
                    <ul class="mt-2 space-y-1.5">
                      <li
                        v-for="(nota, numero) in proceso.notas"
                        :key="`${proceso.id}-nota-${numero}`"
                        class="flex items-start gap-2 text-[13px] leading-5 text-ink-soft"
                      >
                        <InformationCircleIcon
                          class="mt-0.5 h-4 w-4 shrink-0 text-accent"
                          aria-hidden="true"
                        />
                        <span>{{ nota }}</span>
                      </li>
                    </ul>
                  </div>
                </div>
              </details>
            </div>
          </section>

          <!-- Pie operativo -->
          <footer
            class="flex items-start gap-2.5 rounded-ctl border border-line bg-surface px-4 py-3.5 text-[13px] leading-5 text-ink-soft"
          >
            <InformationCircleIcon
              class="mt-0.5 h-[18px] w-[18px] shrink-0 text-ink-muted"
              aria-hidden="true"
            />
            <p>
              <strong class="font-semibold text-ink">¿No encuentras lo que buscas?</strong>
              Pide apoyo al administrador del sistema e indica el módulo y la tarea que necesitas
              realizar. Si un botón o un módulo no aparece en tu cuenta, es porque tu rol no tiene
              permiso para usarlo.
            </p>
          </footer>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
.ayuda-proceso > summary::-webkit-details-marker {
  display: none;
}

.ayuda-proceso[open] .ayuda-chevron {
  transform: rotate(180deg);
}

.ayuda-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.ayuda-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.ayuda-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.ayuda-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.ayuda-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.ayuda-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>