<script setup>
import { ref, computed, onMounted } from 'vue'
import {
  Squares2X2Icon,
  UsersIcon,
  UserGroupIcon,
  ShieldCheckIcon,
  ClockIcon,
  DocumentTextIcon,
  AcademicCapIcon,
  BookOpenIcon,
  CalendarDaysIcon,
  ExclamationTriangleIcon,
  ArrowRightIcon,
  ClipboardDocumentListIcon,
} from '@heroicons/vue/24/outline'
import {
  sesion,
  etiquetaNivel,
  etiquetaRol,
  etiquetaEspecialidad,
  cargarPerfil,
  ROLES,
  ESPECIALIDADES,
  NIVELES,
} from '@/services/auth'
import { listarPases, listarTodosPases } from '@/services/pases'
import { listarAuditorias } from '@/services/auditorias'
import { listarUsuarios } from '@/services/usuarios'
import { listarReportes } from '@/services/reportes'
import { obtenerResumenGestion } from '@/services/gestion'
import { card, btnP, btnS, btnMini, tag } from '@/components/gestion-academica/estilos'

const RolesUsuario = computed(() => sesion.usuario?.rol ?? 'SECRETARIA')
const esAdmin = computed(() => RolesUsuario.value === ROLES.ADMINISTRADOR)
const esCoordinador = computed(() => RolesUsuario.value === ROLES.COORDINADOR)
const esSecretaria = computed(() => RolesUsuario.value === ROLES.SECRETARIA)
const nombreUsuario = computed(() => sesion.usuario?.nombre || '')
const nivelUsuario = computed(
  () => etiquetaNivel(sesion.usuario?.nivel) || 'Todos los niveles',
)
const nivelFiltro = computed(() => sesion.usuario?.nivel || undefined)
const especialidadUsuario = computed(() =>
  etiquetaEspecialidad(sesion.usuario?.especialidad),
)
const esAcademico = computed(() =>
  esCoordinador.value
  && sesion.usuario?.especialidad === ESPECIALIDADES.ACADEMICO,
)

// ───────────── Fechas locales (evita desfase por UTC) ─────────────
const dosDigitos = (numero) => String(numero).padStart(2, '0')
const fechaISO = (fecha) =>
  `${fecha.getFullYear()}-${dosDigitos(fecha.getMonth() + 1)}-${dosDigitos(fecha.getDate())}`

const hoy = new Date()
const anioActual = hoy.getFullYear()
const mesActual = hoy.getMonth() + 1
const mesActualISO = `${anioActual}-${dosDigitos(mesActual)}`
const hoyISO = fechaISO(hoy)
const inicioSemana = new Date(hoy)
inicioSemana.setDate(inicioSemana.getDate() - ((inicioSemana.getDay() + 6) % 7))
const inicioSemanaISO = fechaISO(inicioSemana)

// ───────────── Datos reales del backend ─────────────
const cargando = ref(true)
const errores = ref({
  general: '',
  pases: '',
  reportes: '',
  administracion: '',
  resumen: '',
})
const pasesMes = ref([])
const salidasMes = ref(0)
const auditorias = ref([])
const reportes = ref([])
const resumen = ref(null)
const resumenEscuela = ref(null)
const resumenLiceo = ref(null)
const totalReportes = ref(0)
const totalConductuales = ref(0)
const totalAcademicas = ref(0)
const totalGraves = ref(0)
const totalAuditorias = ref(0)
const totalUsuarios = ref(0)
const totalCoordinadores = ref(0)
const totalSecretarias = ref(0)

// Cada rol consulta solo los módulos que el backend le permite. Si falla una
// fuente propia, se avisa sin culpar a módulos ajenos ni vaciar la pantalla.
const mensajeError = (e, modulo) => {
  const detalle = typeof e?.data?.detail === 'string' ? e.data.detail : ''
  if (/nivel educativo asignado/i.test(detalle)) {
    return 'Tu cuenta no tiene un nivel educativo asignado. Pide al administrador que lo actualice.'
  }
  if (e?.status === 403) {
    return `Tu perfil actual no permite consultar ${modulo}. Si crees que es un error, contacta al administrador.`
  }
  return e?.message || `No se pudo cargar ${modulo}.`
}

const fallosDe = (resultados) =>
  resultados.filter((r) => r.status === 'rejected').map((r) => r.reason)

const resultado = (resultados, indice) =>
  resultados[indice]?.status === 'fulfilled' ? resultados[indice].value : null

