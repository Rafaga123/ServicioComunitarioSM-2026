<script setup>
import { computed, onUnmounted, ref } from 'vue'
// Las imágenes se importan para que Vite resuelva bien la ruta (src/assets/)
import fondo from '../assets/fachada.jpg'
import logo from '../assets/logo santa marta.png'
import { useRoute, useRouter } from 'vue-router'
import { iniciarSesion } from '@/services/auth'
const router = useRouter()
const route = useRoute()

// 1. Declaración del estado reactivo del componente
const username = ref('')
const password = ref('')

// Variable para controlar la visibilidad de la contraseña
const showPassword = ref(false)

// Estado del envío: feedback visual mientras se autentica
const loading = ref(false)
const error = ref('')

// El login usa fetch directo (no apiFetch), así que el Retry-After del 429
// se aplica aquí: el botón queda inactivo hasta que termine el bloqueo.
const segundosBloqueo = ref(0)
let temporizadorBloqueo = null
let finBloqueo = 0
const textoBoton = computed(() =>
  loading.value
    ? 'Ingresando…'
    : segundosBloqueo.value > 0
      ? `Espera ${segundosBloqueo.value} s`
      : 'Ingresar',
)

const detenerBloqueo = () => {
  if (temporizadorBloqueo) {
    clearInterval(temporizadorBloqueo)
    temporizadorBloqueo = null
  }
}

const aplicarBloqueo = (retryAfter) => {
  const segundos = Number.parseInt(retryAfter, 10)
  if (!Number.isFinite(segundos) || segundos <= 0) return

  detenerBloqueo()
  segundosBloqueo.value = segundos
  finBloqueo = Date.now() + segundos * 1000
  temporizadorBloqueo = setInterval(() => {
    const restante = Math.max(0, Math.ceil((finBloqueo - Date.now()) / 1000))
    segundosBloqueo.value = restante
    if (restante === 0) detenerBloqueo()
  }, 250)
}

onUnmounted(detenerBloqueo)

