<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import {
  esAdministrador,
  nivelActual,
  etiquetaNivel,
} from '@/services/auth'
import {
  NIVELES_CIERRE,
  cerrarAnio,
  etiquetaNivelCierre,
  etiquetaPeriodo,
  periodoActivo,
} from '@/services/promocion'

const cargando = ref(true)
const error = ref('')
const aviso = ref('')
const periodos = reactive({ ESCUELA: null, LICEO: null })
const cerrando = reactive({ ESCUELA: false, LICEO: false })
const confirmacion = reactive({ abierta: false, nivel: null })
const resultado = ref(null)

const nivelesVisibles = computed(() =>
  esAdministrador.value
    ? NIVELES_CIERRE
    : NIVELES_CIERRE.filter((opcion) => opcion.valor === nivelActual.value),
)

const puedeCerrar = (nivel) => Boolean(periodos[nivel]?.anio && !periodos[nivel]?.cerrado)

async function cargarPeriodos() {
  cargando.value = true
  error.value = ''
  // El backend impone el nivel del coordinador: pedir el ajeno daría 403.
  const niveles = nivelesVisibles.value.map((opcion) => opcion.valor)
  try {
    const activos = await Promise.all(niveles.map((nivel) => periodoActivo(nivel)))
    niveles.forEach((nivel, indice) => {
      periodos[nivel] = activos[indice]
    })
  } catch (e) {
    error.value = e?.message || 'No se pudieron cargar los períodos activos.'
  } finally {
    cargando.value = false
  }
}

onMounted(cargarPeriodos)

function pedirCierre(nivel) {
  if (!puedeCerrar(nivel) || cerrando[nivel]) return
  aviso.value = ''
  resultado.value = null
  confirmacion.nivel = nivel
  confirmacion.abierta = true
}

function cancelarCierre() {
  if (confirmacion.nivel && cerrando[confirmacion.nivel]) return
  confirmacion.abierta = false
  confirmacion.nivel = null
}