const cargarDatos = async () => {
  cargando.value = true
  errores.value = { general: '', pases: '', reportes: '', administracion: '', resumen: '' }
  pasesMes.value = []
  salidasMes.value = 0
  reportes.value = []
  totalReportes.value = 0
  totalConductuales.value = 0
  totalAcademicas.value = 0
  totalGraves.value = 0
  auditorias.value = []
  totalAuditorias.value = 0
  totalUsuarios.value = 0
  totalCoordinadores.value = 0
  totalSecretarias.value = 0
  resumen.value = null
  resumenEscuela.value = null
  resumenLiceo.value = null

  try {
    const nivel = nivelFiltro.value

    if (esSecretaria.value) {
      // Los retardos son pases de ENTRADA. Se trae el mes actual y, si la
      // semana está cruzando de mes, también el anterior. Las salidas solo
      // aportan el total del mes (size=1), no sus registros.
      const consultas = [
        listarTodosPases({ tipo: 'ENTRADA', anio: anioActual, mes: mesActual, nivel }),
        listarPases({
          tipo: 'SALIDA',
          anio: anioActual,
          mes: mesActual,
          size: 1,
          nivel,
        }),
      ]
      if (hoy.getDate() <= 7) {
        const anterior = mesActual === 1
          ? { anio: anioActual - 1, mes: 12 }
          : { anio: anioActual, mes: mesActual - 1 }
        consultas.push(listarTodosPases({ tipo: 'ENTRADA', ...anterior, nivel }))
      }

      const resultados = await Promise.allSettled(consultas)
      const fallos = fallosDe(resultados)
      if (fallos.length) errores.value.pases = mensajeError(fallos[0], 'los pases')

      pasesMes.value = resultados
        .filter((r) => r.status === 'fulfilled' && Array.isArray(r.value?.items))
        .flatMap((r) => r.value.items)
        .sort((a, b) => String(b.fecha).localeCompare(String(a.fecha)))
      salidasMes.value = resultado(resultados, 1)?.total ?? 0
    } else if (esCoordinador.value) {
      // Los totales vienen del backend (size=1); contar sobre la página
      // de 100 hacía que las tarjetas no cuadraran con el total real.
      const base = { size: 1, nivel }
      const consultas = [
        listarReportes(base),
        listarReportes({ ...base, categoria: 'CONDUCTUAL' }),
        listarReportes({ ...base, categoria: 'ACADEMICO' }),
        listarReportes({ ...base, gravedad: 'GRAVE' }),
        listarReportes({ size: 5, nivel }),
      ]
      // El coordinador conductual no tiene permiso sobre gestión académica.
      if (esAcademico.value) consultas.push(obtenerResumenGestion({ nivel }))

      const resultados = await Promise.allSettled(consultas)
      const fallosReportes = [0, 1, 2, 3, 4]
        .filter((i) => resultados[i]?.status === 'rejected')
        .map((i) => resultados[i].reason)
      if (fallosReportes.length) {
        errores.value.reportes = mensajeError(fallosReportes[0], 'los reportes')
      }

      totalReportes.value = resultado(resultados, 0)?.total ?? 0
      totalConductuales.value = resultado(resultados, 1)?.total ?? 0
      totalAcademicas.value = resultado(resultados, 2)?.total ?? 0
      totalGraves.value = resultado(resultados, 3)?.total ?? 0
      reportes.value = resultado(resultados, 4)?.items ?? []

      if (esAcademico.value) {
        if (resultados[5]?.status === 'rejected') {
          errores.value.resumen = mensajeError(resultados[5].reason, 'el resumen académico')
        }
        resumen.value = resultado(resultados, 5)
      }
    } else if (esAdmin.value) {
      const resultados = await Promise.allSettled([
        listarAuditorias({ size: 5 }),
        listarUsuarios({ size: 1 }),
        listarUsuarios({ size: 1, rol: 'COORDINADOR' }),
        listarUsuarios({ size: 1, rol: 'SECRETARIA' }),
        obtenerResumenGestion(),
        obtenerResumenGestion({ nivel: NIVELES.ESCUELA }),
        obtenerResumenGestion({ nivel: NIVELES.LICEO }),
      ])
      const fallosAdmin = [0, 1, 2, 3]
        .filter((i) => resultados[i]?.status === 'rejected')
        .map((i) => resultados[i].reason)
      if (fallosAdmin.length) {
        errores.value.administracion = mensajeError(fallosAdmin[0], 'la información institucional')
      }
      const fallosResumen = [4, 5, 6]
        .filter((i) => resultados[i]?.status === 'rejected')
        .map((i) => resultados[i].reason)
      if (fallosResumen.length) {
        errores.value.resumen = mensajeError(fallosResumen[0], 'el resumen institucional')
      }

      auditorias.value = resultado(resultados, 0)?.items ?? []
      totalAuditorias.value = resultado(resultados, 0)?.total ?? 0
      totalUsuarios.value = resultado(resultados, 1)?.total ?? 0
      totalCoordinadores.value = resultado(resultados, 2)?.total ?? 0
      totalSecretarias.value = resultado(resultados, 3)?.total ?? 0
      resumen.value = resultado(resultados, 4)
      resumenEscuela.value = resultado(resultados, 5)
      resumenLiceo.value = resultado(resultados, 6)
    }
  } catch (e) {
    errores.value.general = mensajeError(e, 'la información del dashboard')
  } finally {
    cargando.value = false
  }
}

const hayErrores = computed(() => Object.values(errores.value).some(Boolean))
const primerError = computed(() => Object.values(errores.value).find(Boolean) || '')

onMounted(async () => {
  // El rol/nivel pueden haber cambiado después de emitir el JWT: conceder
  // módulos con el token viejo provocaría 403 ajenos al rol real.
  if (sesion.token) await cargarPerfil()
  await cargarDatos()
})

// ───────────── Derivados de pases (secretaría) ─────────────
const retardosHoy = computed(() =>
  pasesMes.value.filter((p) => p.fechaISO === hoyISO),
)

const retardosSemana = computed(() =>
  pasesMes.value.filter(
    (p) => p.fechaISO >= inicioSemanaISO && p.fechaISO <= hoyISO,
  ),
)

const entradasMes = computed(() =>
  pasesMes.value.filter((p) => String(p.fechaISO).slice(0, 7) === mesActualISO),
)

// El límite del sistema es 3 pases del mismo tipo al mes: 2 = alerta, 3+ = bloqueado.
const porEstudiante = computed(() => {
  const mapa = new Map()
  for (const pase of entradasMes.value) {
    const clave = pase.idEstudiante || pase.estudiante
    if (!clave) continue
    const actual = mapa.get(clave) || {
      id: clave,
      estudiante: pase.estudiante || '—',
      nivel: pase.nivel || '',
      cantidad: 0,
    }
    actual.cantidad += 1
    mapa.set(clave, actual)
  }
  return [...mapa.values()].sort(
    (a, b) => b.cantidad - a.cantidad || a.estudiante.localeCompare(b.estudiante),
  )
})

