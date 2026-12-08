<script setup>
import { nomDocente } from './helpers'
import { etiquetaNivel } from '@/services/auth'
import { th, td, btnMini, tag, nada, sinRes } from './estilos'

defineProps({
  filas: { type: Array, required: true },
  buscando: { type: Boolean, default: false },
  cargando: { type: Boolean, default: false },
  filtrando: { type: Boolean, default: false },
  puedeGestionar: { type: Boolean, default: false },
})

const emit = defineEmits(['editar', 'eliminar'])
</script>

<template>
  <p v-if="buscando && cargando" :class="sinRes">Buscando en todos los docentes…</p>
  <p v-else-if="buscando" :class="sinRes">No se pudo cargar la lista completa para filtrar.</p>
  <p v-else-if="filtrando && !filas.length" :class="sinRes">Ningún docente coincide con el filtro.</p>
  <div v-else class="overflow-x-auto">
    <table class="w-full min-w-[620px] border-collapse">
      <thead>
        <tr>
          <th :class="th">Docente</th>
          <th :class="th">Cédula</th>
          <th :class="th">Nivel</th>
          <th v-if="puedeGestionar" :class="[th, 'text-right']">
            <span class="sr-only">Acciones</span>
          </th>
        </tr>
      </thead>
      <tbody class="[&>tr:last-child>td]:border-b-0">
        <tr v-for="d in filas" :key="d.id" class="transition-colors hover:bg-surface-inset">
          <td :class="[td, 'font-medium text-ink']">{{ nomDocente(d) }}</td>
          <td :class="[td, 'whitespace-nowrap font-data text-[13px] tabular-nums text-ink-soft']">
            {{ d.cedula ? `V-${d.cedula}` : '—' }}
          </td>
          <td :class="[td, 'whitespace-nowrap']">
            <span v-if="d.nivel" :class="tag">{{ etiquetaNivel(d.nivel) }}</span>
            <span v-else :class="nada">—</span>
          </td>
          <td v-if="puedeGestionar" :class="[td, 'whitespace-nowrap text-right']">
            <div class="inline-flex items-center justify-end gap-1">
              <button
                type="button"
                :class="btnMini"
                :aria-label="'Editar ' + nomDocente(d)"
                @click="emit('editar', d)"
              >
                Editar
              </button>
              <button
                type="button"
                :class="[btnMini, '!text-error hover:!bg-error-soft']"
                :aria-label="'Eliminar ' + nomDocente(d)"
                @click="emit('eliminar', d)"
              >
                Eliminar
              </button>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>