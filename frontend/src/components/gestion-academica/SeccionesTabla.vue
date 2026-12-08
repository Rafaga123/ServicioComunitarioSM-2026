<script setup>
import { computed } from 'vue'
import { etiquetaNivel } from '@/services/auth'
import { LETRAS_POR_FORMATO, etiquetaFormato, formatoSecciones } from '@/services/secciones'
import { th, td, btnMini, tag, nada, sinRes } from './estilos'

const props = defineProps({
  filas: { type: Array, required: true },
  catalogo: { type: Array, default: () => [] },
  grados: { type: Array, default: () => [] },
  periodo: { type: [String, Number], default: '' },
  buscando: { type: Boolean, default: false },
  cargando: { type: Boolean, default: false },
  filtrando: { type: Boolean, default: false },
  puedeGestionar: { type: Boolean, default: false },
})

const emit = defineEmits(['editar', 'eliminar', 'crear', 'ver-horario', 'reiniciar'])

const ordenNivel = (nivel) => (nivel === 'ESCUELA' ? 0 : nivel === 'LICEO' ? 1 : 2)

// Agrupa por nivel -> grado, y clasifica cada grado en su formato del período.
const grupos = computed(() => {
  const porNivel = new Map()
  const porGradoId = new Map()

  const nuevaEntrada = (idGrado, gradoNumero, gradoNombre) => ({
    idGrado,
    gradoNumero,
    gradoNombre: gradoNombre || 'Grado',
    formato: formatoSecciones(props.catalogo, idGrado, props.periodo),
    porLetra: {},
  })

  for (const grado of props.grados) {
    const nivel = grado.nivel || 'OTRO'
    if (!porNivel.has(nivel)) porNivel.set(nivel, new Map())

    const entrada = nuevaEntrada(grado.id, grado.numero, grado.nombre)
    porNivel.get(nivel).set(grado.id, entrada)
    porGradoId.set(grado.id, { nivel, entrada })
  }

  for (const seccion of props.filas) {
    let destino = porGradoId.get(seccion.idGrado)
    if (!destino) {
      const nivel = seccion.nivel || 'OTRO'
      if (!porNivel.has(nivel)) porNivel.set(nivel, new Map())
      const entrada = nuevaEntrada(
        seccion.idGrado,
        seccion.gradoNumero,
        seccion.gradoNombre,
      )
      porNivel.get(nivel).set(seccion.idGrado, entrada)
      destino = { nivel, entrada }
      porGradoId.set(seccion.idGrado, destino)
    }
    destino.entrada.porLetra[seccion.letra] = seccion
  }

  return [...porNivel.entries()]
    .map(([nivel, grados]) => ({
      nivel,
      grados: [...grados.values()].sort(
        (a, b) =>
          (a.gradoNumero ?? 0) - (b.gradoNumero ?? 0) ||
          a.gradoNombre.localeCompare(b.gradoNombre),
      ),
    }))
    .sort((a, b) => ordenNivel(a.nivel) - ordenNivel(b.nivel))
})

const letrasDe = (grado) =>
  LETRAS_POR_FORMATO[grado.formato] ?? Object.keys(grado.porLetra).sort()
const seccionDe = (grado, letra) => grado.porLetra[letra] ?? null
const existentes = (grado) => Object.values(grado.porLetra)

const crear = (grado, formato) =>
  emit('crear', {
    idGrado: grado.idGrado,
    formato,
    periodoLectivo: props.periodo,
  })
</script>

