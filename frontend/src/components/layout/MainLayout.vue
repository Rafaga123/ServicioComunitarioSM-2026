<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppSidebar from './AppSidebar.vue'
import AppNavbar from './AppNavbar.vue'
import { cerrarSesion } from '@/services/auth'

// Controla el sidebar deslizante en móvil
const sidebarOpen = ref(false)

// Cierre automático por inactividad. Cualquier interacción del usuario
// reinicia el contador; al volver a la pestaña también se comprueba el tiempo.
const INACTIVIDAD_MS = 15 * 60 * 1000
const COMPROBAR_CADA_MS = 30 * 1000
const eventosActividad = ['pointerdown', 'keydown', 'wheel', 'touchstart']

const router = useRouter()
let ultimaActividad = Date.now()
let temporizador = null
let cerrando = false

const registrarActividad = () => {
  ultimaActividad = Date.now()
}

async function verificarInactividad() {
  if (cerrando || !localStorage.getItem('token')) return
  if (Date.now() - ultimaActividad < INACTIVIDAD_MS) return

  cerrando = true
  await cerrarSesion()
  router.push({ name: 'Login', query: { redirect: router.currentRoute.value.fullPath } })
}

const alCambiarVisibilidad = () => verificarInactividad()

onMounted(() => {
  eventosActividad.forEach((evento) => {
    window.addEventListener(evento, registrarActividad, { passive: true })
  })
  document.addEventListener('visibilitychange', alCambiarVisibilidad)
  temporizador = window.setInterval(verificarInactividad, COMPROBAR_CADA_MS)
})

onBeforeUnmount(() => {
  eventosActividad.forEach((evento) => {
    window.removeEventListener(evento, registrarActividad)
  })
  document.removeEventListener('visibilitychange', alCambiarVisibilidad)
  if (temporizador) window.clearInterval(temporizador)
})
</script>

<template>

    <div class="flex h-screen w-full overflow-hidden">

        <!-- Fondo oscuro en móvil: tocar fuera del menú lo cierra -->
        <div
            v-if="sidebarOpen"
            aria-hidden="true"
            class="fixed inset-0 z-30 bg-black/40 lg:hidden"
            @click="sidebarOpen = false"
        ></div>

        <!-- Sidebar (Columna Izquierda) -->
        <AppSidebar :open="sidebarOpen" @close="sidebarOpen = false" />

        <!-- Contenedor Derecho (Navbar + Main) -->
        <div class="flex min-w-0 flex-1 flex-col overflow-hidden">

            <!-- Navbar (Fila Superior) -->
            <AppNavbar @toggle-sidebar="sidebarOpen = !sidebarOpen" />

            <main class="flex-1 overflow-y-auto p-6 md:p-8">
                <RouterView />
            </main>
        </div>
    </div>
</template>
