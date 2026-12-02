<script setup>
import { computed } from 'vue'
import {
  AcademicCapIcon,
  ArrowPathIcon,
  ChevronDownIcon,
  ClockIcon,
  DocumentTextIcon,
  InformationCircleIcon,
  KeyIcon,
  ShieldCheckIcon,
  Squares2X2Icon,
  UsersIcon,
} from '@heroicons/vue/24/outline'
import {
  sesion,
  etiquetaRol,
  etiquetaNivel,
  etiquetaEspecialidad,
  puedeAccederRuta,
} from '@/services/auth'
import { MODULO_GENERAL, MODULOS_AYUDA } from '@/content/ayuda'

const ICONOS = {
  general: KeyIcon,
  dashboard: Squares2X2Icon,
  pases: ClockIcon,
  reportes: DocumentTextIcon,
  'gestion-academica': AcademicCapIcon,
  promocion: ArrowPathIcon,
  usuarios: UsersIcon,
  auditorias: ShieldCheckIcon,
}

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

  return [general, ...modulos]
})

const totalModulos = computed(
  () => modulosVisibles.value.filter((modulo) => modulo.id !== 'general').length,
)

const iconoDe = (modulo) => ICONOS[modulo.id] ?? DocumentTextIcon

const plural = (cantidad, singular, plural) =>
  `${cantidad} ${cantidad === 1 ? singular : plural}`
</script>

