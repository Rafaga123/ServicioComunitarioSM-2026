<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="text-[16px] font-semibold text-ink">Períodos lectivos</h2>
        <p class="mt-1 text-[13px] leading-5 text-ink-muted">
          Crea y activa períodos por nivel. La activación desactiva el período activo actual del mismo nivel.
          El cierre del año se hace en Promoción.
        </p>
      </div>
      <button type="button" :class="btnP" @click="abrirCrear">
        <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
        <span>Nuevo período</span>
      </button>
    </div>

    <div v-if="error" role="alert" class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error">
      <p><span class="font-semibold">Error.</span> {{ error }}</p>
      <button type="button" class="mt-1 text-[13px] font-semibold underline underline-offset-2" @click="cargar">Reintentar</button>
    </div>

    <p v-if="aviso" role="status" class="rounded-r-tag border-l-[3px] border-ok bg-ok-soft px-4 py-3 text-[14px] font-medium text-ok">
      {{ aviso }}
    </p>

    <div class="overflow-x-auto rounded-ctl border border-line bg-surface">
      <table class="min-w-full border-collapse text-left text-[14px]">
        <thead class="bg-surface-inset text-[12px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
          <tr>
            <th class="px-4 py-3">Año</th>
            <th class="px-4 py-3">Nivel</th>
            <th class="px-4 py-3">Estado</th>
            <th class="px-4 py-3 text-right">Acción</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line-soft">
          <tr v-if="cargando">
            <td colspan="4" class="px-4 py-8 text-center text-[14px] text-ink-muted">Cargando períodos…</td>
          </tr>
          <tr v-else-if="!periodos.length">
            <td colspan="4" class="px-4 py-8 text-center text-[14px] text-ink-muted">No hay períodos registrados.</td>
          </tr>
          <tr v-for="periodo in periodos" :key="periodo.id">
            <td class="px-4 py-3 font-data tabular-nums text-ink">{{ periodo.anio }}</td>
            <td class="px-4 py-3 text-ink-soft">{{ etiquetaNivel(periodo.nivel) }}</td>
            <td class="px-4 py-3">
              <span
                class="inline-flex items-center gap-1.5 rounded-tag border px-2 py-0.5 text-[12px] font-medium"
                :class="periodo.activo
                  ? 'border-ok/30 bg-ok-soft text-ok'
                  : periodo.cerrado
                    ? 'border-line bg-surface-inset text-ink-soft'
                    : 'border-warn/30 bg-warn-soft text-warn'"
              >
                <span class="h-1.5 w-1.5 rounded-full" :class="periodo.activo ? 'bg-ok' : periodo.cerrado ? 'bg-ink-muted' : 'bg-warn'" aria-hidden="true"></span>
                {{ periodo.activo ? 'Activo' : periodo.cerrado ? 'Cerrado' : 'Inactivo' }}
              </span>
            </td>
            <td class="px-4 py-3 text-right">
              <button
                v-if="!periodo.activo && !periodo.cerrado"
                type="button"
                class="text-[13px] font-semibold text-accent underline-offset-2 hover:underline disabled:opacity-50"
                :disabled="activandoId === periodo.id"
                @click="pedirActivar(periodo)"
              >
                {{ activandoId === periodo.id ? 'Activando…' : 'Activar' }}
              </button>
              <span v-else class="text-[13px] text-ink-muted">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Modal crear -->
    <Teleport to="body">
      <div v-if="modal.abierto" class="fixed inset-0 z-50 grid place-items-center bg-ink/50 p-4 font-ui" @click.self="cerrarModal" @keydown.esc="cerrarModal">
        <div role="dialog" aria-modal="true" aria-label="Nuevo período lectivo" class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 shadow-[0_8px_24px_rgba(27,42,47,0.18)]">
          <h3 class="text-[18px] font-semibold text-ink">Nuevo período lectivo</h3>
          <p class="mt-1 text-[13px] leading-5 text-ink-muted">Crea un período para un nivel. Si lo marcas como activo, desactivará el período activo actual de ese nivel.</p>

          <p v-if="modal.error" role="alert" class="mt-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-3 py-2 text-[13px] font-medium text-error">{{ modal.error }}</p>

          <div class="mt-4 space-y-3">
            <div>
              <label for="periodo-anio" :class="lbl">Año lectivo</label>
              <input id="periodo-anio" v-model.number="form.anio" type="number" min="2000" class="mt-1.5 font-data tabular-nums" :class="inp" />
            </div>
            <div>
              <label for="periodo-nivel" :class="lbl">Nivel</label>
              <div class="relative mt-1.5">
                <select id="periodo-nivel" v-model="form.nivel" class="appearance-none pr-9" :class="inp">
                  <option value="ESCUELA">Escuela</option>
                  <option value="LICEO">Liceo</option>
                </select>
                <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
              </div>
            </div>
            <label class="flex items-center gap-2.5 text-[14px] text-ink">
              <input v-model="form.activo" type="checkbox" class="h-4 w-4 rounded-tag border-line-field accent-accent" />
              Marcar como período activo
            </label>
          </div>

          <div class="mt-5 flex justify-end gap-2">
            <button type="button" :class="btnS" :disabled="modal.guardando" @click="cerrarModal">Cancelar</button>
            <button type="button" :class="btnP" :disabled="modal.guardando" @click="guardar">
              {{ modal.guardando ? 'Guardando…' : 'Crear período' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Confirmar activación -->
      <div v-if="confirmar" class="fixed inset-0 z-[60] grid place-items-center bg-ink/50 p-4 font-ui" @click.self="confirmar = null" @keydown.esc="confirmar = null">
        <div role="alertdialog" aria-modal="true" aria-label="Activar período" class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 shadow-[0_8px_24px_rgba(27,42,47,0.18)]">
          <h3 class="text-[16px] font-semibold text-ink">Activar período</h3>
          <p class="mt-2 text-[14px] leading-5 text-ink-soft">
            Se activará <span class="font-data font-semibold tabular-nums text-ink">{{ confirmar.anio }}</span>
            de {{ etiquetaNivel(confirmar.nivel) }} y se desactivará el período activo actual de ese nivel.
          </p>
          <p class="mt-2 text-[13px] leading-5 text-ink-muted">
            Si desactivas el período actual antes de cerrarlo, el cierre del año anterior dejará de estar disponible desde Promoción.
          </p>
          <div class="mt-5 flex justify-end gap-2">
            <button type="button" :class="btnS" @click="confirmar = null">Cancelar</button>
            <button type="button" :class="btnP" @click="activarConfirmado">Activar</button>
          </div>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ChevronDownIcon, PlusIcon } from '@heroicons/vue/24/outline'
import { listarPeriodos, crearPeriodo, actualizarPeriodo } from '@/services/periodos'
import { etiquetaNivel } from '@/services/auth'
import { btnP, btnS, inp, lbl } from '@/components/gestion-academica/estilos'

const periodos = ref([])
const cargando = ref(false)
const error = ref('')
const aviso = ref('')
const activandoId = ref(null)
const confirmar = ref(null)

const modal = reactive({ abierto: false, guardando: false, error: '' })
const form = reactive({ anio: new Date().getFullYear(), nivel: 'ESCUELA', activo: false })

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    periodos.value = await listarPeriodos()
  } catch (e) {
    error.value = e?.message || 'No se pudieron cargar los períodos.'
  } finally {
    cargando.value = false
  }
}

onMounted(cargar)

function abrirCrear() {
  form.anio = new Date().getFullYear()
  form.nivel = 'ESCUELA'
  form.activo = false
  modal.error = ''
  modal.abierto = true
}

function cerrarModal() {
  if (modal.guardando) return
  modal.abierto = false
}

async function guardar() {
  modal.guardando = true
  modal.error = ''
  aviso.value = ''
  try {
    await crearPeriodo({ ...form })
    modal.abierto = false
    aviso.value = 'Período creado.'
    await cargar()
  } catch (e) {
    modal.error = e?.message || 'No se pudo crear el período.'
  } finally {
    modal.guardando = false
  }
}

function pedirActivar(periodo) {
  confirmar.value = periodo
}

async function activarConfirmado() {
  const periodo = confirmar.value
  confirmar.value = null
  if (!periodo) return
  activandoId.value = periodo.id
  error.value = ''
  aviso.value = ''
  try {
    await actualizarPeriodo(periodo.id, { activo: true })
    aviso.value = `Período ${periodo.anio} de ${etiquetaNivel(periodo.nivel)} activado.`
    await cargar()
  } catch (e) {
    error.value = e?.message || 'No se pudo activar el período.'
  } finally {
    activandoId.value = null
  }
}
</script>
