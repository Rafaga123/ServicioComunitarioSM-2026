<script setup>
import { nomDocente } from './helpers'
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
  <p v-if="buscando && cargando" :class="sinRes">Buscando en todas las asignaturas…</p>
  <p v-else-if="buscando" :class="sinRes">No se pudo cargar la lista completa para filtrar.</p>
  <p v-else-if="filtrando && !filas.length" :class="sinRes">Ninguna asignatura coincide con el filtro.</p>
  <div v-else class="overflow-x-auto">
    <table class="w-full min-w-[720px] border-collapse">
      <thead>
        <tr>
          <th :class="th">Asignatura</th>
          <th :class="th">Grado / año</th>
          <th :class="th">Período</th>
          <th :class="th">Docentes</th>
          <th v-if="puedeGestionar" :class="[th, 'text-right']">
            <span class="sr-only">Acciones</span>
          </th>
        </tr>
      </thead>
      <tbody class="[&>tr:last-child>td]:border-b-0">
        <tr v-for="a in filas" :key="a.id" class="transition-colors hover:bg-surface-inset">
          <td :class="[td, 'font-medium text-ink']">{{ a.nombre }}</td>
          <td :class="[td, 'whitespace-nowrap text-ink-soft']">{{ a.gradoNombre || '—' }}</td>
          <td :class="[td, 'whitespace-nowrap font-data text-[13px] tabular-nums text-ink-soft']">
            {{ a.periodoLectivo }}
          </td>
          <td :class="td">
            <span v-if="!a.docentes?.length" :class="nada">Sin docente vinculado</span>
            <div v-else class="flex flex-wrap gap-1.5">
              <span v-for="d in a.docentes" :key="d.id" :class="tag">{{ nomDocente(d) }}</span>
            </div>
          </td>
          <td v-if="puedeGestionar" :class="[td, 'whitespace-nowrap text-right']">
            <div class="inline-flex items-center justify-end gap-1">
              <button
                type="button"
                :class="btnMini"
                :aria-label="'Editar ' + a.nombre"
                @click="emit('editar', a)"
              >
                Editar
              </button>
              <button
                type="button"
                :class="[btnMini, '!text-error hover:!bg-error-soft']"
                :aria-label="'Eliminar ' + a.nombre"
                @click="emit('eliminar', a)"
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