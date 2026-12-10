<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import {
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MagnifyingGlassIcon,
  PlusIcon,
  UserCircleIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import { useRecursoPaginado } from '@/composables/useRecursoPaginado'
import { norm } from '@/components/gestion-academica/helpers'
import { card, inp, lbl, btnP, btnS, btnPag } from '@/components/gestion-academica/estilos'
import UsuariosTabla from '@/components/usuarios/UsuariosTabla.vue'
import { cargarPerfil, cerrarSesion } from '@/services/auth'
import {
  listarUsuarios,
  listarTodosUsuarios,
  crearUsuario,
  actualizarUsuario,
  actualizarMisDatos,
  eliminarUsuario,
  transferirAdmin,
  cambiarMiClave,
  restablecerClaveUsuario,
  ROLES_ASIGNABLES,
  ROLES_USUARIO,
  NIVELES,
  ESPECIALIDADES,
  etiquetaRol,
  etiquetaNivel,
} from '@/services/usuarios'

const POR_PAGINA = 10

// Filtros: rol y nivel los aplica el backend; el nombre se filtra en cliente
// sobre la lista completa porque /usuarios/ no tiene búsqueda por texto.
const filtroNombre = ref('')
const filtroRol = ref('')
const filtroNivel = ref('')
const pagina = ref(1)
const datos = reactive({ usuarios: [] })

const usuarios = useRecursoPaginado({
  listar: (args) => listarUsuarios({
    ...args,
    rol: filtroRol.value || undefined,
  }),
  listarTodos: (args) => listarTodosUsuarios({
    ...args,
    rol: filtroRol.value || undefined,
  }),
  getNivel: () => filtroNivel.value,
  asignar: (items) => { datos.usuarios = items },
  porDefecto: POR_PAGINA,
})
const api = usuarios.estado

const aviso = ref('')
let temporizadorAviso = null

const mostrarAviso = (mensaje) => {
  aviso.value = mensaje
  clearTimeout(temporizadorAviso)
  if (!mensaje) return
  temporizadorAviso = setTimeout(() => {
    aviso.value = ''
  }, 4500)
}

const cerrarAviso = () => {
  clearTimeout(temporizadorAviso)
  aviso.value = ''
}

const busqueda = computed(() => norm(filtroNombre.value).trim())
const filtrando = computed(() => busqueda.value !== '')
const hayFiltros = computed(() =>
  Boolean(busqueda.value || filtroRol.value || filtroNivel.value),
)
const filtrados = computed(() =>
  filtrando.value
    ? api.todos.filter((u) => norm(u.nombre).includes(busqueda.value))
    : [],
)
const buscando = computed(() => filtrando.value && !api.todosListo)
const cargando = computed(() => api.loading || api.cargandoTodos)

const resumenAlcance = computed(() => {
  const partes = []
  if (filtroRol.value) partes.push(etiquetaRol(filtroRol.value))
  if (filtroNivel.value) partes.push(etiquetaNivel(filtroNivel.value))
  if (busqueda.value) partes.push(`«${filtroNombre.value.trim()}»`)
  return partes.length ? partes.join(' · ') : 'Todos los roles y niveles'
})

// Paginación del servidor salvo cuando hay búsqueda: ahí se pagina en cliente.
const totalFiltrado = computed(() => (filtrando.value ? filtrados.value.length : api.total))
const totalPaginas = computed(() => Math.max(1, Math.ceil(totalFiltrado.value / api.size)))
const pg = computed(() => Math.min(filtrando.value ? pagina.value : api.page, totalPaginas.value))
const filasPagina = computed(() => {
  if (!filtrando.value) return datos.usuarios
  const inicio = (pg.value - 1) * api.size
  return filtrados.value.slice(inicio, inicio + api.size)
})
const desde = computed(() => (totalFiltrado.value ? (pg.value - 1) * api.size + 1 : 0))
const hasta = computed(() => Math.min(pg.value * api.size, totalFiltrado.value))

const botonesPagina = computed(() => {
  const total = totalPaginas.value
  const actual = pg.value
  const nums = [
    ...new Set([1, total, actual - 1, actual, actual + 1].filter((n) => n >= 1 && n <= total)),
  ].sort((a, b) => a - b)
  const out = []
  nums.forEach((n, i) => {
    if (i && n - nums[i - 1] > 1) out.push('…')
    out.push(n)
  })
  return out
})

const irPagina = (n) => {
  const destino = Math.min(Math.max(1, n), totalPaginas.value)
  if (filtrando.value) {
    pagina.value = destino
    return
  }
  if (destino !== api.page) usuarios.cargar(destino)
}

// Al escribir se necesita la lista completa; el resto de filtros recarga la API.
watch(filtroNombre, () => {
  pagina.value = 1
  cerrarAviso()
  if (filtrando.value && !api.todosListo && !api.cargandoTodos) usuarios.cargarTodos()
})
watch([filtroRol, filtroNivel], () => {
  pagina.value = 1
  cerrarAviso()
  usuarios.reiniciar()
  usuarios.cargar(1)
  // Si además hay búsqueda por nombre, la caché usada para filtrar también
  // tiene que recargarse con el nuevo rol/nivel.
  if (filtrando.value) usuarios.cargarTodos()
})
watch(() => api.size, () => {
  pagina.value = 1
  usuarios.cargar(1)
})

const busquedaRef = ref(null)

onMounted(() => {
  usuarios.cargar(1)
  if (window.matchMedia('(min-width: 1024px)').matches) {
    nextTick(() => busquedaRef.value?.focus())
  }
})

onBeforeUnmount(() => {
  clearTimeout(temporizadorAviso)
})

const esAdmin = (usuario) => usuario?.rol === 'ADMINISTRADOR'

const limpiarFiltros = () => {
  filtroNombre.value = ''
  filtroRol.value = ''
  filtroNivel.value = ''
  pagina.value = 1
}

const recargar = () => {
  if (filtrando.value) {
    usuarios.cargar(1)
    usuarios.cargarTodos()
  } else {
    usuarios.cargar(pg.value)
  }
}

const trasCambio = async (mensaje) => {
  mostrarAviso(mensaje)
  await usuarios.refrescar({ conTodos: filtrando.value })
}

// ───────────── Alta y edición (un solo panel) ─────────────
const panel = reactive({ abierto: false, modo: 'crear', guardando: false })
const form = reactive({
  id: null,
  nombre: '',
  rol: '',
  nivel: '',
  especialidad: '',
  clave: '',
  confirmar: '',
})
const errorForm = ref('')
const panelRef = ref(null)
const tituloPanel = computed(() => (panel.modo === 'crear' ? 'Nuevo usuario' : 'Editar usuario'))

const requiereEspecialidad = computed(() => form.rol === 'COORDINADOR')

// La secretaría no lleva área: al cambiar de rol se limpia para no enviar un
// valor que el backend rechazaría.
watch(requiereEspecialidad, (requiere) => {
  if (!requiere) form.especialidad = ''
})

const formVacio = () => ({
  id: null,
  nombre: '',
  rol: '',
  nivel: '',
  especialidad: '',
  clave: '',
  confirmar: '',
})

const enfocarPanel = () => {
  nextTick(() => panelRef.value?.querySelector('input, select')?.focus())
}

const abrirCrear = () => {
  Object.assign(form, formVacio())
  errorForm.value = ''
  panel.modo = 'crear'
  panel.abierto = true
  enfocarPanel()
}

const abrirEditar = (usuario) => {
  if (esAdmin(usuario)) return
  Object.assign(form, {
    ...formVacio(),
    id: usuario.id,
    nombre: usuario.nombre,
    rol: usuario.rol,
    nivel: usuario.nivel || '',
    especialidad: usuario.especialidad || '',
  })
  errorForm.value = ''
  panel.modo = 'editar'
  panel.abierto = true
  enfocarPanel()
}

const cerrarPanel = () => {
  if (panel.guardando) return
  panel.abierto = false
  errorForm.value = ''
}

const guardar = async () => {
  if (panel.guardando) return
  errorForm.value = ''

  if (!form.nombre.trim() || !form.rol || !form.nivel) {
    errorForm.value = 'El usuario, el rol y el nivel son obligatorios.'
    return
  }
  if (requiereEspecialidad.value && !form.especialidad) {
    errorForm.value = 'Indica la especialidad del coordinador.'
    return
  }

  const creando = panel.modo === 'crear'
  if (creando) {
    if (form.clave.length < 8 || form.clave.length > 72) {
      errorForm.value = 'La contraseña debe tener entre 8 y 72 caracteres.'
      return
    }
    if (form.clave !== form.confirmar) {
      errorForm.value = 'Las contraseñas no coinciden.'
      return
    }
  }

  panel.guardando = true
  try {
    if (creando) {
      await crearUsuario({
        nombre: form.nombre,
        clave: form.clave,
        rol: form.rol,
        nivel: form.nivel,
        especialidad: form.especialidad,
      })
      panel.abierto = false
      await trasCambio('Usuario creado correctamente.')
    } else {
      await actualizarUsuario(form.id, {
        nombre: form.nombre,
        rol: form.rol,
        nivel: form.nivel,
        especialidad: form.especialidad,
      })
      panel.abierto = false
      await trasCambio('Usuario actualizado correctamente.')
    }
  } catch (error) {
    errorForm.value = error?.message || (creando
      ? 'No se pudo crear el usuario.'
      : 'No se pudo actualizar el usuario.')
  } finally {
    panel.guardando = false
  }
}

// ───────────── Baja ─────────────
const confirmacion = reactive({ abierta: false, usuario: null })
const confirmacionRef = ref(null)
const errorBaja = ref('')

const pedirBaja = async (usuario) => {
  if (esAdmin(usuario)) return
  confirmacion.usuario = usuario
  errorBaja.value = ''
  confirmacion.abierta = true
  await nextTick()
  confirmacionRef.value?.focus()
}

const cerrarBaja = () => {
  confirmacion.abierta = false
  confirmacion.usuario = null
  errorBaja.value = ''
}

const confirmarBaja = async () => {
  errorBaja.value = ''
  try {
    await eliminarUsuario(confirmacion.usuario.id)
    cerrarBaja()
    await trasCambio('Usuario dado de baja correctamente.')
  } catch (error) {
    errorBaja.value = error?.message || 'No se pudo dar de baja al usuario.'
  }
}

// ───────────── Transferencia de administrador ─────────────
const confirmacionTransferencia = reactive({ abierta: false, usuario: null })
const transferenciaRef = ref(null)
const transfiriendo = ref(false)
const errorTransferencia = ref('')

const pedirTransferencia = async (usuario) => {
  if (esAdmin(usuario)) return
  confirmacionTransferencia.usuario = usuario
  errorTransferencia.value = ''
  confirmacionTransferencia.abierta = true
  await nextTick()
  transferenciaRef.value?.focus()
}

const cerrarTransferencia = () => {
  if (transfiriendo.value) return
  confirmacionTransferencia.abierta = false
  confirmacionTransferencia.usuario = null
  errorTransferencia.value = ''
}

const confirmarTransferencia = async () => {
  if (transfiriendo.value) return
  transfiriendo.value = true
  errorTransferencia.value = ''
  try {
    await transferirAdmin(confirmacionTransferencia.usuario.id)
    // El backend inhabilita al administrador saliente: la sesión local ya no
    // sirve y debe iniciarse con la cuenta entrante.
    await cerrarSesion({ revocar: false })
    window.location.assign('/login')
  } catch (error) {
    errorTransferencia.value = error?.message || 'No se pudo transferir el rol.'
    transfiriendo.value = false
  }
}

// ───────────── Mi cuenta ─────────────
const miCuenta = reactive({
  abierta: false,
  guardandoDatos: false,
  guardandoClave: false,
})
const miCuentaRef = ref(null)
const formDatos = reactive({ nombre: '' })
const errorDatos = ref('')
const errorClave = ref('')
const formClave = reactive({ actual: '', nueva: '', confirmar: '' })

const nombreMiCuentaValido = computed(() => {
  const nombre = formDatos.nombre.trim()
  return nombre.length >= 1 && nombre.length <= 100
})

const abrirMiCuenta = async () => {
  errorDatos.value = ''
  errorClave.value = ''
  Object.assign(formClave, { actual: '', nueva: '', confirmar: '' })
  miCuenta.guardandoDatos = false
  miCuenta.guardandoClave = false
  miCuenta.abierta = true
  await nextTick()
  miCuentaRef.value?.querySelector('input')?.focus()
  const perfil = await cargarPerfil()
  formDatos.nombre = perfil?.nombre ?? ''
}

const cerrarMiCuenta = () => {
  if (miCuenta.guardandoDatos || miCuenta.guardandoClave) return
  miCuenta.abierta = false
  errorDatos.value = ''
  errorClave.value = ''
  formDatos.nombre = ''
  Object.assign(formClave, { actual: '', nueva: '', confirmar: '' })
}

const guardarMisDatos = async () => {
  if (miCuenta.guardandoDatos) return
  errorDatos.value = ''

  if (!nombreMiCuentaValido.value) {
    errorDatos.value = 'El nombre de usuario debe tener entre 1 y 100 caracteres.'
    return
  }

  miCuenta.guardandoDatos = true
  try {
    await actualizarMisDatos({ nombre: formDatos.nombre })
    await cargarPerfil()
    await trasCambio('Tus datos se actualizaron correctamente.')
  } catch (error) {
    errorDatos.value = [404, 405].includes(error?.status)
      ? 'La edición del nombre aún no está disponible en el backend. Falta el endpoint PUT /api/usuarios/me/datos.'
      : error?.message || 'No se pudo actualizar tu nombre de usuario.'
  } finally {
    miCuenta.guardandoDatos = false
  }
}

const guardarClave = async () => {
  if (miCuenta.guardandoClave) return
  errorClave.value = ''
  if (!formClave.actual) {
    errorClave.value = 'Indica tu contraseña actual.'
    return
  }
  if (formClave.nueva.length < 8 || formClave.nueva.length > 72) {
    errorClave.value = 'La nueva contraseña debe tener entre 8 y 72 caracteres.'
    return
  }
  if (formClave.nueva !== formClave.confirmar) {
    errorClave.value = 'Las contraseñas nuevas no coinciden.'
    return
  }

  miCuenta.guardandoClave = true
  try {
    await cambiarMiClave({ claveActual: formClave.actual, claveNueva: formClave.nueva })
    // El backend revoca todas las sesiones al cambiar la clave, incluida la
    // actual. Limpiamos el token local y pedimos login con la nueva clave.
    await cerrarSesion({ revocar: false })
    window.location.assign('/login?clave=actualizada')
  } catch (error) {
    errorClave.value = error?.message || 'No se pudo cambiar la contraseña.'
  } finally {
    miCuenta.guardandoClave = false
  }
}

// ───────────── Reset de clave de otro usuario ─────────────
const modalClaveUsuario = reactive({
  abierta: false,
  usuario: null,
  guardando: false,
  nueva: '',
  confirmar: '',
})
const modalClaveRef = ref(null)
const errorClaveUsuario = ref('')

const abrirClaveUsuario = async (usuario) => {
  if (esAdmin(usuario)) return
  modalClaveUsuario.usuario = usuario
  modalClaveUsuario.nueva = ''
  modalClaveUsuario.confirmar = ''
  modalClaveUsuario.guardando = false
  errorClaveUsuario.value = ''
  modalClaveUsuario.abierta = true
  await nextTick()
  modalClaveRef.value?.querySelector('input')?.focus()
}

const cerrarClaveUsuario = () => {
  if (modalClaveUsuario.guardando) return
  modalClaveUsuario.abierta = false
  modalClaveUsuario.usuario = null
  modalClaveUsuario.nueva = ''
  modalClaveUsuario.confirmar = ''
  errorClaveUsuario.value = ''
}

const guardarClaveUsuario = async () => {
  if (modalClaveUsuario.guardando || !modalClaveUsuario.usuario) return
  errorClaveUsuario.value = ''

  if (modalClaveUsuario.nueva.length < 8 || modalClaveUsuario.nueva.length > 72) {
    errorClaveUsuario.value = 'La contraseña debe tener entre 8 y 72 caracteres.'
    return
  }
  if (modalClaveUsuario.nueva !== modalClaveUsuario.confirmar) {
    errorClaveUsuario.value = 'Las contraseñas no coinciden.'
    return
  }

  modalClaveUsuario.guardando = true
  try {
    await restablecerClaveUsuario(
      modalClaveUsuario.usuario.id,
      modalClaveUsuario.nueva,
    )
    const nombre = modalClaveUsuario.usuario.nombre
    modalClaveUsuario.guardando = false
    cerrarClaveUsuario()
    await trasCambio(`Clave de «${nombre}» restablecida. Sus sesiones quedaron cerradas.`)
  } catch (error) {
    errorClaveUsuario.value = error?.message || 'No se pudo restablecer la clave.'
  } finally {
    modalClaveUsuario.guardando = false
  }
}

const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'
</script>

<template>
  <div
    class="usuarios-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <!-- Cabecera institucional -->
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Administración
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            Gestión de usuarios
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <span>
              <span class="font-data tabular-nums text-ink-soft">
                {{ cargando && !filasPagina.length ? '…' : totalFiltrado }}
              </span>
              {{
                filtrando
                  ? (totalFiltrado === 1 ? 'coincidencia' : 'coincidencias')
                  : (totalFiltrado === 1 ? 'usuario' : 'usuarios')
              }}
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span>{{ resumenAlcance }}</span>
          </p>
        </div>

        <div class="ml-auto flex flex-wrap items-center gap-2">
          <button type="button" :class="btnS" @click="abrirMiCuenta">
            <UserCircleIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>Mi cuenta</span>
          </button>
          <button type="button" :class="btnP" @click="abrirCrear">
            <PlusIcon class="h-[18px] w-[18px]" aria-hidden="true" />
            <span>Nuevo usuario</span>
          </button>
        </div>
      </header>

      <!-- Superficie principal de trabajo -->
      <section :class="[card, 'mt-5 overflow-hidden']" aria-label="Listado de usuarios">
        <!-- Barra de filtros con etiquetas superiores -->
        <div class="p-4 md:p-5">
          <div class="grid grid-cols-1 gap-3 md:grid-cols-[minmax(240px,1.5fr)_200px_200px_auto]">
            <div class="min-w-0">
              <label for="fil-nombre" :class="[lbl, 'mb-1.5']">
                Buscar usuario
              </label>
              <div class="relative">
                <MagnifyingGlassIcon
                  class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="fil-nombre"
                  ref="busquedaRef"
                  v-model="filtroNombre"
                  type="search"
                  autocomplete="off"
                  spellcheck="false"
                  placeholder="Buscar por nombre de usuario"
                  class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                  :class="inp"
                />
                <button
                  v-if="filtroNombre"
                  type="button"
                  class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                  :class="focoAnillo"
                  aria-label="Limpiar búsqueda"
                  @click="filtroNombre = ''"
                >
                  <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>

            <div class="min-w-0">
              <label for="fil-rol" :class="[lbl, 'mb-1.5']">
                Rol
              </label>
              <div class="relative">
                <select
                  id="fil-rol"
                  v-model="filtroRol"
                  class="appearance-none pr-9"
                  :class="inp"
                >
                  <option value="">Todos los roles</option>
                  <option v-for="rol in ROLES_USUARIO" :key="rol.valor" :value="rol.valor">
                    {{ rol.etiqueta }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div class="min-w-0">
              <label for="fil-nivel" :class="[lbl, 'mb-1.5']">
                Nivel
              </label>
              <div class="relative">
                <select
                  id="fil-nivel"
                  v-model="filtroNivel"
                  class="appearance-none pr-9"
                  :class="inp"
                >
                  <option value="">Todos los niveles</option>
                  <option v-for="nivel in NIVELES" :key="nivel.valor" :value="nivel.valor">
                    {{ nivel.etiqueta }}
                  </option>
                </select>
                <ChevronDownIcon
                  class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
              </div>
            </div>

            <div v-if="hayFiltros" class="flex items-end">
              <button
                type="button"
                class="inline-flex h-10 items-center rounded-tag px-2.5 text-[12px] font-semibold text-accent underline-offset-2 transition-colors hover:bg-accent-soft hover:underline"
                :class="focoAnillo"
                @click="limpiarFiltros"
              >
                Limpiar filtros
              </button>
            </div>
          </div>
        </div>

        <!-- Franja de conteo y filas por página -->
        <div
          class="flex flex-wrap items-center justify-between gap-2 border-y border-line-soft bg-surface-inset px-4 py-2 md:px-5"
        >
          <p class="text-[13px] text-ink-muted" role="status" aria-live="polite">
            <span v-if="cargando && !filasPagina.length" class="font-medium text-ink">
              Cargando usuarios…
            </span>
            <span v-else-if="totalFiltrado > 0">
              Mostrando
              <span class="font-data tabular-nums text-ink-soft">{{ desde }}–{{ hasta }}</span>
              de
              <span class="font-data tabular-nums text-ink-soft">{{ totalFiltrado }}</span>
              {{
                filtrando
                  ? (totalFiltrado === 1 ? 'coincidencia' : 'coincidencias')
                  : (totalFiltrado === 1 ? 'usuario' : 'usuarios')
              }}
            </span>
            <span v-else>Sin registros</span>
          </p>

          <label for="tam-usuarios" class="flex items-center gap-2 text-[12px] text-ink-muted">
            Filas por página
            <span class="relative inline-flex">
              <select
                id="tam-usuarios"
                v-model.number="api.size"
                class="h-10 appearance-none rounded-tag border border-line-field bg-surface pl-2.5 pr-8 font-data text-[13px] tabular-nums text-ink transition-colors focus:border-accent-focus focus:outline-none focus:ring-2 focus:ring-accent-focus"
              >
                <option :value="10">10</option>
                <option :value="25">25</option>
                <option :value="50">50</option>
                <option :value="100">100</option>
              </select>
              <ChevronDownIcon
                class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                aria-hidden="true"
              />
            </span>
          </label>
        </div>

        <!-- Error de carga -->
        <div
          v-if="api.error"
          role="alert"
          class="m-4 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error md:m-5"
        >
          <p><span class="font-semibold">Error de carga.</span> {{ api.error }}</p>
          <button
            type="button"
            class="shrink-0 text-[13px] font-semibold underline underline-offset-2"
            @click="recargar"
          >
            Reintentar
          </button>
        </div>

        <!-- Estado vacío unificado (sin resultados de filtro o sin registros) -->
        <div v-if="!cargando && !buscando && totalFiltrado === 0 && !api.error" class="px-4 py-14">
          <div class="mx-auto max-w-[460px] text-center">
            <p class="text-[15px] font-semibold text-ink">
              {{
                hayFiltros
                  ? 'Ningún usuario coincide con los filtros'
                  : 'Aún no hay usuarios registrados'
              }}
            </p>
            <p class="mt-1 text-[13px] leading-5 text-ink-muted">
              {{
                hayFiltros
                  ? 'Prueba con otro término de búsqueda, rol o nivel para ampliar los resultados.'
                  : 'Registra la primera cuenta de coordinación o secretaría para empezar.'
              }}
            </p>
            <button
              v-if="hayFiltros"
              type="button"
              :class="[btnS, 'mt-4']"
              @click="limpiarFiltros"
            >
              Limpiar filtros
            </button>
            <button
              v-else
              type="button"
              :class="[btnS, 'mt-4']"
              @click="abrirCrear"
            >
              Crear primer usuario
            </button>
          </div>
        </div>

        <!-- Listado -->
        <template v-else-if="totalFiltrado > 0 || cargando || buscando">
          <p
            v-if="totalFiltrado > 0"
            class="border-b border-line-soft px-4 py-1.5 text-[11px] text-ink-muted md:px-5 lg:hidden"
          >
            Desliza horizontalmente para ver todas las columnas.
          </p>

          <UsuariosTabla
            :filas="filasPagina"
            :buscando="buscando"
            :cargando="cargando"
            :filtrando="filtrando"
            @editar="abrirEditar"
            @clave="abrirClaveUsuario"
            @eliminar="pedirBaja"
            @transferir="pedirTransferencia"
          />
        </template>

        <!-- Paginación -->
        <footer
          v-if="totalFiltrado > 0"
          class="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-4 py-3 md:px-5"
        >
          <p class="font-data text-[12px] tabular-nums text-ink-muted">
            Página {{ pg }} de {{ totalPaginas }}
            <span v-if="cargando" class="ml-2 text-ink-soft">· actualizando…</span>
          </p>

          <nav class="flex items-center gap-1" aria-label="Paginación">
            <button
              type="button"
              class="w-10 px-0"
              :class="btnPag"
              :disabled="pg === 1 || cargando"
              aria-label="Página anterior"
              @click="irPagina(pg - 1)"
            >
              <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
            </button>

            <template v-for="(b, i) in botonesPagina" :key="i">
              <span
                v-if="b === '…'"
                class="hidden h-10 w-6 items-center justify-center text-[12px] text-ink-muted sm:inline-flex"
                aria-hidden="true"
              >
                …
              </span>
              <button
                v-else
                type="button"
                :aria-current="b === pg ? 'page' : undefined"
                :aria-label="'Página ' + b"
                class="hidden sm:inline-flex"
                :class="[
                  btnPag,
                  b === pg ? '!border-shell !bg-shell font-semibold !text-surface' : '',
                ]"
                @click="irPagina(b)"
              >
                {{ b }}
              </button>
            </template>

            <button
              type="button"
              class="w-10 px-0"
              :class="btnPag"
              :disabled="pg === totalPaginas || cargando"
              aria-label="Página siguiente"
              @click="irPagina(pg + 1)"
            >
              <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </nav>
        </footer>
      </section>
    </div>

    <!-- ═══════════ Cajón lateral, confirmaciones y aviso ═══════════ -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition-opacity duration-150"
        enter-from-class="opacity-0"
        leave-active-class="transition-opacity duration-150"
        leave-to-class="opacity-0"
      >
        <div
          v-if="panel.abierto"
          class="fixed inset-0 z-40 bg-ink/50"
          aria-hidden="true"
          @click="cerrarPanel"
        ></div>
      </Transition>
      <Transition
        enter-active-class="transition-transform duration-200 ease-out"
        enter-from-class="translate-x-full"
        leave-active-class="transition-transform duration-150 ease-in"
        leave-to-class="translate-x-full"
      >
        <aside
          v-if="panel.abierto"
          ref="panelRef"
          role="dialog"
          aria-modal="true"
          :aria-label="tituloPanel"
          tabindex="-1"
          class="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l border-line bg-surface font-ui text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none sm:max-w-[480px]"
          @keydown.esc="cerrarPanel"
        >
          <header class="flex items-center justify-between border-b border-line bg-surface px-6 py-4">
            <div>
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Administración · Usuarios
              </p>
              <h2 class="mt-0.5 text-[18px] font-semibold text-ink">{{ tituloPanel }}</h2>
              <p class="mt-0.5 text-[13px] text-ink-muted">
                {{
                  panel.modo === 'crear'
                    ? 'Se creará una cuenta de coordinación o secretaría.'
                    : 'Actualiza el nombre, el rol o el nivel.'
                }}
              </p>
            </div>
            <button
              type="button"
              aria-label="Cerrar panel"
              :disabled="panel.guardando"
              class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink disabled:opacity-50"
              :class="focoAnillo"
              @click="cerrarPanel"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </header>

          <form class="flex min-h-0 flex-1 flex-col" @submit.prevent="guardar">
            <div class="flex-1 space-y-4 overflow-y-auto px-6 py-5">
              <p
                v-if="errorForm"
                role="alert"
                class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium leading-5 text-error"
              >
                {{ errorForm }}
              </p>

              <div>
                <label for="u-nombre" :class="lbl">Usuario</label>
                <input
                  id="u-nombre"
                  v-model="form.nombre"
                  type="text"
                  placeholder="Ej: jperez"
                  autocomplete="off"
                  :class="[inp, 'mt-1.5']"
                />
              </div>

              <div class="grid gap-3 sm:grid-cols-2">
                <div>
                  <label for="u-rol" :class="lbl">Rol</label>
                  <div class="relative mt-1.5">
                    <select id="u-rol" v-model="form.rol" class="appearance-none pr-9" :class="inp">
                      <option value="" disabled>Selecciona</option>
                      <option
                        v-for="rol in ROLES_ASIGNABLES"
                        :key="rol.valor"
                        :value="rol.valor"
                      >
                        {{ rol.etiqueta }}
                      </option>
                    </select>
                    <ChevronDownIcon
                      class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                      aria-hidden="true"
                    />
                  </div>
                </div>
                <div>
                  <label for="u-nivel" :class="lbl">Nivel</label>
                  <div class="relative mt-1.5">
                    <select id="u-nivel" v-model="form.nivel" class="appearance-none pr-9" :class="inp">
                      <option value="" disabled>Selecciona</option>
                      <option
                        v-for="nivel in NIVELES"
                        :key="nivel.valor"
                        :value="nivel.valor"
                      >
                        {{ nivel.etiqueta }}
                      </option>
                    </select>
                    <ChevronDownIcon
                      class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                      aria-hidden="true"
                    />
                  </div>
                </div>
              </div>

              <div v-if="requiereEspecialidad">
                <label for="u-especialidad" :class="lbl">Especialidad</label>
                <div class="relative mt-1.5">
                  <select
                    id="u-especialidad"
                    v-model="form.especialidad"
                    class="appearance-none pr-9"
                    :class="inp"
                  >
                    <option value="" disabled>Selecciona</option>
                    <option
                      v-for="area in ESPECIALIDADES"
                      :key="area.valor"
                      :value="area.valor"
                    >
                      {{ area.etiqueta }}
                    </option>
                  </select>
                  <ChevronDownIcon
                    class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted"
                    aria-hidden="true"
                  />
                </div>
                <p class="mt-1.5 text-[12px] text-ink-muted">
                  La especialidad define a qué módulos podrá acceder el coordinador.
                </p>
              </div>

              <template v-if="panel.modo === 'crear'">
                <div class="space-y-4 border-t border-line-soft pt-4">
                  <div>
                    <label for="u-clave" :class="lbl">Contraseña</label>
                    <input
                      id="u-clave"
                      v-model="form.clave"
                      type="password"
                      placeholder="Entre 8 y 72 caracteres"
                      maxlength="72"
                      autocomplete="new-password"
                      :class="[inp, 'mt-1.5']"
                    />
                  </div>
                  <div>
                    <label for="u-confirmar" :class="lbl">Verificar contraseña</label>
                    <input
                      id="u-confirmar"
                      v-model="form.confirmar"
                      type="password"
                      placeholder="Repite la contraseña"
                      maxlength="72"
                      autocomplete="new-password"
                      :class="[inp, 'mt-1.5']"
                    />
                  </div>
                </div>
              </template>
            </div>

            <footer class="flex gap-3 border-t border-line bg-surface-inset px-6 py-4">
              <button
                type="button"
                :class="[btnS, 'flex-1']"
                :disabled="panel.guardando"
                @click="cerrarPanel"
              >
                Cancelar
              </button>
              <button type="submit" :class="[btnP, 'flex-1']" :disabled="panel.guardando">
                {{ panel.guardando ? 'Guardando…' : 'Guardar' }}
              </button>
            </footer>
          </form>
        </aside>
      </Transition>

      <!-- Confirmación de baja -->
      <div
        v-if="confirmacion.abierta"
        class="fixed inset-0 z-[70] grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cerrarBaja"
        @keydown.esc="cerrarBaja"
      >
        <div
          ref="confirmacionRef"
          role="alertdialog"
          aria-modal="true"
          aria-label="Confirmar eliminación"
          tabindex="-1"
          class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        >
          <h2 class="text-[16px] font-semibold text-ink">Dar de baja a este usuario</h2>
          <p class="mt-2 text-[14px] leading-5 text-ink-soft">
            ¿Dar de baja a «{{ confirmacion.usuario?.nombre }}»? Esta acción no se puede deshacer.
          </p>
          <p
            v-if="errorBaja"
            role="alert"
            class="mt-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
          >
            {{ errorBaja }}
          </p>
          <div class="mt-5 flex justify-end gap-2">
            <button type="button" :class="btnS" @click="cerrarBaja">Cancelar</button>
            <button
              type="button"
              class="inline-flex h-10 items-center justify-center rounded-ctl bg-error px-4 text-[15px] font-medium text-surface transition-opacity hover:opacity-90"
              :class="focoAnillo"
              @click="confirmarBaja"
            >
              Eliminar
            </button>
          </div>
        </div>
      </div>

      <!-- Confirmación de transferencia de administrador -->
      <div
        v-if="confirmacionTransferencia.abierta"
        class="fixed inset-0 z-[70] grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cerrarTransferencia"
        @keydown.esc="cerrarTransferencia"
      >
        <div
          ref="transferenciaRef"
          role="alertdialog"
          aria-modal="true"
          aria-label="Transferir administrador"
          tabindex="-1"
          class="w-full max-w-[440px] rounded-modal border border-line bg-surface p-5 text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        >
          <h2 class="text-[16px] font-semibold text-ink">Transferir administrador</h2>
          <p class="mt-2 text-[14px] leading-5 text-ink-soft">
            «{{ confirmacionTransferencia.usuario?.nombre }}» será el nuevo administrador. Tu cuenta actual quedará dada de baja y tendrás que iniciar sesión nuevamente.
          </p>
          <p
            v-if="errorTransferencia"
            role="alert"
            class="mt-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
          >
            {{ errorTransferencia }}
          </p>
          <div class="mt-5 flex justify-end gap-2">
            <button
              type="button"
              :class="btnS"
              :disabled="transfiriendo"
              @click="cerrarTransferencia"
            >
              Cancelar
            </button>
            <button
              type="button"
              :class="btnP"
              :disabled="transfiriendo"
              @click="confirmarTransferencia"
            >
              {{ transfiriendo ? 'Transfiriendo…' : 'Transferir' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Mi cuenta -->
      <div
        v-if="miCuenta.abierta"
        class="fixed inset-0 z-[70] grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cerrarMiCuenta"
        @keydown.esc="cerrarMiCuenta"
      >
        <div
          ref="miCuentaRef"
          role="dialog"
          aria-modal="true"
          aria-label="Mi cuenta"
          tabindex="-1"
          class="flex max-h-[90vh] w-full max-w-[540px] flex-col overflow-hidden rounded-modal border border-line bg-surface text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        >
          <div class="flex items-center justify-between border-b border-line bg-surface px-6 py-4">
            <div>
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Perfil en sesión
              </p>
              <h2 class="mt-0.5 text-[18px] font-semibold text-ink">Mi cuenta</h2>
              <p class="mt-0.5 text-[13px] text-ink-muted">
                Actualiza tu nombre de usuario o tu contraseña.
              </p>
            </div>
            <button
              type="button"
              aria-label="Cerrar"
              :disabled="miCuenta.guardandoDatos || miCuenta.guardandoClave"
              class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink disabled:opacity-50"
              :class="focoAnillo"
              @click="cerrarMiCuenta"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <div class="flex-1 space-y-5 overflow-y-auto px-6 py-5">
            <!-- Ficha de solo lectura de permisos fijos -->
            <div class="rounded-ctl border border-line bg-surface-inset p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Permisos de la cuenta
              </p>
              <dl class="mt-2 grid grid-cols-2 gap-3">
                <div>
                  <dt class="text-[11px] font-semibold text-ink-muted">Rol</dt>
                  <dd class="mt-0.5 text-[14px] font-medium text-ink">Administrador</dd>
                </div>
                <div>
                  <dt class="text-[11px] font-semibold text-ink-muted">Alcance</dt>
                  <dd class="mt-0.5 text-[14px] font-medium text-ink">Todos los niveles</dd>
                </div>
              </dl>
            </div>

            <form class="space-y-4" @submit.prevent="guardarMisDatos">
              <div>
                <p class="text-[15px] font-semibold text-ink">Datos de la cuenta</p>
              </div>
              <p
                v-if="errorDatos"
                role="alert"
                class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
              >
                {{ errorDatos }}
              </p>
              <div>
                <label for="mic-nombre" :class="lbl">Nombre de usuario</label>
                <input
                  id="mic-nombre"
                  v-model="formDatos.nombre"
                  type="text"
                  maxlength="100"
                  autocomplete="off"
                  :class="[inp, 'mt-1.5']"
                />
              </div>
              <div class="flex justify-end">
                <button
                  type="submit"
                  :class="btnP"
                  :disabled="!nombreMiCuentaValido || miCuenta.guardandoDatos"
                >
                  {{ miCuenta.guardandoDatos ? 'Guardando…' : 'Guardar datos' }}
                </button>
              </div>
            </form>

            <div class="border-t border-line-soft pt-5">
              <form class="space-y-4" @submit.prevent="guardarClave">
                <div>
                  <p class="text-[15px] font-semibold text-ink">Contraseña</p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">
                    Al cambiarla se cierra tu sesión y debes ingresar nuevamente.
                  </p>
                </div>
                <p
                  v-if="errorClave"
                  role="alert"
                  class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
                >
                  {{ errorClave }}
                </p>
                <div>
                  <label for="cla-actual" :class="lbl">Contraseña actual</label>
                  <input
                    id="cla-actual"
                    v-model="formClave.actual"
                    type="password"
                    autocomplete="current-password"
                    :class="[inp, 'mt-1.5']"
                  />
                </div>
                <div>
                  <label for="cla-nueva" :class="lbl">Nueva contraseña</label>
                  <input
                    id="cla-nueva"
                    v-model="formClave.nueva"
                    type="password"
                    placeholder="Entre 8 y 72 caracteres"
                    maxlength="72"
                    autocomplete="new-password"
                    :class="[inp, 'mt-1.5']"
                  />
                </div>
                <div>
                  <label for="cla-confirmar" :class="lbl">Confirmar nueva contraseña</label>
                  <input
                    id="cla-confirmar"
                    v-model="formClave.confirmar"
                    type="password"
                    placeholder="Repite la contraseña"
                    maxlength="72"
                    autocomplete="new-password"
                    :class="[inp, 'mt-1.5']"
                  />
                </div>
                <div class="flex justify-end">
                  <button type="submit" :class="btnP" :disabled="miCuenta.guardandoClave">
                    {{ miCuenta.guardandoClave ? 'Cambiando…' : 'Cambiar contraseña' }}
                  </button>
                </div>
              </form>
            </div>
          </div>

          <div class="flex justify-end border-t border-line bg-surface-inset px-6 py-4">
            <button
              type="button"
              :class="btnS"
              :disabled="miCuenta.guardandoDatos || miCuenta.guardandoClave"
              @click="cerrarMiCuenta"
            >
              Cerrar
            </button>
          </div>
        </div>
      </div>

      <!-- Restablecer la clave de otro usuario -->
      <div
        v-if="modalClaveUsuario.abierta"
        class="fixed inset-0 z-[70] grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cerrarClaveUsuario"
        @keydown.esc="cerrarClaveUsuario"
      >
        <div
          ref="modalClaveRef"
          role="dialog"
          aria-modal="true"
          aria-label="Restablecer clave"
          tabindex="-1"
          class="w-full max-w-[460px] overflow-hidden rounded-modal border border-line bg-surface text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        >
          <div class="flex items-center justify-between border-b border-line bg-surface px-6 py-4">
            <div>
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                Seguridad de cuenta
              </p>
              <h2 class="mt-0.5 text-[18px] font-semibold text-ink">Restablecer clave</h2>
              <p class="mt-0.5 text-[13px] text-ink-muted">
                Nueva contraseña para «{{ modalClaveUsuario.usuario?.nombre }}».
              </p>
            </div>
            <button
              type="button"
              aria-label="Cerrar"
              :disabled="modalClaveUsuario.guardando"
              class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink disabled:opacity-50"
              :class="focoAnillo"
              @click="cerrarClaveUsuario"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <form @submit.prevent="guardarClaveUsuario">
            <div class="space-y-4 px-6 py-5">
              <p
                class="rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-4 py-3 text-[13px] leading-5 text-warn"
              >
                El usuario deberá iniciar sesión con esta contraseña. Todas sus sesiones abiertas se cerrarán al guardar.
              </p>
              <p
                v-if="errorClaveUsuario"
                role="alert"
                class="rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error"
              >
                {{ errorClaveUsuario }}
              </p>
              <div>
                <label for="res-clave-nueva" :class="lbl">Nueva contraseña</label>
                <input
                  id="res-clave-nueva"
                  v-model="modalClaveUsuario.nueva"
                  type="password"
                  placeholder="Entre 8 y 72 caracteres"
                  maxlength="72"
                  autocomplete="new-password"
                  :class="[inp, 'mt-1.5']"
                />
              </div>
              <div>
                <label for="res-clave-confirmar" :class="lbl">Confirmar contraseña</label>
                <input
                  id="res-clave-confirmar"
                  v-model="modalClaveUsuario.confirmar"
                  type="password"
                  placeholder="Repite la contraseña"
                  maxlength="72"
                  autocomplete="new-password"
                  :class="[inp, 'mt-1.5']"
                />
              </div>
            </div>

            <div class="flex justify-end gap-3 border-t border-line bg-surface-inset px-6 py-4">
              <button
                type="button"
                :class="btnS"
                :disabled="modalClaveUsuario.guardando"
                @click="cerrarClaveUsuario"
              >
                Cancelar
              </button>
              <button type="submit" :class="btnP" :disabled="modalClaveUsuario.guardando">
                {{ modalClaveUsuario.guardando ? 'Guardando…' : 'Restablecer' }}
              </button>
            </div>
          </form>
        </div>
      </div>

      <!-- Aviso -->
      <div
        v-if="aviso"
        role="status"
        class="fixed bottom-6 right-6 z-[80] flex max-w-[min(26rem,calc(100vw-2rem))] items-start gap-3 rounded-ctl border border-line border-l-[3px] border-l-ok bg-surface px-4 py-3 text-[14px] text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)]"
      >
        <p class="min-w-0 flex-1 font-medium leading-5 text-ink">{{ aviso }}</p>
        <button
          type="button"
          class="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
          :class="focoAnillo"
          aria-label="Cerrar notificación"
          @click="cerrarAviso"
        >
          <XMarkIcon class="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.usuarios-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.usuarios-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.usuarios-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.usuarios-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.usuarios-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.usuarios-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>