<template>
  <div class="mx-auto flex w-full max-w-[1120px] flex-col gap-7 text-[#1b2a2f]">
    <header
      class="relative overflow-hidden rounded-[28px] border border-white/70 bg-white/90 p-6 shadow-[0_20px_60px_-38px_rgba(35,62,71,0.55)] sm:p-8"
    >
      <div
        class="pointer-events-none absolute -right-14 -top-20 h-52 w-52 rounded-full bg-[#dbeafe]/80 blur-2xl"
        aria-hidden="true"
      ></div>
      <div
        class="pointer-events-none absolute -bottom-24 left-1/3 h-52 w-52 rounded-full bg-[#e0e7ff]/80 blur-3xl"
        aria-hidden="true"
      ></div>

      <div class="relative">
        <p class="text-[11px] font-bold uppercase tracking-[0.18em] text-[#3454c5]">
          Centro de ayuda
        </p>
        <h1 class="mt-2 text-3xl font-extrabold leading-tight tracking-[-0.02em] text-[#233E47] sm:text-4xl">
          ¿Cómo funciona el sistema?
        </h1>
        <p class="mt-3 max-w-3xl text-sm leading-6 text-[#4a5a63] sm:text-base sm:leading-7">
          Esta guía explica, en lenguaje sencillo, cada módulo y cada proceso que
          puedes usar. La información se adapta automáticamente a tu rol, así que
          solo verás lo que realmente está a tu alcance.
        </p>

        <div class="mt-5 flex flex-wrap items-center gap-2">
          <span class="inline-flex items-center gap-1.5 rounded-full border border-[#c7d7ef] bg-[#eef4ff] px-3 py-1 text-xs font-bold text-[#233E47]">
            <span class="h-1.5 w-1.5 rounded-full bg-[#3454c5]" aria-hidden="true"></span>
            Rol: {{ nombreRol }}
          </span>
          <span class="rounded-full border border-[#d5dbe6] bg-white px-3 py-1 text-xs font-semibold text-[#4a5a63]">
            Nivel: {{ nombreNivel }}
          </span>
          <span
            v-if="nombreEspecialidad"
            class="rounded-full border border-[#d5dbe6] bg-white px-3 py-1 text-xs font-semibold text-[#4a5a63]"
          >
            Especialidad: {{ nombreEspecialidad }}
          </span>
          <span class="rounded-full border border-[#d5dbe6] bg-white px-3 py-1 text-xs font-semibold text-[#4a5a63]">
            {{ plural(totalModulos, 'módulo disponible', 'módulos disponibles') }}
          </span>
        </div>
      </div>
    </header>

    <nav aria-label="Ir a un módulo de la ayuda" class="flex flex-wrap gap-2">
      <a
        v-for="modulo in modulosVisibles"
        :key="`nav-${modulo.id}`"
        :href="`#modulo-${modulo.id}`"
        class="rounded-full border border-[#d5dbe6] bg-white/90 px-3.5 py-2 text-xs font-bold text-[#233E47] transition hover:border-[#91a5c9] hover:bg-[#eef4ff] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#3454c5]"
      >
        {{ modulo.nombre }}
      </a>
    </nav>

    <section
      v-for="modulo in modulosVisibles"
      :id="`modulo-${modulo.id}`"
      :key="modulo.id"
      class="scroll-mt-6 space-y-3"
    >
      <header
        class="flex flex-col gap-3 rounded-2xl border border-white/70 bg-white/90 p-5 shadow-[0_14px_38px_-30px_rgba(35,62,71,0.5)] sm:flex-row sm:items-start sm:p-6"
      >
        <span
          class="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-[#eef4ff] text-[#233E47] ring-1 ring-inset ring-[#c7d7ef]"
        >
          <component :is="iconoDe(modulo)" class="h-6 w-6" aria-hidden="true" />
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="text-xl font-extrabold tracking-[-0.01em] text-[#233E47]">
              {{ modulo.nombre }}
            </h2>
            <span class="rounded-full bg-[#ccd5ae]/60 px-2.5 py-0.5 text-xs font-bold text-[#233E47]">
              {{ plural(modulo.procesos.length, 'proceso', 'procesos') }}
            </span>
          </div>
          <p class="mt-1 text-sm leading-6 text-[#4a5a63]">
            {{ modulo.descripcion }}
          </p>
        </div>
      </header>

      <div class="space-y-3">
        <details
          v-for="(proceso, indice) in modulo.procesos"
          :key="proceso.id"
          class="ayuda-proceso group overflow-hidden rounded-2xl border border-[#d5dbe6] bg-white/90 shadow-[0_10px_26px_-24px_rgba(35,62,71,0.55)]"
          :open="indice === 0"
        >
          <summary
            class="flex cursor-pointer list-none items-start gap-3 p-4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#3454c5] sm:p-5"
          >
            <span
              class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#233E47] text-sm font-extrabold text-white"
              aria-hidden="true"
            >
              {{ indice + 1 }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block text-base font-bold leading-6 text-[#233E47]">
                {{ proceso.titulo }}
              </span>
              <span class="mt-1 block text-sm leading-6 text-[#4a5a63]">
                {{ proceso.resumen }}
              </span>
            </span>
            <ChevronDownIcon
              class="ayuda-chevron mt-1 h-5 w-5 shrink-0 text-[#5b6a72] transition-transform duration-200"
              aria-hidden="true"
            />
          </summary>

          <div class="border-t border-[#e3e8ee] bg-[#f8fbff] px-4 pb-5 pt-4 sm:px-5">
            <h3 class="text-[11px] font-bold uppercase tracking-[0.16em] text-[#3454c5]">
              Paso a paso
            </h3>
            <ol class="mt-3 space-y-3">
              <li
                v-for="(paso, numero) in proceso.pasos"
                :key="`${proceso.id}-paso-${numero}`"
                class="flex gap-3"
              >
                <span
                  class="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-white text-xs font-extrabold text-[#3454c5] ring-1 ring-inset ring-[#c7d7ef]"
                  aria-hidden="true"
                >
                  {{ numero + 1 }}
                </span>
                <p class="text-sm leading-6 text-[#34434b]">
                  {{ paso }}
                </p>
              </li>
            </ol>

            <div
              v-if="proceso.notas?.length"
              class="mt-4 rounded-xl border border-[#dbe6f6] bg-white px-4 py-3.5"
            >
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-[#233E47]">
                Ten en cuenta
              </p>
              <ul class="mt-2 space-y-2">
                <li
                  v-for="(nota, numero) in proceso.notas"
                  :key="`${proceso.id}-nota-${numero}`"
                  class="flex gap-2 text-sm leading-6 text-[#4a5a63]"
                >
                  <InformationCircleIcon
                    class="mt-1 h-4 w-4 shrink-0 text-[#3454c5]"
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

    <footer
      class="rounded-2xl border border-[#d5dbe6] bg-white/80 px-5 py-4 text-sm leading-6 text-[#4a5a63]"
    >
      <p>
        <strong class="text-[#233E47]">¿No encuentras lo que buscas?</strong>
        Pide apoyo al administrador del sistema e indica el módulo y la tarea que
        necesitas realizar. Si un botón o un módulo no aparece en tu cuenta, es
        porque tu rol no tiene permiso para usarlo.
      </p>
    </footer>
  </div>
</template>

<style scoped>
.ayuda-proceso > summary::-webkit-details-marker {
  display: none;
}

.ayuda-proceso[open] .ayuda-chevron {
  transform: rotate(180deg);
}
</style>
