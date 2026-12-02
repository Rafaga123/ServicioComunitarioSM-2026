<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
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
</script>

<template>
  <div class="ficha-backdrop" @click.self="emit('cerrar')">
    <section
      role="dialog"
      aria-modal="true"
      aria-labelledby="reporte-ficha-titulo"
      class="ficha-card"
    >
      <header class="ficha-header">
        <div class="ficha-identity">
          <p class="eyebrow">Ficha del reporte</p>
          <div class="ficha-title-row">
            <h2 id="reporte-ficha-titulo" class="ficha-title">
              Reporte N.º {{ reporte.id }}
            </h2>
            <div class="ficha-badges">
              <span
                class="pill"
                :class="
                  reporte.categoria === CATEGORIAS_REPORTE.ACADEMICO
                    ? 'pill-academic'
                    : 'pill-conductual'
                "
                :title="`Tipo de reporte: ${etiquetaCategoria(reporte.categoria)}`"
              >
                {{ etiquetaCategoria(reporte.categoria) }}
              </span>
              <span
                class="pill"
                :class="reporte.gravedad === 'GRAVE' ? 'pill-grave' : 'pill-mild'"
                :title="`Gravedad: ${etiquetaGravedad(reporte.gravedad)}`"
              >
                {{ etiquetaGravedad(reporte.gravedad) }}
              </span>
            </div>
          </div>
          <p class="ficha-date">{{ fechaCompleta }}</p>
        </div>
        <button
          ref="botonCerrar"
          type="button"
          class="btn btn-secondary btn-sm ficha-close"
          aria-label="Cerrar la ficha"
          title="Cerrar"
          @click="emit('cerrar')"
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>

      <div class="ficha-body">
        <p v-if="cargando" class="notice">
          Cargando ficha completa…
        </p>
        <p v-if="error" role="alert" class="alert">
          {{ error }}
        </p>

        <section aria-labelledby="ficha-estudiante" class="ficha-section ficha-section--first">
          <h3 id="ficha-estudiante" class="section-title">Estudiante</h3>
          <dl class="meta-grid">
            <div class="meta-item meta-item--wide">
              <dt class="meta-label">Nombre</dt>
              <dd class="meta-value meta-value--strong">{{ nombreEstudiante }}</dd>
            </div>
            <div class="meta-item">
              <dt class="meta-label">Cédula</dt>
              <dd class="meta-value">{{ cedulaEstudiante }}</dd>
            </div>
            <div class="meta-item">
              <dt class="meta-label">Nivel</dt>
              <dd class="meta-value">{{ nivelEstudiante }}</dd>
            </div>
            <div class="meta-item">
              <dt class="meta-label">Grado y sección</dt>
              <dd class="meta-value">{{ gradoSeccion }}</dd>
            </div>
            <div class="meta-item">
              <dt class="meta-label">Período lectivo</dt>
              <dd class="meta-value">{{ reporte.periodoLectivo || '—' }}</dd>
            </div>
          </dl>
        </section>

        <section class="ficha-section" aria-labelledby="ficha-clasificacion">
          <h3 id="ficha-clasificacion" class="section-title">Clasificación del reporte</h3>
          <dl class="meta-grid">
            <template v-if="esConductual">
              <div class="meta-item">
                <dt class="meta-label">Reglamento</dt>
                <dd class="meta-value meta-value--strong">{{ reporte.reglamento || '—' }}</dd>
              </div>
              <div class="meta-item meta-item--wide">
                <dt class="meta-label">Artículo</dt>
                <dd class="meta-value">
                  <template v-if="reporte.articuloNumero">
                    {{ reporte.articuloNumero }} — {{ reporte.articuloTexto }}
                  </template>
                  <template v-else>—</template>
                </dd>
              </div>
            </template>
            <div class="meta-item">
              <dt class="meta-label">Docente</dt>
              <dd class="meta-value">{{ reporte.docente || 'No aplica' }}</dd>
            </div>
            <div class="meta-item">
              <dt class="meta-label">Asignatura</dt>
              <dd class="meta-value">{{ reporte.asignatura || 'No aplica' }}</dd>
            </div>
          </dl>
        </section>

        <section class="ficha-section" aria-labelledby="ficha-descripcion">
          <h3 id="ficha-descripcion" class="section-title">Descripción</h3>
          <div class="prose-grid">
            <article class="prose-block">
              <h4 class="prose-title">Incidencia</h4>
              <p class="prose">{{ reporte.incidencia || '—' }}</p>
            </article>
            <article class="prose-block">
              <h4 class="prose-title">Art. 88, LOPNNA · Derecho a la defensa</h4>
              <p class="prose">{{ reporte.defensa || '—' }}</p>
            </article>
          </div>
        </section>

        <section class="ficha-section" aria-labelledby="ficha-adjunto">
          <h3 id="ficha-adjunto" class="section-title">Adjunto</h3>
          <div v-if="reporte.archivoNombre" class="attachment">
            <span class="attachment-icon" aria-hidden="true">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21.4 11.05l-8.49 8.49a5.5 5.5 0 0 1-7.78-7.78l8.49-8.49a3.5 3.5 0 0 1 4.95 4.95l-8.49 8.49a1.5 1.5 0 0 1-2.12-2.12l7.78-7.78" />
              </svg>
            </span>
            <div class="attachment-info">
              <p class="attachment-name" :title="reporte.archivoNombre">
                {{ reporte.archivoNombre }}
              </p>
              <p class="attachment-meta">
                {{ reporte.archivoMime || 'Archivo' }}
                <span v-if="tamanoAdjunto"> · {{ tamanoAdjunto }}</span>
              </p>
            </div>
            <button type="button" class="btn btn-outline btn-sm" @click="emit('descargar', reporte)">
              Descargar
            </button>
          </div>
          <p v-else class="empty-attachment">Este reporte no tiene archivo adjunto.</p>
        </section>
      </div>

      <footer class="ficha-footer">
        <button
          type="button"
          class="btn btn-outline btn-sm"
          :disabled="exportandoPdf"
          title="Descargar el PDF del reporte"
          @click="emit('exportarPdf', reporte)"
        >
          {{ exportandoPdf ? 'Generando…' : 'Exportar PDF' }}
        </button>
        <span class="footer-spacer"></span>
        <button type="button" class="btn btn-danger-ghost btn-sm" @click="emit('eliminar', reporte.id)">
          Eliminar
        </button>
        <button type="button" class="btn btn-secondary btn-sm" @click="emit('cerrar')">
          Cerrar
        </button>
        <button type="button" class="btn btn-primary btn-sm" @click="emit('editar', reporte.id)">
          Editar reporte
        </button>
      </footer>
    </section>
  </div>
