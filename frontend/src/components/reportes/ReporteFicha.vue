<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { XMarkIcon } from '@heroicons/vue/24/outline'
import { nomEst } from '@/components/gestion-academica/helpers'
import { etiquetaNivel } from '@/services/auth'
import {
  CATEGORIAS_REPORTE,
  etiquetaCategoria,
  etiquetaGravedad,
} from '@/services/reportes'

const props = defineProps({
  reporte: { type: Object, required: true },
  estudiante: { type: Object, default: null },
  cargando: { type: Boolean, default: false },
  error: { type: String, default: '' },
  exportandoPdf: { type: Boolean, default: false },
})

const emit = defineEmits(['cerrar', 'editar', 'eliminar', 'descargar', 'exportarPdf'])

// Reglamento y artículo son exclusivos de los reportes conductuales.
const esConductual = computed(
  () => props.reporte?.categoria === CATEGORIAS_REPORTE.CONDUCTUAL,
)

const botonCerrar = ref(null)

const alPulsarTecla = (evento) => {
  if (evento.key === 'Escape') emit('cerrar')
}

onMounted(() => {
  document.addEventListener('keydown', alPulsarTecla)
  botonCerrar.value?.focus()
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', alPulsarTecla)
})

const fechaCompleta = computed(() => {
  const partes = String(props.reporte?.fecha ?? '').match(
    /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/,
  )
  if (!partes) return '—'

  const anio = Number(partes[1])
  const mes = Number(partes[2])
  const dia = Number(partes[3])
  const meses = [
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
  ]
  const fechaTexto = `${String(dia).padStart(2, '0')} de ${meses[mes - 1] || mes} de ${anio}`
  if (partes[4] != null && partes[5] != null) {
    return `${fechaTexto}, ${partes[4]}:${partes[5]}`
  }
  return fechaTexto
})

const nombreEstudiante = computed(
  () => (props.estudiante ? nomEst(props.estudiante) : props.reporte?.estudiante) || '—',
)

const cedulaEstudiante = computed(
  () => props.estudiante?.cedula || props.reporte?.cedula || '—',
)

const nivelEstudiante = computed(() =>
  etiquetaNivel(props.estudiante?.nivel || props.reporte?.nivel),
)

const gradoSeccion = computed(() => {
  if (!props.estudiante) return '—'
  const grado = props.estudiante.gradoNombre || ''
  const seccion = props.estudiante.seccionLetra || ''
  return `${grado} ${seccion}`.trim() || '—'
})

