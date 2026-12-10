<script setup>
import { computed } from 'vue'
import { PlusIcon, XMarkIcon } from '@heroicons/vue/24/outline'
import { dias } from './helpers'
import { sinRes } from './estilos'

const props = defineProps({
  seccion: { type: Object, default: null },
  haySecciones: { type: Boolean, default: false },
  bloques: { type: Array, default: () => [] },
  horarios: { type: Array, default: () => [] },
  cargando: { type: Boolean, default: false },
  cargandoBloques: { type: Boolean, default: false },
  cargandoSecciones: { type: Boolean, default: false },
  error: { type: String, default: '' },
  errorBloques: { type: String, default: '' },
  errorSecciones: { type: String, default: '' },
  puedeGestionar: { type: Boolean, default: false },
})

const emit = defineEmits(['crear', 'editar', 'eliminar', 'reintentar', 'ir-secciones'])

const esReceso = (bloque) => String(bloque?.tipo ?? '').toUpperCase() === 'RECESO'

const bloquesOrdenados = computed(() => {
  const base = [...props.bloques]
  const vistos = new Set(base.map((b) => b.id))
  for (const h of props.horarios) {
    if (vistos.has(h.idBloque)) continue
    base.push({
      id: h.idBloque,
      nombre: h.bloque,
      tipo: 'ACADEMICO',
      horaInicio: h.horaInicio,
      horaFin: h.horaFin,
      orden: h.bloqueOrden ?? 999,
    })
  }
  return base.sort((a, b) => (a.orden ?? 999) - (b.orden ?? 999))
})

const mapa = computed(() => {
  const indice = new Map()
  for (const h of props.horarios) indice.set(`${h.idBloque}-${h.diaSemana}`, h)
  return indice
})

const claseEn = (bloque, dia) => mapa.value.get(`${bloque.id}-${dia.v}`) ?? null
const rango = (bloque) =>
  bloque.horaInicio || bloque.horaFin
    ? `${String(bloque.horaInicio ?? '').slice(0, 5)}–${String(bloque.horaFin ?? '').slice(0, 5)}`
    : '—'
const nombreBloque = (bloque) =>
  bloque.nombre || (bloque.numero ? `Bloque ${bloque.numero}` : `Bloque ${bloque.orden}`)

const etiquetaSeccion = computed(() => {
  const s = props.seccion
  if (!s) return ''
  const grado = s.gradoNombre || (s.gradoNumero ? `${s.gradoNumero}° Año` : 'Grado')
  return `${grado} · Sección ${s.letra}`
})

const totalClases = computed(() => props.horarios.length)
const primerBloqueAcademico = computed(
  () => bloquesOrdenados.value.find((b) => !esReceso(b)) ?? null,
)