</template>

<style scoped>
/* ───────────── Tokens ───────────── */
.ficha-backdrop {
  --line: rgba(15, 23, 42, 0.08);
  --line-strong: rgba(15, 23, 42, 0.14);
  --line-soft: rgba(15, 23, 42, 0.05);
  --ink: #16202b;
  --ink-soft: #64748b;
  --ink-faint: #8b95a3;
  --brand: #304bbc;
  --brand-strong: #253d9f;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --radius-panel: 16px;
  --radius-control: 10px;
  --radius-sm: 8px;
  --radius-badge: 8px;
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  padding: 16px;
  background: rgba(12, 28, 34, 0.55);
  color: var(--ink);
  animation: backdrop-in 180ms ease-out both;
}

.ficha-card {
  display: flex;
  width: 100%;
  max-width: 768px;
  max-height: calc(100dvh - 32px);
  flex-direction: column;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.9);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(14px);
  box-shadow:
    0 14px 28px -8px rgba(30, 41, 59, 0.14),
    0 4px 10px -2px rgba(48, 75, 188, 0.08),
    inset 0 2px 3px rgba(255, 255, 255, 0.95),
    inset 0 -3px 6px rgba(148, 163, 184, 0.14);
  animation: modal-in 220ms var(--ease-out) both;
}

/* ───────────── Encabezado ───────────── */
.ficha-header {
  display: flex;
  flex-shrink: 0;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 20px 16px;
  border-bottom: 1px solid var(--line);
  background: #fff;
}

.ficha-identity {
  min-width: 0;
}

.eyebrow {
  margin: 0;
  color: var(--ink-soft);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.ficha-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  margin-top: 3px;
}

.ficha-title {
  margin: 0;
  color: #1b2a47;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.022em;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.ficha-badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.ficha-date {
  margin: 5px 0 0;
  color: var(--ink-soft);
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}

.pill {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  padding: 2px 7px;
  border: 1px solid transparent;
  border-radius: var(--radius-badge);
  font-size: 10.5px;
  font-weight: 700;
  line-height: 1.5;
  white-space: nowrap;
  box-shadow:
    inset 0 1px 1.5px rgba(255, 255, 255, 0.75),
    inset 0 -1.5px 2.5px rgba(15, 23, 42, 0.08);
}

.pill-conductual {
  border-color: rgba(37, 61, 159, 0.18);
  background: #eef1fa;
  color: #253d9f;
}

.pill-academic {
  border-color: rgba(40, 93, 59, 0.2);
  background: #eef7f1;
  color: #285d3b;
}

.pill-grave {
  border-color: rgba(114, 82, 11, 0.16);
  background: #faedc8;
  color: #72520b;
}

.pill-mild {
  border-color: rgba(40, 93, 59, 0.14);
  background: #d9f1e2;
  color: #285d3b;
}

.ficha-close {
  flex-shrink: 0;
  width: 30px;
  padding: 0;
}

/* ───────────── Cuerpo ───────────── */
.ficha-body {
  flex: 1;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 20px 22px;
}

.ficha-section {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--line-soft);
}