const alertaEstudiantes = computed(() => porEstudiante.value.filter((e) => e.cantidad >= 2))
const estudiantesBloqueados = computed(() => porEstudiante.value.filter((e) => e.cantidad >= 3))

const retardosPorDia = computed(() => {
  const dias = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie']
  const conteos = [0, 0, 0, 0, 0]
  for (const pase of retardosSemana.value) {
    const indice = (new Date(`${pase.fechaISO}T00:00:00`).getDay() + 6) % 7
    if (indice < 5) conteos[indice] += 1
  }
  const maximo = Math.max(1, ...conteos)
  return dias.map((dia, indice) => ({
    dia,
    cantidad: conteos[indice],
    porcentaje: Math.round((conteos[indice] / maximo) * 100),
  }))
})

const hayRetardosSemana = computed(() => retardosPorDia.value.some((d) => d.cantidad > 0))

const totalPasesMes = computed(() => entradasMes.value.length + salidasMes.value)
const entradasPorcentaje = computed(() =>
  totalPasesMes.value ? Math.round((entradasMes.value.length / totalPasesMes.value) * 100) : 0,
)

// ───────────── Derivados de reportes (coordinador) ─────────────
// Usa los totales del backend, no la página de recientes.
const reportesPorCategoria = computed(() => {
  const conteos = [
    { clave: 'CONDUCTUAL', etiqueta: 'Conductual', valor: totalConductuales.value },
    { clave: 'ACADEMICO', etiqueta: 'Académica', valor: totalAcademicas.value },
  ]
  const maximo = Math.max(1, ...conteos.map((c) => c.valor))
  return conteos.map((c) => ({
    ...c,
    porcentaje: Math.round((c.valor / maximo) * 100),
    parte: totalReportes.value ? Math.round((c.valor / totalReportes.value) * 100) : 0,
  }))
})

const totalLeves = computed(() => Math.max(0, totalReportes.value - totalGraves.value))
const gravePorcentaje = computed(() =>
  totalReportes.value ? Math.round((totalGraves.value / totalReportes.value) * 100) : 0,
)
const levePorcentaje = computed(() => 100 - gravePorcentaje.value)
const ultimoReporte = computed(() => reportes.value[0] ?? null)

const fechaCorta = (valor) => {
  if (!valor) return '—'
  const [anio, mes, dia] = String(valor).slice(0, 10).split('-')
  const nombres = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
  return `${dia} ${nombres[Number(mes) - 1] || mes} ${anio}`
}

// ───────────── Derivados de gestión (admin / coordinador académico) ─────────────
const etiquetaPeriodo = computed(() =>
  resumen.value?.periodo_lectivo ? `Período ${resumen.value.periodo_lectivo}` : 'Sin período activo',
)

const metricasInstitucionales = computed(() => {
  const r = resumen.value
  return [
    { titulo: 'Estudiantes', valor: r?.estudiantes ?? 0, icono: AcademicCapIcon },
    { titulo: 'Representantes', valor: r?.representantes ?? 0, icono: UsersIcon },
    { titulo: 'Secciones', valor: r?.secciones ?? 0, icono: Squares2X2Icon },
    { titulo: 'Docentes', valor: r?.docentes ?? 0, icono: UserGroupIcon },
    { titulo: 'Asignaturas', valor: r?.asignaturas ?? 0, icono: BookOpenIcon },
    { titulo: 'Horarios', valor: r?.horarios ?? 0, icono: CalendarDaysIcon },
  ]
})

const nivelesComunidad = computed(() => {
  const datos = [
    { etiqueta: etiquetaNivel(NIVELES.ESCUELA), datos: resumenEscuela.value },
    { etiqueta: etiquetaNivel(NIVELES.LICEO), datos: resumenLiceo.value },
  ]
  const maximo = Math.max(1, ...datos.map((d) => d.datos?.estudiantes ?? 0))
  return datos.map((d) => ({
    ...d,
    estudiantes: d.datos?.estudiantes ?? 0,
    secciones: d.datos?.secciones ?? 0,
    porcentaje: Math.round(((d.datos?.estudiantes ?? 0) / maximo) * 100),
  }))
})

const comunidadAcademica = computed(() => {
  const r = resumen.value
  return [
    { titulo: 'Estudiantes', valor: r?.estudiantes ?? 0 },
    { titulo: 'Secciones', valor: r?.secciones ?? 0 },
    { titulo: 'Docentes', valor: r?.docentes ?? 0 },
    { titulo: 'Asignaturas', valor: r?.asignaturas ?? 0 },
    { titulo: 'Horarios', valor: r?.horarios ?? 0 },
  ]
})

// ───────────── Tarjetas superiores según el rol ─────────────
const statsSecretaria = computed(() => [
  { titulo: 'Retardos de hoy', valor: retardosHoy.value.length, nota: 'Entradas registradas', icono: ClockIcon },
  { titulo: 'Retardos de la semana', valor: retardosSemana.value.length, nota: 'Lunes a hoy', icono: CalendarDaysIcon },
  { titulo: 'Estudiantes en alerta', valor: alertaEstudiantes.value.length, nota: '2 o más pases', icono: ExclamationTriangleIcon },
  { titulo: 'Estudiantes bloqueados', valor: estudiantesBloqueados.value.length, nota: '3 o más pases', icono: ShieldCheckIcon },
])

const statsCoordinador = computed(() => [
  { titulo: 'Incidencias en total', valor: totalReportes.value, nota: 'Reportes registrados', icono: DocumentTextIcon },
  { titulo: 'Conductuales', valor: totalConductuales.value, nota: 'Área conductual', icono: UsersIcon },
  { titulo: 'Académicas', valor: totalAcademicas.value, nota: 'Área académica', icono: AcademicCapIcon },
  { titulo: 'Graves', valor: totalGraves.value, nota: 'Requieren atención', icono: ExclamationTriangleIcon },
])

