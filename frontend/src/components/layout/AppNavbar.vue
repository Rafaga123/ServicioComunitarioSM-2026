<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Bars3Icon, QuestionMarkCircleIcon } from '@heroicons/vue/24/outline'

const emit = defineEmits(['toggle-sidebar'])

const route = useRoute()
const enAyuda = computed(() => route.name === 'ayuda')
</script>

<template>
  <header class="flex h-16 w-full items-center justify-between gap-3 bg-white px-4 shadow-sm sm:px-6">
    <div class="flex min-w-0 items-center gap-3">
      <!-- Solo visible en móvil: abre el sidebar deslizante -->
      <button
        type="button"
        aria-label="Abrir menú"
        class="rounded-lg p-2 text-gray-500 transition-colors hover:bg-gray-100 hover:text-[#233E47] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#91a5c9] lg:hidden"
        @click="emit('toggle-sidebar')"
      >
        <Bars3Icon class="h-6 w-6" aria-hidden="true" />
      </button>

      <img
        src="../../assets/logo santa marta.png"
        alt="Logo Santa Marta"
        class="h-9 w-9 shrink-0 object-contain drop-shadow-sm"
      />

      <!-- hidden sm:block oculta el texto en celulares para que no colapse la barra -->
      <span class="hidden truncate text-sm font-bold text-[#233E47] sm:block">
        Unidad Educativa Privada Santa Marta
      </span>
    </div>

    <RouterLink
      :to="{ name: 'ayuda' }"
      aria-label="Abrir la ayuda del sistema"
      class="inline-flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#91a5c9]"
      :class="enAyuda
        ? 'bg-[#e4ecf8] text-[#233E47]'
        : 'text-[#4a5a63] hover:bg-gray-100 hover:text-[#233E47]'"
    >
      <QuestionMarkCircleIcon class="h-5 w-5" aria-hidden="true" />
      <span class="hidden sm:inline">Ayuda</span>
    </RouterLink>
  </header>
</template>