.ficha-section--first {
  margin-top: 0;
  padding-top: 0;
  border-top: 0;
}

.section-title {
  margin: 0;
  color: #34434b;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.meta-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1px;
  margin: 9px 0 0;
  overflow: hidden;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius-control);
  background: var(--line-soft);
}

.meta-item {
  min-width: 0;
  padding: 8px 11px;
  background: #fff;
}

.meta-label {
  margin: 0;
  color: var(--ink-faint);
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.meta-value {
  margin: 2px 0 0;
  color: var(--ink);
  font-size: 13px;
  line-height: 1.45;
  overflow-wrap: anywhere;
  font-variant-numeric: tabular-nums;
}

.meta-value--strong {
  font-weight: 600;
}

.prose-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  margin-top: 9px;
}

.prose-block {
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid var(--line-soft);
  border-radius: var(--radius-control);
  background: #f8fafc;
}

.prose-title {
  margin: 0;
  color: #55606d;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.07em;
  text-transform: uppercase;
}

.prose {
  margin: 4px 0 0;
  color: var(--ink);
  font-size: 13.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.attachment {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 9px;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-control);
  background: #f8fafc;
}

.attachment-icon {
  display: grid;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  place-items: center;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: #fff;
  color: var(--ink-soft);
}

.attachment-info {
  min-width: 0;
  flex: 1;
}

.attachment-name {
  margin: 0;
  overflow: hidden;
  color: var(--ink);
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-meta {
  margin: 1px 0 0;
  color: var(--ink-soft);
  font-size: 11px;
}

.empty-attachment {
  margin: 9px 0 0;
  color: var(--ink-soft);
  font-size: 13px;
}

/* ───────────── Avisos ───────────── */
.notice {
  margin: 0 0 14px;
  padding: 8px 12px;
  border: 1px solid rgba(48, 75, 188, 0.12);
  border-radius: var(--radius-control);
  background: #eef3fb;
  color: #233e47;
  font-size: 12.5px;
}

.alert {
  margin: 0 0 14px;
  padding: 8px 12px;
  border: 1px solid rgba(178, 59, 50, 0.22);
  border-radius: var(--radius-control);
  background: #fdf1f0;
  color: #8a1c14;
  font-size: 12.5px;
  font-weight: 600;
}

/* ───────────── Botones ───────────── */
.btn {
  display: inline-flex;
  min-height: 36px;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 13px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  transition:
    transform 150ms var(--ease-out),
    background-color 160ms ease,
    border-color 160ms ease,
    color 160ms ease,
    opacity 160ms ease;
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
  opacity: 0.55;
}

.btn-sm {
  min-height: 30px;
  padding: 0 9px;
  border-radius: var(--radius-sm);
  font-size: 11.5px;
}

.btn-primary {
  border-color: var(--brand);
  background: var(--brand);
  color: #fff;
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

.btn-outline {
  border-color: rgba(48, 75, 188, 0.26);
  background: #fff;
  color: var(--brand);
}

.btn-danger-ghost {
  border-color: rgba(178, 59, 50, 0.22);
  background: #fff;
  color: #8a1c14;
}

/* ───────────── Pie ───────────── */
.ficha-footer {
  display: flex;
  flex-shrink: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  padding: 11px 20px;
  border-top: 1px solid var(--line);
  background: #fbfcfe;
}

.footer-spacer {
  flex: 1;
}

/* ───────────── Hover y movimiento ───────────── */
@media (hover: hover) and (pointer: fine) {
  .btn-primary:hover:not(:disabled) {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
  }

  .btn-secondary:hover:not(:disabled) {
    border-color: var(--line-strong);
    background: #f6f8fb;
  }

  .btn-outline:hover:not(:disabled) {
    border-color: rgba(48, 75, 188, 0.42);
    background: #eef1fa;
  }

  .btn-danger-ghost:hover:not(:disabled) {
    background: #fff4f2;
  }
}

@media (min-width: 560px) {
  .meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .meta-item--wide {
    grid-column: 1 / -1;
  }

  .prose-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 559px) {
  .ficha-backdrop {
    padding: 10px;
  }

  .ficha-card {
    max-height: calc(100dvh - 20px);
  }

  .ficha-header {
    padding: 15px 16px 13px;
  }

  .ficha-body {
    padding: 14px 16px 18px;
  }

  .ficha-footer {
    padding: 10px 16px;
  }

  .footer-spacer {
    display: none;
  }

  .ficha-footer .btn {
    flex: 1 1 auto;
  }
}

@keyframes backdrop-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes modal-in {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  .btn {
    transition-duration: 1ms;
  }

  .btn:active {
    transform: none;
  }

  .ficha-backdrop,
  .ficha-card {
    animation: backdrop-in 180ms ease both;
  }
}

@media (prefers-reduced-transparency: reduce) {
  .ficha-card {
    background: #fff;
    backdrop-filter: none;
  }
}
</style>