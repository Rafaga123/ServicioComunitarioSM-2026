<script setup>
import { nomPersona } from './helpers'
import { th, td, btnMini, tag, nada, sinRes } from './estilos'

const props = defineProps({
  filas: { type: Array, required: true },
  estudiantes: { type: Array, default: () => [] },
  cargandoEstudiantes: { type: Boolean, default: false },
  buscando: { type: Boolean, default: false },
  cargando: { type: Boolean, default: false },
  filtrando: { type: Boolean, default: false },
  puedeGestionar: { type: Boolean, default: false },
})

const emit = defineEmits(['editar', 'eliminar'])

const estudiantesDe = (repId) =>
  props.estudiantes.filter((e) => e.idRepresentante === repId)
</script>

<template>
  <p v-if="buscando && cargando" :class="sinRes">Buscando en todos los representantes…</p>
  <p v-else-if="buscando" :class="sinRes">No se pudo cargar la lista completa para filtrar.</p>
  <p v-else-if="filtrando && !filas.length" :class="sinRes">Ningún representante coincide con el filtro.</p>
  <div v-else class="overflow-x-auto">
    <table class="w-full min-w-[680px] border-collapse">
      <thead>
        <tr>
          <th :class="th">Representante</th>
          <th :class="th">Teléfono</th>
          <th v-if="estudiantes.length || cargandoEstudiantes" :class="th">Estudiantes a cargo</th>
          <th v-if="puedeGestionar" :class="[th, 'text-right']">
            <span class="sr-only">Acciones</span>
          </th>
        </tr>
      </thead>
      <tbody class="[&>tr:last-child>td]:border-b-0">
        <tr v-for="r in filas" :key="r.id" class="transition-colors hover:bg-surface-inset">
          <td :class="[td, 'font-medium text-ink']">{{ nomPersona(r) }}</td>
          <td :class="[td, 'whitespace-nowrap font-data text-[13px] tabular-nums text-ink-soft']">
            {{ r.telefono || '—' }}
          </td>
          <td v-if="estudiantes.length || cargandoEstudiantes" :class="td">
            <span v-if="cargandoEstudiantes && !estudiantes.length" :class="nada">Cargando estudiantes…</span>
            <span v-else-if="!estudiantesDe(r.id).length" :class="nada">Sin estudiantes vinculados aún</span>
            <div v-else class="flex flex-wrap gap-1.5">
              <span v-for="e in estudiantesDe(r.id).slice(0, 3)" :key="e.id" :class="tag">
                {{ e.primerNombre }} {{ e.primerApellido }}
              </span>
              <span v-if="estudiantesDe(r.id).length > 3" :class="[tag, 'font-data tabular-nums']">
                +{{ estudiantesDe(r.id).length - 3 }}
              </span>
            </div>
          </td>
          <td v-if="puedeGestionar" :class="[td, 'whitespace-nowrap text-right']">
            <div class="inline-flex items-center justify-end gap-1">
              <button
                type="button"
                :class="btnMini"
                :aria-label="'Editar ' + nomPersona(r)"
                @click="emit('editar', r)"
              >
                Editar
              </button>
              <button
                type="button"
                :class="[btnMini, '!text-error hover:!bg-error-soft']"
                :aria-label="'Eliminar ' + nomPersona(r)"
                @click="emit('eliminar', r)"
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