const statsAdmin = computed(() => [
  { titulo: 'Usuarios activos', valor: totalUsuarios.value, nota: 'Cuentas registradas', icono: UsersIcon },
  { titulo: 'Coordinadores', valor: totalCoordinadores.value, nota: 'Con acceso al sistema', icono: UserGroupIcon },
  { titulo: 'Secretarías', valor: totalSecretarias.value, nota: 'Con acceso al sistema', icono: ShieldCheckIcon },
  { titulo: 'Movimientos', valor: totalAuditorias.value, nota: 'Registros de auditoría', icono: ClipboardDocumentListIcon },
])

const tarjetasActuales = computed(() => {
  if (esAdmin.value) return statsAdmin.value
  if (esCoordinador.value) return statsCoordinador.value
  return statsSecretaria.value
})

const claseFilaInferior = computed(() => {
  if (esAdmin.value) return 'grid-cols-1'
  if (esAcademico.value) return 'lg:grid-cols-3'
  return 'lg:grid-cols-2'
})

const valorStat = (valor) => (cargando.value ? '…' : valor)

// ───────────── Presentación ─────────────
const nivelLabel = (nivel) => (nivel ? etiquetaNivel(nivel) : '—')
const horaDe = (valor) => String(valor || '').slice(11, 16) || '—'
const categoriaLabel = (categoria) =>
  ({ CONDUCTUAL: 'Conductual', ACADEMICO: 'Académica' })[categoria] || categoria || '—'

const obtenerClaseGravedad = (gravedad) => {
  if (gravedad === 'LEVE') return 'border-ok/30 bg-ok-soft text-ok'
  if (gravedad === 'GRAVE') return 'border-error/30 bg-error-soft text-error'
  return 'border-line bg-surface-inset text-ink-soft'
}
</script>

