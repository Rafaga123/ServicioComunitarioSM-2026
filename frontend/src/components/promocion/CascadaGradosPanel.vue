<template>
  <aside :class="[card, 'p-5']">
    <div class="mb-4 border-b border-[#e3e8ee] pb-3">
      <h2 class="text-sm font-bold uppercase tracking-wider text-[#233E47]">
        Orden de Traspaso
      </h2>
      <p class="mt-1 text-xs leading-relaxed text-[#5b6a72]">
        Procesa desde 5to Año hacia abajo para liberar cupos sin choques.
      </p>
    </div>

    <ol class="space-y-2">
      <li
        v-for="(grado, index) in grados"
        :key="grado.id"
      >
        <button
          type="button"
          :disabled="!puedeSeleccionar(index)"
          :aria-current="gradoActivo?.id === grado.id ? 'step' : undefined"
          class="flex w-full items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left transition-colors active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#3454c5] focus-visible:ring-offset-2 motion-reduce:active:transform-none"
          :class="clasesItem(grado, index)"
          @click="$emit('seleccionar', grado)"
        >
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <span class="truncate text-sm font-bold" :title="grado.nombre">
                {{ grado.nombre }}
              </span>
              <span
                v-if="grado.numero === 11"
                class="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                :class="
                  gradoActivo?.id === grado.id
                    ? 'bg-white/20 text-white'
                    : 'bg-[#b4d0f8] text-[#233E47]'
                "
              >
                Egreso
              </span>
              <span
                v-else-if="grado.numero === 6"
                class="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                :class="
                  gradoActivo?.id === grado.id
                    ? 'bg-white/20 text-white'
                    : 'bg-[#b4d0f8] text-[#233E47]'
                "
              >
                Pasa a 1er Año
              </span>
            </div>
            <p class="mt-0.5 text-xs opacity-85 tabular-nums">
              {{ grado.procesado ? 'Nivel limpiado' : `${grado.total_estudiantes} alumnos activos` }}
            </p>
          </div>

          <span
            class="shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold"
            :class="badgeEstado(grado, index)"
          >
            {{ textoEstado(grado, index) }}
          </span>
        </button>
      </li>
    </ol>
  </aside>
</template>

<script setup>
import { card } from '@/components/gestion-academica/estilos.js'

const props = defineProps({
  grados: { type: Array, required: true },
  gradoActivo: { type: Object, default: null },
})

defineEmits(['seleccionar'])

function puedeSeleccionar(index) {
  if (props.grados[index].procesado) return true
  for (let i = 0; i < index; i++) {
    if (!props.grados[i].procesado) return false
  }
  return true
}

function clasesItem(grado, index) {
  const activo = props.gradoActivo?.id === grado.id
  if (activo) {
    return 'bg-[#233E47] text-white border-[#233E47] shadow-sm'
  }
  if (grado.procesado) {
    return 'bg-emerald-50/80 text-emerald-950 border-emerald-200 hover:bg-emerald-100/70'
  }
  if (!puedeSeleccionar(index)) {
    return 'bg-[#f8fafc] text-[#5b6a72] border-[#e3e8ee] cursor-not-allowed opacity-65 active:transform-none'
  }
  return 'bg-white text-[#1b2a2f] border-[#d5dbe6] hover:border-[#233E47] hover:bg-[#eef3fb]'
}

function textoEstado(grado, index) {
  if (grado.procesado) return 'Listo'
  if (props.gradoActivo?.id === grado.id) return 'Activo'
  return puedeSeleccionar(index) ? 'Siguiente' : 'Bloqueado'
}

function badgeEstado(grado, index) {
  if (props.gradoActivo?.id === grado.id) return 'bg-white/20 text-white'
  if (grado.procesado) return 'bg-emerald-100 text-emerald-800'
  return puedeSeleccionar(index)
    ? 'bg-[#fdebc0] text-[#6b4200]'
    : 'bg-[#eef2f6] text-[#5b6a72]'
}
</script>