async function confirmarCierre() {
  const nivel = confirmacion.nivel
  if (!nivel || cerrando[nivel]) return

  const periodo = periodos[nivel]
  cerrando[nivel] = true
  error.value = ''
  aviso.value = ''
  resultado.value = null

  try {
    const respuesta = await cerrarAnio(nivel, periodo.anio)
    resultado.value = {
      nivel: respuesta.nivel ?? nivel,
      periodoCerrado: respuesta.periodo_cerrado ?? periodo.anio,
      periodoActivado: respuesta.periodo_activado ?? Number(periodo.anio) + 1,
      promovidos: respuesta.estudiantes_promovidos ?? 0,
      egresados: respuesta.egresados ?? 0,
      secciones: respuesta.secciones_creadas ?? 0,
      asignaturas: respuesta.asignaturas_creadas ?? 0,
      advertencias: respuesta.advertencias ?? [],
    }
    confirmacion.abierta = false
    confirmacion.nivel = null
    await cargarPeriodos()
  } catch (e) {
    if (e?.status === 409) {
      // Otra sesión cerró el período: se recarga y NO se reintenta.
      confirmacion.abierta = false
      confirmacion.nivel = null
      aviso.value = 'El período ya fue cerrado por otra solicitud. Se actualizó el estado.'
      await cargarPeriodos()
    } else {
      error.value = e?.message || 'No se pudo completar el cierre del año.'
    }
  } finally {
    cerrando[nivel] = false
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-[1100px] font-sans text-[#1b2a2f]">
    <header class="mb-5">
      <p class="m-0 text-xs font-bold uppercase tracking-[0.14em] text-[#5b6a72]">
        Gestión Académica
      </p>
      <h1 class="mt-1 text-2xl font-bold text-[#1b2a47]">
        Promoción escolar y cierre de año
      </h1>
      <p class="mt-1 text-sm text-[#4a5a63]">
        Cada cierre promueve a los estudiantes al siguiente grado, egresa a quienes
        terminan el ciclo y activa el período siguiente. Es una operación definitiva.
      </p>
    </header>

    <p v-if="error" role="alert" class="mb-4 rounded-xl bg-[#fbd5d2] px-4 py-3 text-sm font-semibold text-[#8a1c14]">
      {{ error }}
      <button type="button" class="ml-2 font-bold underline" @click="cargarPeriodos">Reintentar</button>
    </p>

    <p v-if="aviso" role="status" class="mb-4 rounded-xl bg-[#faedc8] px-4 py-3 text-sm font-semibold text-[#72520b]">
      {{ aviso }}
    </p>

    <div
      v-if="resultado"
      role="status"
      class="mb-5 rounded-2xl border border-[#b7d8c4] bg-[#f2fbf5] p-5"
    >
      <h2 class="m-0 text-base font-bold text-[#285d3b]">
        Cierre de {{ etiquetaNivelCierre(resultado.nivel) }} completado
      </h2>
      <p class="mt-1 text-sm text-[#285d3b]">
        Período {{ etiquetaPeriodo(resultado.periodoCerrado) }} →
        {{ etiquetaPeriodo(resultado.periodoActivado) }}
      </p>
      <ul class="mt-3 grid gap-2 text-sm text-[#233E47] sm:grid-cols-2 lg:grid-cols-4">
        <li><b>{{ resultado.promovidos }}</b> estudiantes promovidos</li>
        <li><b>{{ resultado.egresados }}</b> egresados</li>
        <li><b>{{ resultado.secciones }}</b> secciones creadas</li>
        <li><b>{{ resultado.asignaturas }}</b> asignaturas creadas</li>
      </ul>
      <ul v-if="resultado.advertencias.length" class="mt-3 list-disc pl-5 text-xs text-[#72520b]">
        <li v-for="(advertencia, indice) in resultado.advertencias" :key="indice">
          {{ advertencia }}
        </li>
      </ul>
    </div>

    <div class="grid gap-5 md:grid-cols-2">
      <section
        v-for="opcion in nivelesVisibles"
        :key="opcion.valor"
        class="flex flex-col rounded-2xl border border-[#e3e8ee] bg-white p-6 shadow-sm"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="m-0 text-lg font-bold text-[#1b2a47]">
              {{ opcion.etiqueta }}
            </h2>
            <p class="mt-1 text-sm text-[#4a5a63]">{{ opcion.descripcion }}</p>
          </div>
          <span
            class="rounded-full px-3 py-1 text-xs font-bold"
            :class="periodos[opcion.valor]?.cerrado
              ? 'bg-[#e4e7ee] text-[#5b6a72]'
              : 'bg-[#eef1fa] text-[#253d9f]'"
          >
            {{ periodos[opcion.valor]?.cerrado ? 'Cerrado' : 'En curso' }}
          </span>
        </div>

        <div class="mt-5 rounded-xl border border-[#d5dbe6] bg-[#f6f9fe] px-4 py-3">
          <p class="m-0 text-xs font-semibold text-[#5b6a72]">Período que cierra</p>
          <p class="m-0 text-lg font-bold text-[#1b2a47]">
            {{ cargando ? 'Cargando…' : etiquetaPeriodo(periodos[opcion.valor]?.anio) }}
          </p>
          <p class="mt-1 text-xs text-[#5b6a72]">
            Nuevo período: {{ etiquetaPeriodo(Number(periodos[opcion.valor]?.anio) + 1 || null) }}
          </p>
        </div>

        <p v-if="!esAdministrador && nivelActual !== opcion.valor" class="mt-3 text-xs text-[#5b6a72]">
          Solo el coordinador de {{ etiquetaNivelCierre(opcion.valor) }} puede cerrar este nivel.
        </p>

        <button
          type="button"
          class="mt-auto min-h-11 rounded-xl bg-[#2c4a7a] px-4 pt-3 pb-3 text-sm font-bold text-white transition hover:bg-[#233d68] disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="cargando || !puedeCerrar(opcion.valor) || cerrando[opcion.valor]"
          @click="pedirCierre(opcion.valor)"
        >
          {{ cerrando[opcion.valor] ? 'Cerrando…' : 'Cerrar año' }}
        </button>
      </section>
    </div>

    <p class="mt-5 text-xs text-[#5b6a72]">
      Nivel de la sesión: {{ etiquetaNivel(nivelActual) || 'Todos los niveles' }}.
      El cierre no genera PDFs; los listados se descargan desde Gestión Académica.
    </p>

    <Teleport to="body">
      <div
        v-if="confirmacion.abierta"
        class="fixed inset-0 z-50 grid place-items-center bg-[#0f1f24]/60 p-4 font-sans"
        @keydown.esc="cancelarCierre"
      >
        <div role="alertdialog" aria-modal="true" aria-label="Confirmar cierre de año" class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
          <h2 class="text-lg font-bold text-[#233E47]">
            Cerrar {{ etiquetaNivelCierre(confirmacion.nivel) }}
          </h2>
          <p class="mt-2 text-sm text-[#4a5a63]">
            Se cerrará el período
            <b>{{ etiquetaPeriodo(periodos[confirmacion.nivel]?.anio) }}</b>
            y se activará el siguiente. Esta acción es definitiva y no se puede deshacer.
          </p>
          <div class="mt-5 flex justify-end gap-3">
            <button
              type="button"
              class="min-h-10 rounded-lg border border-[#c8cbd1] bg-white px-4 text-sm font-semibold text-[#414752] hover:bg-[#f4f5f7]"
              :disabled="cerrando[confirmacion.nivel]"
              @click="cancelarCierre"
            >
              Cancelar
            </button>
            <button
              type="button"
              class="min-h-10 rounded-lg bg-[#b42318] px-4 text-sm font-bold text-white hover:bg-[#8f1c12] disabled:cursor-not-allowed disabled:opacity-60"
              :disabled="cerrando[confirmacion.nivel]"
              @click="confirmarCierre"
            >
              {{ cerrando[confirmacion.nivel] ? 'Cerrando…' : 'Confirmar cierre' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>