<template>
  <p v-if="buscando && cargando" :class="sinRes">Buscando en todas las secciones…</p>
  <p v-else-if="buscando" :class="sinRes">No se pudo cargar la lista completa para filtrar.</p>
  <p v-else-if="filtrando && !filas.length" :class="sinRes">Ninguna sección coincide con el filtro.</p>

  <!-- Dos columnas paralelas (Escuela | Liceo) cuando ambos niveles están activos -->
  <div
    v-else
    class="grid grid-cols-1 items-start gap-5"
    :class="grupos.length > 1 ? 'xl:grid-cols-2' : ''"
  >
    <section
      v-for="grupo in grupos"
      :key="grupo.nivel"
      class="overflow-hidden rounded-ctl border border-line bg-surface"
    >
      <header class="flex items-center justify-between gap-2 border-b border-line bg-surface-head px-4 py-2.5">
        <h3 class="text-[13px] font-semibold tracking-[0.02em] text-ink">
          Nivel {{ etiquetaNivel(grupo.nivel) || grupo.nivel }}
        </h3>
        <span :class="tag" class="font-data tabular-nums">
          {{ grupo.grados.length }} {{ grupo.grados.length === 1 ? 'grado' : 'grados' }}
        </span>
      </header>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse">
          <thead>
            <tr>
              <th :class="[th, 'w-44 bg-surface']">Grado / año</th>
              <th :class="[th, 'bg-surface']">Secciones y acciones</th>
            </tr>
          </thead>
          <tbody class="[&>tr:last-child>td]:border-b-0">
            <tr
              v-for="grado in grupo.grados"
              :key="grado.idGrado ?? grado.gradoNombre"
              class="transition-colors hover:bg-surface-inset/60"
            >
              <td :class="[td, 'align-top font-semibold text-ink']">
                <span class="block leading-5">{{ grado.gradoNombre }}</span>
                <span
                  v-if="grado.formato !== 'sin-crear'"
                  class="mt-0.5 block text-[12px] font-normal text-ink-muted"
                >
                  {{ etiquetaFormato(grado.formato) }}
                </span>
              </td>

              <td :class="[td, 'align-top']">
                <!-- Sin secciones: botones compactos en fila sin tarjetas gigantes -->
                <div v-if="grado.formato === 'sin-crear'" class="flex flex-wrap items-center gap-2">
                  <template v-if="puedeGestionar">
                    <button
                      type="button"
                      class="inline-flex h-9 items-center rounded-ctl border border-dashed border-line-field bg-surface-inset px-3 text-[13px] font-medium text-ink-soft transition-colors hover:border-accent hover:bg-accent-soft hover:text-accent focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus"
                      @click="crear(grado, 'unica')"
                    >
                      + Única (U)
                    </button>
                    <button
                      type="button"
                      class="inline-flex h-9 items-center rounded-ctl border border-dashed border-line-field bg-surface-inset px-3 text-[13px] font-medium text-ink-soft transition-colors hover:border-accent hover:bg-accent-soft hover:text-accent focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus"
                      @click="crear(grado, 'dividida')"
                    >
                      + Dividida (A y B)
                    </button>
                  </template>
                  <p v-else :class="nada">Sin secciones registradas.</p>
                </div>

                <!-- Estado inconsistente -->
                <div v-else-if="grado.formato === 'inconsistente'" class="space-y-2">
                  <div class="flex flex-wrap items-center justify-between gap-2 rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-3 py-2 text-[12px] text-warn">
                    <span>
                      <b>Inconsistente:</b> {{ Object.keys(grado.porLetra).sort().join(', ') }}. Debe ser U, o A y B juntas.
                    </span>
                    <button
                      v-if="puedeGestionar"
                      type="button"
                      :class="[btnMini, '!text-error hover:!bg-error-soft']"
                      @click="emit('reiniciar', existentes(grado))"
                    >
                      Dar de baja y recrear
                    </button>
                  </div>
                </div>

                <!-- Formato válido: filas planas separadas por filete sin tarjetas anidadas -->
                <div v-else class="divide-y divide-line-soft">
                  <div
                    v-for="letra in letrasDe(grado)"
                    :key="letra"
                    class="flex flex-wrap items-center justify-between gap-2 py-1.5 first:pt-0 last:pb-0"
                  >
                    <div class="min-w-0">
                      <div class="flex items-center gap-2">
                        <span class="inline-flex h-6 min-w-6 items-center justify-center rounded-tag bg-shell px-1.5 font-data text-[12px] font-semibold text-surface">
                          {{ letra }}
                        </span>
                        <span class="text-[14px] font-medium text-ink">
                          Sección {{ letra }}
                        </span>
                      </div>
                      <p class="mt-0.5 pl-8 text-[12px] text-ink-muted">
                        <template v-if="seccionDe(grado, letra)?.docenteTitular">
                          Titular: <span class="text-ink-soft">{{ seccionDe(grado, letra).docenteTitular }}</span>
                        </template>
                        <template v-else-if="grupo.nivel === 'ESCUELA'">
                          Sin titular · Horario corrido
                        </template>
                        <template v-else>
                          Horario por bloques
                        </template>
                      </p>
                    </div>

                    <div class="flex shrink-0 flex-wrap items-center gap-1">
                      <button
                        v-if="grupo.nivel === 'LICEO' && seccionDe(grado, letra)"
                        type="button"
                        :class="btnMini"
                        @click="emit('ver-horario', seccionDe(grado, letra))"
                      >
                        Horario →
                      </button>
                      <button
                        v-if="puedeGestionar && seccionDe(grado, letra)"
                        type="button"
                        :class="[btnMini, '!text-ink-soft hover:!bg-surface-inset hover:!text-ink']"
                        @click="emit('editar', seccionDe(grado, letra))"
                      >
                        Editar
                      </button>
                      <button
                        v-if="puedeGestionar && seccionDe(grado, letra)"
                        type="button"
                        :class="[btnMini, '!text-error hover:!bg-error-soft']"
                        @click="emit('eliminar', seccionDe(grado, letra))"
                      >
                        Eliminar
                      </button>
                      <span v-if="!seccionDe(grado, letra)" :class="nada">Falta sección</span>
                    </div>
                  </div>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>