<template>
  <main
    class="dashboard-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <!-- Cabecera institucional -->
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div class="min-w-0">
          <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
            Panel de control
          </p>
          <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
            Dashboard
          </h1>
          <p class="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
            <span>
              Hola, <span class="font-medium text-ink">{{ nombreUsuario || 'usuario' }}</span>
            </span>
            <span class="text-line" aria-hidden="true">·</span>
            <span>{{ etiquetaRol(RolesUsuario) }}</span>
            <template v-if="especialidadUsuario">
              <span class="text-line" aria-hidden="true">·</span>
              <span>{{ especialidadUsuario }}</span>
            </template>
            <span class="text-line" aria-hidden="true">·</span>
            <span>{{ nivelUsuario }}</span>
          </p>
        </div>

        <div class="ml-auto">
          <router-link v-if="esAdmin" :to="{ name: 'usuarios' }" :class="btnP">
            <span>Gestionar usuarios</span>
            <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
          </router-link>
          <router-link
            v-else-if="esCoordinador"
            :to="{ name: 'reportes', query: { vista: 'nuevo' } }"
            :class="btnP"
          >
            <span>Generar reporte</span>
            <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
          </router-link>
          <router-link v-else :to="{ name: 'pases' }" :class="btnP">
            <span>Registrar retardo</span>
            <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
          </router-link>
        </div>
      </header>

      <p v-if="cargando" class="sr-only" role="status">Cargando información del dashboard…</p>

      <!-- Alerta global de error -->
      <div
        v-if="hayErrores"
        role="alert"
        aria-live="polite"
        class="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error"
      >
        <p class="flex items-center gap-2">
          <ExclamationTriangleIcon class="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{{ primerError }}</span>
        </p>
        <button
          type="button"
          class="shrink-0 text-[13px] font-semibold underline underline-offset-2"
          @click="cargarDatos"
        >
          Reintentar
        </button>
      </div>

      <!-- Indicadores superiores (KPIs) -->
      <div class="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <article
          v-for="(stat, index) in tarjetasActuales"
          :key="stat.titulo"
          :class="[card, 'p-5', index === 0 ? 'border-l-[3px] border-l-accent' : '']"
        >
          <div class="flex items-start justify-between gap-3">
            <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
              {{ stat.titulo }}
            </p>
            <span
              class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-tag border"
              :class="
                index === 0
                  ? 'border-accent/30 bg-accent-soft text-accent'
                  : 'border-line bg-surface-inset text-ink-soft'
              "
            >
              <component :is="stat.icono" class="h-4 w-4" aria-hidden="true" />
            </span>
          </div>
          <p class="mt-3 font-data text-2xl font-semibold leading-none tabular-nums text-ink">
            {{ valorStat(stat.valor) }}
          </p>
          <p class="mt-2 text-[12px] text-ink-muted">
            {{ stat.nota }}
          </p>
        </article>
      </div>

      <!-- Zona principal: panel ancho + listado lateral -->
      <div class="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">
        <!-- ─────── ADMIN: resumen institucional ─────── -->
        <section v-if="esAdmin" :class="[card, 'overflow-hidden xl:col-span-2']">
          <header class="flex flex-wrap items-start justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <div class="min-w-0">
              <h2 class="text-[16px] font-semibold text-ink">Resumen institucional</h2>
              <p class="mt-0.5 text-[13px] text-ink-soft">
                Registros activos del período lectivo en curso
              </p>
            </div>
            <span :class="[tag, 'shrink-0 font-data tabular-nums']">
              {{ etiquetaPeriodo }}
            </span>
          </header>

          <div class="p-5">
            <div v-if="cargando" class="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-hidden="true">
              <div
                v-for="n in 6"
                :key="n"
                class="h-[82px] rounded-ctl border border-line-soft bg-surface-inset p-4"
              >
                <div class="h-3 w-20 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-3 h-5 w-12 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.resumen" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                No se pudo cargar el resumen institucional
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Verifica la conexión e intenta actualizar los datos.
              </p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div
                v-for="metrica in metricasInstitucionales"
                :key="metrica.titulo"
                class="rounded-ctl border border-line-soft bg-surface-inset p-4"
              >
                <div class="flex items-center gap-2 text-ink-soft">
                  <component :is="metrica.icono" class="h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                  <span class="truncate text-[12px] font-medium text-ink-soft">
                    {{ metrica.titulo }}
                  </span>
                </div>
                <p class="mt-2 font-data text-xl font-semibold tabular-nums text-ink">
                  {{ metrica.valor }}
                </p>
              </div>
            </div>
          </div>
        </section>

        <!-- ─────── COORDINADOR: incidencias por categoría ─────── -->
        <section v-else-if="esCoordinador" :class="[card, 'overflow-hidden xl:col-span-2']">
          <header class="flex flex-wrap items-start justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <div class="min-w-0">
              <h2 class="text-[16px] font-semibold text-ink">Incidencias por categoría</h2>
              <p class="mt-0.5 text-[13px] text-ink-soft">
                Distribución sobre
                <span class="font-data tabular-nums text-ink">{{ totalReportes }}</span>
                reportes registrados
              </p>
            </div>
          </header>

          <div class="p-5">
            <div
              v-if="cargando"
              class="h-48 animate-pulse rounded-ctl bg-surface-inset motion-reduce:animate-none"
              aria-hidden="true"
            ></div>

            <div v-else-if="errores.reportes" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!totalReportes" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                Todavía no hay incidencias registradas
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Cuando registres la primera, su distribución aparecerá aquí.
              </p>
              <router-link
                :to="{ name: 'reportes', query: { vista: 'nuevo' } }"
                :class="[btnS, 'mt-4']"
              >
                <span>Generar reporte</span>
                <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
              </router-link>
            </div>

            <template v-else>
              <div
                class="flex h-48 items-end justify-around gap-6 rounded-ctl border border-line-soft bg-surface-inset px-6 pb-4 pt-6"
              >
                <div
                  v-for="(item, index) in reportesPorCategoria"
                  :key="item.clave"
                  class="flex h-full w-24 flex-col items-center justify-end gap-2"
                >
                  <span class="font-data text-[13px] font-semibold tabular-nums text-ink">
                    {{ item.valor }}
                  </span>
                  <div
                    class="w-full rounded-t-tag transition-all duration-200"
                    :class="index === 0 ? 'bg-accent' : 'bg-accent/45'"
                    :style="{ height: Math.max(6, item.porcentaje) + '%' }"
                    :title="`${item.etiqueta}: ${item.valor} (${item.parte}% del total)`"
                  ></div>
                </div>
              </div>

              <div class="mt-4 flex flex-wrap items-center justify-center gap-6">
                <div
                  v-for="(item, index) in reportesPorCategoria"
                  :key="item.clave"
                  class="flex items-center gap-2"
                >
                  <span
                    class="h-2.5 w-2.5 rounded-tag"
                    :class="index === 0 ? 'bg-accent' : 'bg-accent/45'"
                  ></span>
                  <span class="text-[12px] font-medium text-ink-soft">
                    {{ item.etiqueta }} ·
                    <span class="font-data tabular-nums text-ink">{{ item.parte }}%</span>
                  </span>
                </div>
              </div>
            </template>
          </div>
        </section>

        <!-- ─────── SECRETARÍA: retardos por día ─────── -->
        <section v-else :class="[card, 'overflow-hidden xl:col-span-2']">
          <header class="flex flex-wrap items-start justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <div class="min-w-0">
              <h2 class="text-[16px] font-semibold text-ink">Retardos por día</h2>
              <p class="mt-0.5 text-[13px] text-ink-soft">Entradas registradas de lunes a hoy</p>
            </div>
          </header>

          <div class="p-5">
            <div
              v-if="cargando"
              class="h-48 animate-pulse rounded-ctl bg-surface-inset motion-reduce:animate-none"
              aria-hidden="true"
            ></div>

            <div v-else-if="errores.pases" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!hayRetardosSemana" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                Sin retardos registrados esta semana
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Los registros de lunes a hoy aparecerán en esta gráfica.
              </p>
            </div>

            <div
              v-else
              class="flex h-48 items-end justify-around gap-3 rounded-ctl border border-line-soft bg-surface-inset px-5 pb-4 pt-6"
            >
              <div
                v-for="item in retardosPorDia"
                :key="item.dia"
                class="flex h-full w-16 flex-col items-center justify-end gap-2"
              >
                <span class="font-data text-[13px] font-semibold tabular-nums text-ink">
                  {{ item.cantidad }}
                </span>
                <div
                  class="w-full rounded-t-tag transition-all duration-200"
                  :class="item.cantidad ? 'bg-accent' : 'bg-line-soft'"
                  :style="{ height: Math.max(5, item.porcentaje) + '%' }"
                  :title="`${item.dia}: ${item.cantidad} retardos`"
                ></div>
                <span class="text-[12px] font-medium text-ink-soft">{{ item.dia }}</span>
              </div>
            </div>
          </div>
        </section>

        <!-- ─────── ADMIN: movimientos recientes ─────── -->
        <section v-if="esAdmin" :class="[card, 'flex flex-col overflow-hidden']">
          <header class="flex items-center justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Movimientos recientes</h2>
            <router-link :to="{ name: 'auditorias' }" :class="btnMini">
              <span>Ver auditoría</span>
              <ArrowRightIcon class="ml-1 h-3.5 w-3.5" aria-hidden="true" />
            </router-link>
          </header>

          <div class="flex-1 p-5">
            <div v-if="cargando" class="space-y-3" aria-hidden="true">
              <div v-for="n in 5" :key="n" class="space-y-2 border-b border-line-soft pb-3 last:border-0 last:pb-0">
                <div class="h-3 w-2/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="h-3 w-3/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.administracion" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!auditorias.length" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                Todavía no hay movimientos registrados
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                La actividad del sistema se listará aquí.
              </p>
            </div>

            <div v-else class="divide-y divide-line-soft">
              <div
                v-for="aud in auditorias"
                :key="aud.id"
                class="py-3 first:pt-0 last:pb-0"
              >
                <div class="flex items-baseline justify-between gap-2">
                  <p class="truncate text-[14px] font-medium text-ink">{{ aud.usuario || '—' }}</p>
                  <span class="shrink-0 font-data text-[12px] tabular-nums text-ink-muted">
                    {{ horaDe(aud.fechaCreacion) }}
                  </span>
                </div>
                <p class="mt-0.5 text-[12px] font-semibold text-accent">
                  {{ [aud.accion, aud.modulo].filter(Boolean).join(' · ') || '—' }}
                </p>
                <p v-if="aud.descripcion" class="mt-0.5 text-[12px] leading-5 text-ink-soft">
                  {{ aud.descripcion }}
                </p>
              </div>
            </div>
          </div>
        </section>

        <!-- ─────── COORDINADOR: reportes recientes ─────── -->
        <section v-else-if="esCoordinador" :class="[card, 'flex flex-col overflow-hidden']">
          <header class="flex items-center justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Reportes recientes</h2>
            <router-link :to="{ name: 'reportes' }" :class="btnMini">
              <span>Ver todos</span>
              <ArrowRightIcon class="ml-1 h-3.5 w-3.5" aria-hidden="true" />
            </router-link>
          </header>

          <div class="flex-1 p-5">
            <div v-if="cargando" class="space-y-3" aria-hidden="true">
              <div v-for="n in 5" :key="n" class="flex items-center justify-between gap-3 border-b border-line-soft pb-3 last:border-0 last:pb-0">
                <div class="min-w-0 flex-1 space-y-2">
                  <div class="h-3 w-2/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                  <div class="h-3 w-3/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                </div>
                <div class="h-5 w-14 shrink-0 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.reportes" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!reportes.length" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                Todavía no hay reportes registrados
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Los últimos reportes aparecerán en esta lista.
              </p>
              <router-link
                :to="{ name: 'reportes', query: { vista: 'nuevo' } }"
                :class="[btnS, 'mt-4']"
              >
                <span>Generar reporte</span>
                <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
              </router-link>
            </div>

            <div v-else class="divide-y divide-line-soft">
              <div
                v-for="item in reportes.slice(0, 5)"
                :key="item.id"
                class="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div class="min-w-0 flex-1">
                  <p class="truncate text-[14px] font-medium text-ink">
                    {{ item.estudiante || '—' }}
                  </p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">
                    <span class="font-data tabular-nums">#{{ item.id }}</span> ·
                    {{ categoriaLabel(item.categoria) }} · {{ nivelLabel(item.nivel) }}
                  </p>
                </div>
                <span
                  class="shrink-0 rounded-tag border px-2 py-0.5 text-[11px] font-semibold"
                  :class="obtenerClaseGravedad(item.gravedad)"
                >
                  {{ item.gravedad || '—' }}
                </span>
              </div>
            </div>
          </div>
        </section>

        <!-- ─────── SECRETARÍA: estudiantes en alerta ─────── -->
        <section v-else :class="[card, 'flex flex-col overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Estudiantes en alerta</h2>
          </header>

          <div class="flex-1 p-5">
            <div v-if="cargando" class="space-y-3" aria-hidden="true">
              <div v-for="n in 5" :key="n" class="flex items-center justify-between gap-3 border-b border-line-soft pb-3 last:border-0 last:pb-0">
                <div class="space-y-2">
                  <div class="h-3 w-32 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                  <div class="h-3 w-20 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                </div>
                <div class="h-5 w-14 shrink-0 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.pases" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!alertaEstudiantes.length" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">
                Sin estudiantes en alerta este mes
              </p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Aparecerán aquí al acumular dos o más pases.
              </p>
            </div>

            <div v-else class="divide-y divide-line-soft">
              <div
                v-for="alerta in alertaEstudiantes.slice(0, 5)"
                :key="alerta.id"
                class="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div class="min-w-0">
                  <p class="truncate text-[14px] font-medium text-ink">{{ alerta.estudiante }}</p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">{{ nivelLabel(alerta.nivel) }}</p>
                </div>
                <span
                  class="shrink-0 rounded-tag border px-2 py-0.5 font-data text-[12px] font-semibold tabular-nums"
                  :class="
                    alerta.cantidad >= 3
                      ? 'border-error/30 bg-error-soft text-error'
                      : 'border-warn/30 bg-warn-soft text-warn'
                  "
                >
                  {{ alerta.cantidad }} de 3
                </span>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- Fila inferior: información complementaria por rol -->
      <div class="mt-5 grid grid-cols-1 gap-5" :class="claseFilaInferior">
        <!-- ADMIN: comunidad por nivel -->
        <section v-if="esAdmin" :class="[card, 'overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Comunidad por nivel</h2>
            <p class="mt-0.5 text-[13px] text-ink-soft">
              Estudiantes y secciones del período activo
            </p>
          </header>

          <div class="p-5">
            <div v-if="cargando" class="grid gap-4 sm:grid-cols-2" aria-hidden="true">
              <div
                v-for="n in 2"
                :key="n"
                class="rounded-ctl border border-line-soft bg-surface-inset p-4"
              >
                <div class="h-4 w-2/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-3 h-2 w-full animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-3 h-3 w-1/3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.resumen" class="py-8 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else class="grid gap-4 sm:grid-cols-2">
              <div
                v-for="nivel in nivelesComunidad"
                :key="nivel.etiqueta"
                class="rounded-ctl border border-line-soft bg-surface-inset p-4"
              >
                <div class="flex items-center justify-between gap-2">
                  <p class="text-[14px] font-semibold text-ink">{{ nivel.etiqueta }}</p>
                  <span class="font-data text-[12px] font-semibold tabular-nums text-accent">
                    {{ nivel.estudiantes }} estudiantes
                  </span>
                </div>
                <div class="mt-3 h-2 w-full overflow-hidden rounded-tag bg-line-soft">
                  <div
                    class="h-full rounded-tag bg-accent transition-all duration-200"
                    :style="{ width: nivel.porcentaje + '%' }"
                  ></div>
                </div>
                <p class="mt-2 text-[12px] text-ink-muted">
                  <span class="font-data tabular-nums text-ink-soft">{{ nivel.secciones }}</span>
                  secciones activas
                </p>
              </div>
            </div>
          </div>
        </section>

        <!-- COORDINADOR: distribución por gravedad -->
        <section v-if="esCoordinador" :class="[card, 'overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Distribución por gravedad</h2>
            <p class="mt-0.5 text-[13px] text-ink-soft">
              Proporción sobre el total de incidencias
            </p>
          </header>

          <div class="p-5">
            <div v-if="cargando" class="flex flex-col items-center py-6" aria-hidden="true">
              <div class="h-36 w-36 animate-pulse rounded-full bg-surface-inset motion-reduce:animate-none"></div>
              <div class="mt-4 h-3 w-40 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
            </div>

            <div v-else-if="errores.reportes" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!totalReportes" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">Sin incidencias registradas</p>
              <p class="mt-1 text-[13px] text-ink-muted">
                La proporción por gravedad aparecerá aquí.
              </p>
            </div>

            <template v-else>
              <div
                class="relative mx-auto mt-2 h-36 w-36 rounded-full"
                role="img"
                :aria-label="`${gravePorcentaje}% graves, ${levePorcentaje}% leves`"
                :style="{
                  background: `conic-gradient(var(--color-error, #b91c1c) 0 ${gravePorcentaje}%, var(--color-ok, #1f6e43) ${gravePorcentaje}% 100%)`,
                }"
              >
                <div
                  class="absolute inset-[14px] flex flex-col items-center justify-center rounded-full border border-line-soft bg-surface"
                >
                  <span class="font-data text-xl font-semibold tabular-nums text-ink">
                    {{ gravePorcentaje }}%
                  </span>
                  <span class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Graves
                  </span>
                </div>
              </div>

              <div class="mt-4 grid grid-cols-2 gap-3">
                <div class="rounded-ctl border border-line-soft bg-surface-inset p-3 text-center">
                  <p class="font-data text-[15px] font-semibold tabular-nums text-ok">
                    {{ totalLeves }}
                  </p>
                  <p class="mt-0.5 text-[12px] text-ink-soft">
                    Leves · <span class="font-data tabular-nums">{{ levePorcentaje }}%</span>
                  </p>
                </div>
                <div class="rounded-ctl border border-line-soft bg-surface-inset p-3 text-center">
                  <p class="font-data text-[15px] font-semibold tabular-nums text-error">
                    {{ totalGraves }}
                  </p>
                  <p class="mt-0.5 text-[12px] text-ink-soft">
                    Graves · <span class="font-data tabular-nums">{{ gravePorcentaje }}%</span>
                  </p>
                </div>
              </div>
            </template>
          </div>
        </section>

        <!-- COORDINADOR: ficha del último registro -->
        <section v-if="esCoordinador" :class="[card, 'flex flex-col overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Último registro</h2>
            <p class="mt-0.5 text-[13px] text-ink-soft">
              Detalle del reporte más reciente del área
            </p>
          </header>

          <div class="flex-1 p-5">
            <template v-if="cargando">
              <div class="space-y-3" aria-hidden="true">
                <div class="h-7 w-28 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="h-3 w-2/3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-4 h-24 animate-pulse rounded-ctl bg-surface-inset motion-reduce:animate-none"></div>
              </div>
            </template>

            <template v-else-if="ultimoReporte">
              <p class="font-data text-2xl font-semibold tabular-nums text-ink">
                {{ ultimoReporte.periodoLectivo || '—' }}
              </p>
              <p class="mt-0.5 text-[12px] text-ink-muted">
                Período lectivo del reporte
                <span class="font-data tabular-nums text-ink-soft">#{{ ultimoReporte.id }}</span>
              </p>

              <dl class="mt-4 divide-y divide-line-soft rounded-ctl border border-line-soft bg-surface-inset px-4 text-[13px]">
                <div class="flex items-center justify-between gap-3 py-2.5">
                  <dt class="text-ink-muted">Área</dt>
                  <dd class="font-medium text-ink">{{ especialidadUsuario || '—' }}</dd>
                </div>
                <div class="flex items-center justify-between gap-3 py-2.5">
                  <dt class="text-ink-muted">Fecha</dt>
                  <dd class="font-data tabular-nums text-ink">
                    {{ fechaCorta(ultimoReporte.fechaISO) }}
                  </dd>
                </div>
                <div class="flex items-center justify-between gap-3 py-2.5">
                  <dt class="text-ink-muted">Gravedad</dt>
                  <dd>
                    <span
                      class="inline-flex rounded-tag border px-2 py-0.5 text-[11px] font-semibold"
                      :class="obtenerClaseGravedad(ultimoReporte.gravedad)"
                    >
                      {{ ultimoReporte.gravedad || '—' }}
                    </span>
                  </dd>
                </div>
              </dl>
            </template>

            <div v-else class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">Aún no hay reportes registrados</p>
              <p class="mt-1 text-[13px] text-ink-muted">
                El último registro del período se mostrará aquí.
              </p>
            </div>
          </div>
        </section>

        <!-- COORDINADOR ACADÉMICO: comunidad educativa de su nivel -->
        <section v-if="esAcademico" :class="[card, 'overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Comunidad educativa</h2>
            <p class="mt-0.5 text-[13px] text-ink-soft">
              {{ nivelUsuario }} · {{ etiquetaPeriodo }}
            </p>
          </header>

          <div class="p-5">
            <div v-if="cargando" class="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-hidden="true">
              <div
                v-for="n in 5"
                :key="n"
                class="h-[72px] rounded-ctl border border-line-soft bg-surface-inset p-3.5"
              >
                <div class="h-3 w-16 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-3 h-5 w-10 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.resumen" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div
                v-for="metrica in comunidadAcademica"
                :key="metrica.titulo"
                class="rounded-ctl border border-line-soft bg-surface-inset p-3.5"
              >
                <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                  {{ metrica.titulo }}
                </p>
                <p class="mt-1.5 font-data text-xl font-semibold tabular-nums text-ink">
                  {{ metrica.valor }}
                </p>
              </div>
            </div>
          </div>
        </section>

        <!-- SECRETARÍA: últimos retardos de hoy -->
        <section v-if="esSecretaria" :class="[card, 'flex flex-col overflow-hidden']">
          <header class="flex items-center justify-between gap-3 border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Últimos retardos de hoy</h2>
            <router-link :to="{ name: 'pases' }" :class="btnMini">
              <span>Ver todos</span>
              <ArrowRightIcon class="ml-1 h-3.5 w-3.5" aria-hidden="true" />
            </router-link>
          </header>

          <div class="flex-1 p-5">
            <div v-if="cargando" class="space-y-3" aria-hidden="true">
              <div v-for="n in 5" :key="n" class="flex items-center justify-between gap-3 border-b border-line-soft pb-3 last:border-0 last:pb-0">
                <div class="min-w-0 flex-1 space-y-2">
                  <div class="h-3 w-2/5 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                  <div class="h-3 w-1/4 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                </div>
                <div class="h-5 w-12 shrink-0 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </div>

            <div v-else-if="errores.pases" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No se pudo cargar esta sección</p>
              <button type="button" :class="[btnS, 'mt-4']" @click="cargarDatos">
                Reintentar
              </button>
            </div>

            <div v-else-if="!retardosHoy.length" class="py-10 text-center">
              <p class="text-[14px] font-semibold text-ink">No hay retardos registrados hoy</p>
              <p class="mt-1 text-[13px] text-ink-muted">
                Los registros de entrada de hoy aparecerán aquí.
              </p>
              <router-link :to="{ name: 'pases' }" :class="[btnS, 'mt-4']">
                <span>Registrar retardo</span>
                <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
              </router-link>
            </div>

            <div v-else class="divide-y divide-line-soft">
              <div
                v-for="item in retardosHoy.slice(0, 5)"
                :key="item.id"
                class="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div class="min-w-0 flex-1">
                  <p class="truncate text-[14px] font-medium text-ink">
                    {{ item.estudiante || '—' }}
                  </p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">{{ nivelLabel(item.nivel) }}</p>
                </div>
                <span
                  class="shrink-0 rounded-tag border border-line bg-surface-inset px-2 py-0.5 font-data text-[12px] font-medium tabular-nums text-ink-soft"
                >
                  {{ item.hora || '—' }}
                </span>
              </div>
            </div>
          </div>
        </section>

        <!-- SECRETARÍA: pases del mes -->
        <section v-if="esSecretaria" :class="[card, 'flex flex-col overflow-hidden']">
          <header class="border-b border-line bg-surface-head px-5 py-4">
            <h2 class="text-[16px] font-semibold text-ink">Pases del mes</h2>
            <p class="mt-0.5 text-[13px] text-ink-soft">
              Entradas y salidas registradas en el mes en curso
            </p>
          </header>

          <div class="flex-1 p-5">
            <template v-if="cargando">
              <div class="space-y-3" aria-hidden="true">
                <div class="h-7 w-20 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="h-3 w-2/3 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
                <div class="mt-4 h-2.5 w-full animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none"></div>
              </div>
            </template>

            <template v-else>
              <p class="font-data text-2xl font-semibold tabular-nums text-ink">
                {{ totalPasesMes }}
              </p>
              <p class="mt-0.5 text-[12px] text-ink-muted">Total de pases emitidos</p>

              <div class="mt-4 h-2.5 w-full overflow-hidden rounded-tag bg-line-soft">
                <div
                  class="h-full rounded-tag bg-accent transition-all duration-200"
                  :style="{ width: entradasPorcentaje + '%' }"
                ></div>
              </div>

              <div class="mt-4 grid grid-cols-2 gap-3">
                <div class="rounded-ctl border border-line-soft bg-surface-inset p-3">
                  <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Entradas
                  </p>
                  <p class="mt-1 font-data text-lg font-semibold tabular-nums text-ink">
                    {{ entradasMes.length }}
                  </p>
                </div>
                <div class="rounded-ctl border border-line-soft bg-surface-inset p-3">
                  <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    Salidas
                  </p>
                  <p class="mt-1 font-data text-lg font-semibold tabular-nums text-ink">
                    {{ salidasMes }}
                  </p>
                </div>
              </div>
            </template>
          </div>
        </section>
      </div>
    </div>
  </main>
</template>

<style scoped>
.dashboard-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.dashboard-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.dashboard-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.dashboard-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.dashboard-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.dashboard-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>