const tamanoAdjunto = computed(() => {
  const bytes = Number(props.reporte?.archivoTamano)
  if (!Number.isFinite(bytes) || bytes <= 0) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
})

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4 font-ui text-ink"
    @click.self="emit('cerrar')"
  >
    <section
      role="dialog"
      aria-modal="true"
      aria-labelledby="reporte-ficha-titulo"
      class="flex max-h-[calc(100dvh-2rem)] w-full max-w-[768px] flex-col overflow-hidden rounded-modal border border-line bg-surface shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
    >
      <header class="flex shrink-0 items-start justify-between gap-4 border-b border-line bg-surface px-5 py-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
            Ficha del reporte
          </p>
          <div class="mt-1 flex flex-wrap items-center gap-2.5">
            <h2
              id="reporte-ficha-titulo"
              class="text-[20px] font-semibold leading-tight tracking-[-0.01em] text-ink"
            >
              Reporte <span class="font-data tabular-nums">N.º {{ reporte.id }}</span>
            </h2>
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="inline-flex rounded-tag px-2 py-0.5 text-[12px] font-semibold text-shell"
                :class="
                  reporte.categoria === CATEGORIAS_REPORTE.ACADEMICO
                    ? 'bg-tag-entrada'
                    : 'bg-tag-salida'
                "
              >
                {{ etiquetaCategoria(reporte.categoria) }}
              </span>
              <span
                class="inline-flex rounded-tag px-2 py-0.5 text-[12px] font-semibold"
                :class="
                  reporte.gravedad === 'GRAVE'
                    ? 'bg-warn-soft text-warn'
                    : 'border border-line bg-surface-inset text-ink-soft'
                "
              >
                {{ etiquetaGravedad(reporte.gravedad) }}
              </span>
            </div>
          </div>
          <p class="mt-1.5 font-data text-[13px] tabular-nums text-ink-muted">
            {{ fechaCompleta }}
          </p>
        </div>

        <button
          ref="botonCerrar"
          type="button"
          class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
          :class="focoAnillo"
          aria-label="Cerrar la ficha"
          title="Cerrar"
          @click="emit('cerrar')"
        >
          <XMarkIcon class="h-4 w-4" aria-hidden="true" />
        </button>
      </header>

      <div class="flex-1 space-y-5 overflow-y-auto overscroll-contain px-5 py-5">
        <p
          v-if="cargando"
          role="status"
          class="rounded-r-tag border-l-[3px] border-accent bg-accent-soft px-4 py-2.5 text-[13px] text-accent"
        >
          Cargando ficha completa…
        </p>
        <p
          v-if="error"
          role="alert"
          class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-2.5 text-[13px] font-medium text-error"
        >
          {{ error }}
        </p>

        <section aria-labelledby="ficha-estudiante">
          <h3
            id="ficha-estudiante"
            class="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
          >
            Estudiante
          </h3>
          <dl class="mt-3 grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
            <div class="sm:col-span-2">
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Nombre completo
              </dt>
              <dd class="mt-0.5 text-[15px] font-semibold text-ink">
                {{ nombreEstudiante }}
              </dd>
            </div>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Cédula
              </dt>
              <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                {{ cedulaEstudiante !== '—' ? `V-${cedulaEstudiante}` : '—' }}
              </dd>
            </div>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Nivel
              </dt>
              <dd class="mt-0.5 text-[14px] text-ink">
                {{ nivelEstudiante }}
              </dd>
            </div>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Grado y sección
              </dt>
              <dd class="mt-0.5 text-[14px] text-ink">
                {{ gradoSeccion }}
              </dd>
            </div>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Período lectivo
              </dt>
              <dd class="mt-0.5 font-data text-[14px] tabular-nums text-ink">
                {{ reporte.periodoLectivo || '—' }}
              </dd>
            </div>
          </dl>
        </section>

        <section
          aria-labelledby="ficha-clasificacion"
          class="border-t border-line-soft pt-5"
        >
          <h3
            id="ficha-clasificacion"
            class="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
          >
            Clasificación
          </h3>
          <dl class="mt-3 grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
            <template v-if="esConductual">
              <div class="sm:col-span-2">
                <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Reglamento
                </dt>
                <dd class="mt-0.5 text-[14px] font-medium text-ink">
                  {{ reporte.reglamento || '—' }}
                </dd>
              </div>
              <div class="sm:col-span-2">
                <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  Artículo aplicable
                </dt>
                <dd class="mt-0.5 text-[14px] leading-relaxed text-ink">
                  <template v-if="reporte.articuloNumero">
                    <span class="font-data font-semibold">Art. {{ reporte.articuloNumero }}</span>
                    — {{ reporte.articuloTexto }}
                  </template>
                  <template v-else>—</template>
                </dd>
              </div>
            </template>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Docente
              </dt>
              <dd class="mt-0.5 text-[14px] text-ink">
                {{ reporte.docente || 'No aplica' }}
              </dd>
            </div>
            <div>
              <dt class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Asignatura
              </dt>
              <dd class="mt-0.5 text-[14px] text-ink">
                {{ reporte.asignatura || 'No aplica' }}
              </dd>
            </div>
          </dl>
        </section>

        <section
          aria-labelledby="ficha-descripcion"
          class="border-t border-line-soft pt-5"
        >
          <h3
            id="ficha-descripcion"
            class="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
          >
            Descripción
          </h3>
          <div class="mt-3 space-y-4">
            <article>
              <h4 class="text-[12px] font-semibold text-ink-soft">
                Incidencia
              </h4>
              <p class="mt-1 whitespace-pre-wrap break-words text-[15px] leading-relaxed text-ink">
                {{ reporte.incidencia || '—' }}
              </p>
            </article>
            <article class="border-t border-line-soft pt-3.5">
              <h4 class="text-[12px] font-semibold text-ink-soft">
                Art. 88, LOPNNA · Derecho a la defensa
              </h4>
              <p class="mt-1 whitespace-pre-wrap break-words text-[15px] leading-relaxed text-ink">
                {{ reporte.defensa || '—' }}
              </p>
            </article>
          </div>
        </section>

        <section
          aria-labelledby="ficha-adjunto"
          class="border-t border-line-soft pt-5"
        >
          <h3
            id="ficha-adjunto"
            class="text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted"
          >
            Adjunto
          </h3>
          <div
            v-if="reporte.archivoNombre"
            class="mt-2.5 flex flex-wrap items-center justify-between gap-3 rounded-ctl border border-line bg-surface-inset px-3.5 py-2.5"
          >
            <div class="min-w-0 flex-1">
              <p class="truncate font-data text-[13px] font-medium text-ink" :title="reporte.archivoNombre">
                {{ reporte.archivoNombre }}
              </p>
              <p class="mt-0.5 font-data text-[12px] tabular-nums text-ink-muted">
                {{ reporte.archivoMime || 'Archivo' }}
                <span v-if="tamanoAdjunto"> · {{ tamanoAdjunto }}</span>
              </p>
            </div>
            <button
              type="button"
              class="inline-flex h-8 shrink-0 items-center rounded-tag border border-line-field bg-surface px-3 text-[13px] font-medium text-accent transition-colors hover:bg-accent-soft"
              :class="focoAnillo"
              @click="emit('descargar', reporte)"
            >
              Descargar
            </button>
          </div>
          <p v-else class="mt-2 text-[14px] text-ink-muted">
            Este reporte no tiene archivo adjunto.
          </p>
        </section>
      </div>

      <footer class="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-line bg-surface-inset px-5 py-3">
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-3.5 text-[14px] font-medium text-ink transition-colors hover:bg-surface-head disabled:cursor-not-allowed disabled:opacity-50"
            :class="focoAnillo"
            :disabled="exportandoPdf"
            title="Descargar el PDF del reporte"
            @click="emit('exportarPdf', reporte)"
          >
            {{ exportandoPdf ? 'Generando…' : 'Exportar PDF' }}
          </button>
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-tag px-3 text-[14px] font-medium text-error transition-colors hover:bg-error-soft"
            :class="focoAnillo"
            @click="emit('eliminar', reporte.id)"
          >
            Eliminar
          </button>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-ctl border border-line-field bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-surface-head"
            :class="focoAnillo"
            @click="emit('cerrar')"
          >
            Cerrar
          </button>
          <button
            type="button"
            class="inline-flex h-10 items-center rounded-ctl bg-accent px-4 text-[14px] font-medium text-surface transition-colors hover:bg-accent-strong"
            :class="focoAnillo"
            @click="emit('editar', reporte.id)"
          >
            Editar reporte
          </button>
        </div>
      </footer>
    </section>
  </div>
</template>