const crearEn = (bloque, dia) => {
  if (!props.puedeGestionar || !props.seccion || !bloque || esReceso(bloque)) return
  emit('crear', {
    idSeccion: props.seccion.id,
    idBloque: bloque.id,
    diaSemana: dia.v,
  })
}

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <section class="flex flex-col gap-3">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h3 class="text-[15px] font-semibold text-ink">Horario semanal</h3>
        <p v-if="seccion" class="mt-0.5 text-[13px] text-ink-muted">
          {{ etiquetaSeccion }} · Período
          <span class="font-data tabular-nums text-ink-soft">{{ seccion.periodoLectivo }}</span>
          <span aria-hidden="true"> · </span>
          <span v-if="cargando" class="font-medium text-ink-soft">cargando…</span>
          <span v-else class="font-medium text-ink">
            <span class="font-data tabular-nums">{{ totalClases }}</span>
            {{ totalClases === 1 ? 'clase programada' : 'clases programadas' }}
          </span>
        </p>
        <p v-else class="mt-0.5 text-[13px] text-ink-muted">
          Selecciona una sección para consultar o editar su horario.
        </p>
      </div>
      <p v-if="puedeGestionar && seccion" class="text-[12px] text-ink-muted">
        Haz clic en una celda vacía para programar una clase.
      </p>
    </header>

    <div
      v-if="errorBloques || error || errorSecciones"
      role="alert"
      class="flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error"
    >
      <p>{{ errorBloques || error || errorSecciones }}</p>
      <button
        type="button"
        class="text-[13px] font-semibold underline underline-offset-2"
        @click="emit('reintentar')"
      >
        Reintentar
      </button>
    </div>

    <p v-else-if="!seccion && cargandoSecciones" :class="sinRes">Cargando secciones…</p>

    <div
      v-else-if="!seccion"
      class="rounded-ctl border border-dashed border-line-field bg-surface-inset px-4 py-12 text-center"
    >
      <p class="text-[15px] font-semibold text-ink">
        {{ haySecciones ? 'Selecciona una sección' : 'No hay secciones de Liceo' }}
      </p>
      <p class="mx-auto mt-1 max-w-md text-[13px] leading-5 text-ink-muted">
        {{
          haySecciones
            ? 'Elige una sección en el selector superior para ver su horario semanal.'
            : 'Crea las secciones de Liceo del período para poder armar su horario.'
        }}
      </p>
      <button
        v-if="!haySecciones"
        type="button"
        class="mt-4 inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-surface-head"
        :class="focoAnillo"
        @click="emit('ir-secciones')"
      >
        Ir a Secciones
      </button>
    </div>

    <p v-else-if="cargandoBloques || cargando" :class="sinRes">Cargando horario…</p>

    <div
      v-else-if="!bloquesOrdenados.length"
      class="rounded-ctl border border-dashed border-line-field bg-surface-inset px-4 py-12 text-center"
    >
      <p class="text-[15px] font-semibold text-ink">No hay bloques horarios configurados</p>
      <p class="mx-auto mt-1 max-w-md text-[13px] leading-5 text-ink-muted">
        El horario de Liceo se arma sobre los bloques de la jornada. Configúralos para poder programar clases.
      </p>
    </div>

    <div v-else class="overflow-x-auto rounded-ctl border border-line bg-surface">
      <table class="w-full min-w-[860px] border-separate border-spacing-0">
        <caption class="sr-only">Horario semanal de {{ etiquetaSeccion }}</caption>
        <thead>
          <tr>
            <th
              scope="col"
              class="sticky left-0 top-0 z-30 w-[156px] border-b border-line bg-surface-head px-3 py-2.5 text-left text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
            >
              Bloque / hora
            </th>
            <th
              v-for="d in dias"
              :key="d.v"
              scope="col"
              class="sticky top-0 z-20 border-b border-l border-line bg-surface-head px-3 py-2.5 text-center text-[12px] font-semibold tracking-[0.04em] text-ink-soft"
            >
              {{ d.l }}
            </th>
          </tr>
        </thead>
        <tbody>
          <template v-for="b in bloquesOrdenados" :key="b.id">
            <!-- Receso -->
            <tr v-if="esReceso(b)" class="bg-surface-head">
              <th
                scope="row"
                class="sticky left-0 z-10 border-b border-line-soft bg-surface-head px-3 py-1.5 text-left font-data text-[11px] font-medium tabular-nums text-ink-muted"
              >
                {{ rango(b) }}
              </th>
              <td
                :colspan="dias.length"
                class="border-b border-l border-line-soft px-3 py-1.5 text-center text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
              >
                {{ b.nombre || 'Receso' }} · <span class="font-data tabular-nums">{{ rango(b) }}</span>
              </td>
            </tr>

            <!-- Bloque académico -->
            <tr v-else>
              <th
                scope="row"
                class="sticky left-0 z-10 border-b border-line-soft bg-surface px-3 py-2.5 text-left align-top"
              >
                <span class="block text-[13px] font-semibold text-ink">{{ nombreBloque(b) }}</span>
                <span class="mt-0.5 block font-data text-[11px] tabular-nums text-ink-muted">{{ rango(b) }}</span>
              </th>

              <td
                v-for="d in dias"
                :key="d.v"
                class="border-b border-l border-line-soft p-1.5 align-top"
              >
                <template v-if="claseEn(b, d)">
                  <div class="group relative">
                    <button
                      v-if="puedeGestionar"
                      type="button"
                      class="flex min-h-[66px] w-full flex-col justify-between gap-1 rounded-r-tag border border-line border-l-[3px] border-l-accent bg-surface-inset px-2.5 py-2 text-left transition-colors hover:bg-accent-soft/70"
                      :class="focoAnillo"
                      :aria-label="`Editar ${claseEn(b, d).asignatura} del ${d.l}`"
                      @click="emit('editar', claseEn(b, d))"
                    >
                      <span class="line-clamp-2 pr-4 text-[13px] font-semibold leading-snug text-ink">
                        {{ claseEn(b, d).asignatura }}
                      </span>
                      <span class="line-clamp-1 text-[12px] text-ink-muted">
                        {{ claseEn(b, d).docente }}
                      </span>
                    </button>

                    <div
                      v-else
                      class="flex min-h-[66px] w-full flex-col justify-between gap-1 rounded-r-tag border border-line border-l-[3px] border-l-accent bg-surface-inset px-2.5 py-2"
                    >
                      <span class="line-clamp-2 text-[13px] font-semibold leading-snug text-ink">
                        {{ claseEn(b, d).asignatura }}
                      </span>
                      <span class="line-clamp-1 text-[12px] text-ink-muted">
                        {{ claseEn(b, d).docente }}
                      </span>
                    </div>

                    <button
                      v-if="puedeGestionar"
                      type="button"
                      class="absolute right-1 top-1 inline-flex h-6 w-6 items-center justify-center rounded-tag bg-surface text-error opacity-100 transition-opacity hover:bg-error-soft focus:opacity-100 sm:opacity-0 sm:group-hover:opacity-100"
                      :class="focoAnillo"
                      :aria-label="`Eliminar ${claseEn(b, d).asignatura} del ${d.l}`"
                      @click.stop="emit('eliminar', claseEn(b, d))"
                    >
                      <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </template>

                <button
                  v-else-if="puedeGestionar"
                  type="button"
                  class="grid min-h-[66px] w-full place-items-center rounded-tag border border-dashed border-line-field bg-surface text-ink-muted transition-colors hover:border-accent hover:bg-accent-soft/40 hover:text-accent"
                  :class="focoAnillo"
                  :aria-label="`Agregar clase el ${d.l} en ${nombreBloque(b)}`"
                  @click="crearEn(b, d)"
                >
                  <PlusIcon class="h-4 w-4" aria-hidden="true" />
                </button>

                <div v-else class="min-h-[66px] rounded-tag bg-surface-inset/40"></div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <p
      v-if="seccion && !cargando && !cargandoBloques && !error && !errorBloques && bloquesOrdenados.length && !horarios.length"
      class="text-[13px] text-ink-muted"
    >
      Esta sección aún no tiene clases programadas.
      <button
        v-if="puedeGestionar && primerBloqueAcademico"
        type="button"
        class="font-semibold text-accent underline underline-offset-2"
        @click="crearEn(primerBloqueAcademico, dias[0])"
      >
        Agregar la primera
      </button>
    </p>
  </section>
</template>