// 2. Función que intercepta el envío del formulario
const handleLogin = async () => {
  if (segundosBloqueo.value > 0) return
  error.value = ''
  loading.value = true

  try{
    const formData = new URLSearchParams()
    formData.append('username', username.value)   // FastAPI busca estrictamente 'username'
    formData.append('password', password.value)

    // Ruta relativa: en desarrollo la resuelve el proxy de vite.config.js
    const response = await fetch('/api/auth/login',{
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: formData
    })

    if(!response.ok){
      if (response.status === 429) {
        // El backend envía Retry-After en segundos; no reintentamos solos.
        aplicarBloqueo(response.headers.get('Retry-After'))
        error.value =
          segundosBloqueo.value > 0
            ? `Demasiados intentos. Intenta de nuevo en ${segundosBloqueo.value} s.`
            : 'Demasiados intentos. Intenta de nuevo en unos segundos.'
        return
      }
      // 502/503/504 los devuelve el proxy cuando el backend no responde.
      throw new Error(
        response.status === 401
          ? 'Usuario o contraseña incorrectos.'
          : response.status >= 500
            ? 'No se pudo conectar con el servidor. Verifica que la API esté encendida.'
            : 'No se pudo iniciar sesión. Intenta de nuevo.',
      )
    }

    const data = await response.json()
    // Guarda el token y decodifica rol/nivel para el resto de la sesión.
    iniciarSesion(data.access_token)

    // Si el guard nos mandó aquí desde otra ruta, volvemos allí.
    // Si el rol no tiene permiso para esa ruta, el guard lo devuelve a su inicio.
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : null
    router.push(redirect || { name: 'dashboard' })

  }catch(err){
    // Cuando el backend está apagado o el proxy no resuelve, fetch lanza un
    // TypeError con un mensaje técnico en inglés; lo traducimos.
    error.value =
      err instanceof TypeError
        ? 'No se pudo conectar con el servidor. Verifica que la API esté encendida.'
        : err.message || 'No se pudo iniciar sesión'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="relative min-h-screen overflow-hidden bg-[#13264d]">
    <!-- Foto de fondo -->
    <img :src="fondo" alt="" class="absolute inset-0 h-full w-full object-cover" />

    <!-- Capa oscura azulada para que la tarjeta y el texto resalten -->
    <div
      aria-hidden="true"
      class="absolute inset-0 bg-linear-to-b from-[#0b1633]/80 via-[#13264d]/60 to-[#13264d]/70"
    ></div>

    <!-- Logo + nombre (esquina superior izquierda) -->
    <header class="absolute left-0 top-0 z-10 flex items-center gap-3 p-5 md:p-8">
      <img
        :src="logo"
        alt="Escudo de la Unidad Educativa Santa Marta"
        class="h-14 w-14 object-contain drop-shadow-[0_4px_12px_rgba(0,0,0,0.5)] md:h-16 md:w-16"
      />
      <div class="leading-tight text-white drop-shadow-[0_2px_8px_rgba(0,0,0,0.6)]">
        <p class="text-xs font-medium uppercase tracking-[0.18em] text-white/90">
          Unidad Educativa Privada
        </p>
        <p class="text-xl font-bold md:text-2xl">Santa Marta</p>
      </div>
    </header>

    <!-- Tarjeta central -->
    <main
      class="relative z-10 flex min-h-screen flex-col items-center justify-center px-4 pb-10 pt-28"
    >
      <section
        class="relative w-full max-w-105 overflow-hidden rounded-3xl bg-white px-7 py-10 shadow-[0_30px_80px_rgba(8,21,65,0.5)] ring-1 ring-white/40 sm:px-10"
      >
        <!-- Franja de color con la paleta -->
        <div
          aria-hidden="true"
          class="absolute inset-x-0 top-0 h-1.5 bg-linear-to-r from-[#ccd5ae] via-[#91a5c9] to-[#b4d0f8]"
        ></div>

        <form @submit.prevent="handleLogin" class="flex flex-col gap-5">
          <div class="flex flex-col items-center text-center">
            <h1 class="text-[28px] font-bold text-[#1b2a47]">Iniciar sesión</h1>
            <p class="mt-1 text-[15px] text-[#4a5876]">Ingresa con tu usuario asignado</p>
          </div>

          <!-- Error de autenticación -->
          <p
            v-if="error"
            role="alert"
            class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700"
          >
            {{ error }}
          </p>

          <p
            v-if="route.query.clave === 'actualizada'"
            role="status"
            class="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700"
          >
            Contraseña actualizada. Ingresa con la nueva clave.
          </p>

          <!-- Usuario -->
          <div class="flex flex-col gap-1.5">
            <label for="usuario" class="text-sm font-semibold text-[#2c4a7a]">Usuario</label>
            <div class="relative">
              <svg
                aria-hidden="true"
                class="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#6b7a99]"
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21c0-4 4-6 8-6s8 2 8 6" />
              </svg>
              <input
                v-model="username"
                id="usuario"
                type="text"
                placeholder="Tu usuario"
                autocomplete="username"
                required
                class="h-12 w-full rounded-xl border border-[#c5cee0] bg-[#f5f8fd] pl-11 pr-4 text-base font-medium text-[#1b2a47] transition placeholder:text-[#5b6882] focus:border-[#2c4a7a] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#b4d0f8]/70"
              />
            </div>
          </div>

          <!-- Contraseña -->
          <div class="flex flex-col gap-1.5">
            <label for="clave" class="text-sm font-semibold text-[#2c4a7a]">Contraseña</label>
            <div class="relative">
              <svg
                aria-hidden="true"
                class="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#6b7a99]"
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <rect x="4" y="11" width="16" height="10" rx="2" />
                <path d="M8 11V8a4 4 0 0 1 8 0v3" />
              </svg>
              <input
                v-model="password"
                id="clave"
                :type="showPassword ? 'text' : 'password'"
                placeholder="Tu contraseña"
                autocomplete="current-password"
                required
                class="h-12 w-full rounded-xl border border-[#c5cee0] bg-[#f5f8fd] pl-11 pr-12 text-base font-medium text-[#1b2a47] transition placeholder:text-[#5b6882] focus:border-[#2c4a7a] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#b4d0f8]/70"
              />

              <!-- Botón para alternar visibilidad -->
              <button
                type="button"
                @click="showPassword = !showPassword"
                :aria-label="showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'"
                :aria-pressed="showPassword"
                class="absolute right-1.5 top-1/2 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-lg text-[#6b7a99] hover:text-[#2c4a7a] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#2c4a7a]"
              >
                <svg
                  v-if="!showPassword"
                  aria-hidden="true"
                  width="22"
                  height="22"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                  <circle cx="12" cy="12" r="3" />
                </svg>
                <svg
                  v-else
                  aria-hidden="true"
                  width="22"
                  height="22"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                >
                  <path
                    d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"
                  />
                  <line x1="1" y1="1" x2="23" y2="23" />
                </svg>
              </button>
            </div>
          </div>

          <button
            type="submit"
            :disabled="loading || segundosBloqueo > 0"
            class="mt-1 h-13 rounded-xl bg-[#2c4a7a] text-[17px] font-bold text-white shadow-[0_8px_20px_rgba(44,74,122,0.35)] transition hover:bg-[#233d68] active:scale-[0.99] focus-visible:outline focus-visible:outline-[3px] focus-visible:outline-offset-[3px] focus-visible:outline-[#91a5c9] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {{ textoBoton }}
          </button>

          <p class="text-center text-[13.5px] leading-relaxed text-[#4a5876]">
            ¿Olvidaste tu contraseña?
            <span aria-disabled="true" class="cursor-not-allowed font-bold text-[#5b6a72]">
              Contacta al administrador
            </span>
          </p>
        </form>
      </section>

      <!-- <p class="mt-6 text-center text-sm text-white/90 drop-shadow-[0_1px_4px_rgba(0,0,0,0.6)]">Acceso solo desde la red del colegio</p> -->
    </main>
  </div>
</template>
