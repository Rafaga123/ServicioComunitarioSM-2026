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
  BuildingOffice2Icon,
  CalendarDaysIcon,
  ExclamationTriangleIcon,
  ArrowRightIcon,
  ChartBarIcon,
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

const RolesUsuario = computed(() => sesion.usuario?.rol ?? 'SECRETARIA')
const esAdmin = computed(() => RolesUsuario.value === ROLES.ADMINISTRADOR)
const esCoordinador = computed(() => RolesUsuario.value === ROLES.COORDINADOR)
const esSecretaria = computed(() => RolesUsuario.value === ROLES.SECRETARIA)
const nombreUsuario = computed(() => sesion.usuario?.nombre || '')
const nivelUsuario = computed(
    () => etiquetaNivel(sesion.usuario?.nivel) || 'Todos los niveles'
)
const nivelFiltro = computed(() => sesion.usuario?.nivel || undefined)
const especialidadUsuario = computed(() =>
    etiquetaEspecialidad(sesion.usuario?.especialidad)
)
const esAcademico = computed(() =>
    esCoordinador.value
    && sesion.usuario?.especialidad === ESPECIALIDADES.ACADEMICO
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
    pasesMes.value.filter((p) => p.fechaISO === hoyISO)
)

const retardosSemana = computed(() =>
    pasesMes.value.filter(
        (p) => p.fechaISO >= inicioSemanaISO && p.fechaISO <= hoyISO
    )
)

const entradasMes = computed(() =>
    pasesMes.value.filter((p) => String(p.fechaISO).slice(0, 7) === mesActualISO)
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
        (a, b) => b.cantidad - a.cantidad || a.estudiante.localeCompare(b.estudiante)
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
    totalPasesMes.value ? Math.round((entradasMes.value.length / totalPasesMes.value) * 100) : 0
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
    totalReportes.value ? Math.round((totalGraves.value / totalReportes.value) * 100) : 0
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
    resumen.value?.periodo_lectivo ? `Período ${resumen.value.periodo_lectivo}` : 'Sin período activo'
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

const valorStat = (valor) => (cargando.value ? '…' : valor)

// ───────────── Presentación ─────────────
const nivelLabel = (nivel) => (nivel ? etiquetaNivel(nivel) : '—')
const horaDe = (valor) => String(valor || '').slice(11, 16) || '—'
const categoriaLabel = (categoria) =>
    ({ CONDUCTUAL: 'Conductual', ACADEMICO: 'Académica' })[categoria] || categoria || '—'

const obtenerClaseGravedad = (gravedad) => {
    if (gravedad === 'LEVE') return 'bg-[#dcfce7] text-[#15803d]'
    if (gravedad === 'GRAVE') return 'bg-red-100 text-red-700'
    return 'bg-[#f3f4f6] text-[#6b7280]'
}
</script>

<template>
    <div class="dashboard space-y-6">

        <!-- Encabezado: una sola acción contextual (el resto ya está en el sidebar) -->
        <header class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div class="min-w-0">
                <p class="text-[11px] font-bold uppercase tracking-[0.18em] text-[#16a34a]">Panel de control</p>
                <h1 class="mt-1.5 text-[1.75rem] font-bold leading-none text-[#14532d] sm:text-[2rem]">Dashboard</h1>
                <p class="mt-2 max-w-2xl text-sm leading-6 text-[#64748b]">
                    Hola, <span class="font-semibold text-[#0f172a]">{{ nombreUsuario || 'usuario' }}</span>
                    <span class="mx-1 text-[#cbd5e1]">·</span>{{ etiquetaRol(RolesUsuario) }}
                    <template v-if="especialidadUsuario">
                        <span class="mx-1 text-[#cbd5e1]">·</span>{{ especialidadUsuario }}
                    </template>
                    <span class="mx-1 text-[#cbd5e1]">·</span>{{ nivelUsuario }}
                </p>
            </div>

            <router-link
                v-if="esAdmin"
                :to="{ name: 'usuarios' }"
                class="pressable cta inline-flex shrink-0 items-center justify-center gap-2 rounded-[12px] border border-[#0b3d1f] bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_10px_24px_-18px_rgba(20,83,45,0.6)] hover:border-[#166534] hover:bg-[#166534]"
            >
                Gestionar usuarios <ArrowRightIcon class="cta-arrow h-4 w-4" aria-hidden="true" />
            </router-link>
            <router-link
                v-else-if="esCoordinador"
                :to="{ name: 'reportes', query: { vista: 'nuevo' } }"
                class="pressable cta inline-flex shrink-0 items-center justify-center gap-2 rounded-[12px] border border-[#0b3d1f] bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_10px_24px_-18px_rgba(20,83,45,0.6)] hover:border-[#166534] hover:bg-[#166534]"
            >
                Generar reporte <ArrowRightIcon class="cta-arrow h-4 w-4" aria-hidden="true" />
            </router-link>
            <router-link
                v-else
                :to="{ name: 'pases' }"
                class="pressable cta inline-flex shrink-0 items-center justify-center gap-2 rounded-[12px] border border-[#0b3d1f] bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(15,23,42,0.12),0_10px_24px_-18px_rgba(20,83,45,0.6)] hover:border-[#166534] hover:bg-[#166534]"
            >
                Registrar retardo <ArrowRightIcon class="cta-arrow h-4 w-4" aria-hidden="true" />
            </router-link>
        </header>

        <p v-if="cargando" class="sr-only" role="status">Cargando información del dashboard…</p>

        <div v-if="hayErrores" role="alert" aria-live="polite" class="flex flex-wrap items-center justify-between gap-3 rounded-[14px] border border-[rgba(138,28,20,0.16)] bg-[#fef2f2] px-4 py-3 text-sm font-semibold text-[#8a1c14] shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
            <span class="flex items-center gap-2">
                <ExclamationTriangleIcon class="h-4 w-4 shrink-0" aria-hidden="true" />
                {{ primerError }}
            </span>
            <button type="button" class="pressable rounded-[10px] border border-[rgba(138,28,20,0.22)] bg-white/70 px-3 py-1.5 text-xs font-bold hover:bg-white" @click="cargarDatos">Reintentar</button>
        </div>

        <!-- Indicadores superiores: el primero destacado en verde -->
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <article
                v-for="(stat, index) in tarjetasActuales"
                :key="stat.titulo"
                class="relative rounded-[22px] border p-1.5"
                :class="index === 0
                    ? 'border-[#0b3d1f] bg-[#14532d] shadow-[0_1px_2px_rgba(15,23,42,0.14),0_18px_40px_-24px_rgba(20,83,45,0.55)]'
                    : 'border-[rgba(15,23,42,0.08)] bg-[#f8fafc] shadow-[0_1px_2px_rgba(15,23,42,0.04),0_12px_32px_-24px_rgba(15,23,42,0.28)]'"
            >
                <div
                    class="relative flex h-full flex-col overflow-hidden rounded-[16px] p-4"
                    :class="index === 0
                        ? 'bg-gradient-to-br from-[#166534] to-[#0f3d22] ring-1 ring-inset ring-white/10'
                        : 'bg-white ring-1 ring-inset ring-[rgba(15,23,42,0.04)]'"
                >
                    <div class="relative z-10 flex items-start justify-between gap-3">
                        <p
                            class="text-[11px] font-semibold uppercase tracking-[0.14em]"
                            :class="index === 0 ? 'text-[#bbf7d0]' : 'text-[#64748b]'"
                        >{{ stat.titulo }}</p>
                        <span
                            class="flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px]"
                            :class="index === 0
                                ? 'bg-white/10 text-[#bbf7d0] ring-1 ring-inset ring-white/10'
                                : 'bg-[#f0fdf4] text-[#15803d] ring-1 ring-inset ring-[rgba(22,163,74,0.12)]'"
                        >
                            <component :is="stat.icono" class="h-4 w-4" aria-hidden="true" />
                        </span>
                    </div>
                    <p
                        class="relative z-10 mt-4 text-[2rem] font-extrabold leading-none tracking-[-0.03em]"
                        :class="index === 0 ? 'text-white' : 'text-[#0f172a]'"
                    >{{ valorStat(stat.valor) }}</p>
                    <p
                        class="relative z-10 mt-2 text-xs leading-5"
                        :class="index === 0 ? 'text-[#bbf7d0]' : 'text-[#94a3b8]'"
                    >{{ stat.nota }}</p>
                    <div
                        v-if="index === 0"
                        class="pointer-events-none absolute -right-10 -top-12 h-36 w-36 rounded-full bg-white/[0.06]"
                        aria-hidden="true"
                    ></div>
                </div>
            </article>
        </div>

        <!-- Zona principal: tarjeta ancha + tarjeta lateral -->
        <div class="grid grid-cols-1 gap-5 xl:grid-cols-3">

            <!-- ─────── ADMIN: resumen institucional ─────── -->
            <section v-if="esAdmin" class="panel p-5 sm:p-6 xl:col-span-2">
                <div class="mb-5 flex flex-wrap items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Resumen institucional</h2>
                        <p class="panel-sub">Registros activos del período lectivo en curso</p>
                    </div>
                    <span class="shrink-0 rounded-full border border-[rgba(22,163,74,0.14)] bg-[#f0fdf4] px-3 py-1 text-xs font-semibold text-[#15803d]">
                        {{ etiquetaPeriodo }}
                    </span>
                </div>
                <div v-if="cargando" class="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-hidden="true">
                    <div v-for="n in 6" :key="n" class="tile h-[86px] p-4">
                        <div class="skeleton h-3 w-20 rounded-full"></div>
                        <div class="skeleton mt-3 h-6 w-12 rounded-md"></div>
                    </div>
                </div>
                <div v-else-if="errores.resumen" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar el resumen institucional.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <div
                        v-for="metrica in metricasInstitucionales"
                        :key="metrica.titulo"
                        class="tile p-4"
                    >
                        <div class="flex items-center gap-2 text-[#16a34a]">
                            <component :is="metrica.icono" class="h-4 w-4 shrink-0" aria-hidden="true" />
                            <span class="truncate text-xs font-semibold text-[#64748b]">{{ metrica.titulo }}</span>
                        </div>
                        <p class="mt-2 text-2xl font-extrabold tracking-[-0.02em] text-[#0f172a]">{{ metrica.valor }}</p>
                    </div>
                </div>
            </section>

            <!-- ─────── COORDINADOR: incidencias por categoría ─────── -->
            <section v-else-if="esCoordinador" class="panel p-5 sm:p-6 xl:col-span-2">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Incidencias por categoría</h2>
                        <p class="panel-sub">Distribución sobre {{ totalReportes }} reportes registrados</p>
                    </div>
                    <span class="icon-chip">
                        <ChartBarIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" aria-hidden="true">
                    <div class="skeleton h-48 w-full rounded-[14px]"></div>
                </div>
                <div v-else-if="errores.reportes" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!totalReportes" class="state-block">
                    <span class="state-icon">
                        <ChartBarIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Todavía no hay incidencias registradas.</p>
                    <p class="state-hint">Cuando registres la primera, su distribución aparecerá aquí.</p>
                    <router-link :to="{ name: 'reportes', query: { vista: 'nuevo' } }" class="state-action pressable">
                        Generar reporte <ArrowRightIcon class="h-3.5 w-3.5" aria-hidden="true" />
                    </router-link>
                </div>
                <template v-else>
                    <div class="chart-bars flex h-48 items-end justify-around gap-4 rounded-[14px] border border-[rgba(15,23,42,0.06)] bg-[#f8fafc] px-5 pb-4 pt-6">
                        <div
                            v-for="(item, index) in reportesPorCategoria"
                            :key="item.clave"
                            class="flex h-full w-24 flex-col items-center justify-end gap-2"
                        >
                            <span class="text-sm font-bold text-[#0f172a]">{{ item.valor }}</span>
                            <div
                                class="bar w-full rounded-t-[8px]"
                                :class="index === 0 ? 'bg-[#16a34a]' : 'bg-[#86efac]'"
                                :style="{ height: Math.max(6, item.porcentaje) + '%' }"
                                :title="`${item.etiqueta}: ${item.valor} (${item.parte}% del total)`"
                            ></div>
                        </div>
                    </div>
                    <div class="mt-4 flex flex-wrap items-center justify-center gap-6">
                        <div v-for="(item, index) in reportesPorCategoria" :key="item.clave" class="flex items-center gap-2">
                            <span class="h-2.5 w-2.5 rounded-full" :class="index === 0 ? 'bg-[#16a34a]' : 'bg-[#86efac]'"></span>
                            <span class="text-xs font-semibold text-[#64748b]">{{ item.etiqueta }} · {{ item.parte }}%</span>
                        </div>
                    </div>
                </template>
            </section>

            <!-- ─────── SECRETARÍA: retardos por día ─────── -->
            <section v-else class="panel p-5 sm:p-6 xl:col-span-2">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Retardos por día</h2>
                        <p class="panel-sub">Entradas registradas de lunes a hoy</p>
                    </div>
                    <span class="icon-chip">
                        <ClockIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" aria-hidden="true">
                    <div class="skeleton h-48 w-full rounded-[14px]"></div>
                </div>
                <div v-else-if="errores.pases" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!hayRetardosSemana" class="state-block">
                    <span class="state-icon">
                        <ClockIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Sin retardos registrados esta semana.</p>
                    <p class="state-hint">Los registros de lunes a hoy aparecerán en esta gráfica.</p>
                </div>
                <template v-else>
                    <div class="chart-bars chart-bars--days flex h-48 items-end justify-around gap-3 rounded-[14px] border border-[rgba(15,23,42,0.06)] bg-[#f8fafc] px-5 pb-4 pt-6">
                        <div
                            v-for="item in retardosPorDia"
                            :key="item.dia"
                            class="flex h-full w-16 flex-col items-center justify-end gap-2"
                        >
                            <span class="text-sm font-bold text-[#0f172a]">{{ item.cantidad }}</span>
                            <div
                                class="bar w-full rounded-t-[8px]"
                                :class="item.cantidad ? 'bg-[#16a34a]' : 'bg-[#dcfce7]'"
                                :style="{ height: Math.max(5, item.porcentaje) + '%' }"
                                :title="`${item.dia}: ${item.cantidad} retardos`"
                            ></div>
                            <span class="text-xs font-semibold text-[#64748b]">{{ item.dia }}</span>
                        </div>
                    </div>
                </template>
            </section>

            <!-- ─────── ADMIN: movimientos recientes ─────── -->
            <section v-if="esAdmin" class="panel p-5 sm:p-6">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="panel-title">Movimientos recientes</h2>
                    <router-link :to="{ name: 'auditorias' }" class="text-link pressable inline-flex items-center gap-1 text-xs font-bold text-[#15803d]">
                        Ver auditoría <ArrowRightIcon class="cta-arrow h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <div v-if="cargando" class="space-y-3" aria-hidden="true">
                    <div v-for="n in 5" :key="n" class="flex items-start gap-3">
                        <div class="skeleton h-9 w-9 shrink-0 rounded-full"></div>
                        <div class="min-w-0 flex-1 space-y-2">
                            <div class="skeleton h-3 w-2/5 rounded-full"></div>
                            <div class="skeleton h-3 w-3/5 rounded-full"></div>
                        </div>
                    </div>
                </div>
                <div v-else-if="errores.administracion" class="state-block state-block--tall">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!auditorias.length" class="state-block state-block--tall">
                    <span class="state-icon">
                        <ClipboardDocumentListIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Todavía no hay movimientos registrados.</p>
                    <p class="state-hint">La actividad del sistema se listará aquí.</p>
                </div>
                <div v-else class="space-y-1">
                    <div v-for="aud in auditorias" :key="aud.id" class="row flex items-start gap-3 border-b border-[rgba(15,23,42,0.05)] py-3 first:pt-0 last:border-0 last:pb-0">
                        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#f0fdf4] text-xs font-bold text-[#14532d] ring-1 ring-inset ring-[rgba(22,163,74,0.12)]">
                            {{ (aud.usuario || '—').charAt(0).toUpperCase() }}
                        </div>
                        <div class="min-w-0 flex-1">
                            <div class="flex items-baseline justify-between gap-2">
                                <p class="truncate text-sm font-semibold text-[#0f172a]">{{ aud.usuario || '—' }}</p>
                                <span class="shrink-0 text-[11px] font-semibold text-[#94a3b8]">{{ horaDe(aud.fechaCreacion) }}</span>
                            </div>
                            <p class="text-xs font-medium text-[#15803d]">{{ [aud.accion, aud.modulo].filter(Boolean).join(' · ') || '—' }}</p>
                            <p v-if="aud.descripcion" class="mt-0.5 text-xs leading-5 text-[#64748b]">{{ aud.descripcion }}</p>
                        </div>
                    </div>
                </div>
            </section>

            <!-- ─────── COORDINADOR: reportes recientes (única lista) ─────── -->
            <section v-else-if="esCoordinador" class="panel p-5 sm:p-6">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="panel-title">Reportes recientes</h2>
                    <router-link :to="{ name: 'reportes' }" class="text-link pressable inline-flex items-center gap-1 text-xs font-bold text-[#15803d]">
                        Ver todos <ArrowRightIcon class="cta-arrow h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <div v-if="cargando" class="space-y-3" aria-hidden="true">
                    <div v-for="n in 5" :key="n" class="tile flex items-center gap-3 p-3">
                        <div class="skeleton h-9 w-9 shrink-0 rounded-full"></div>
                        <div class="min-w-0 flex-1 space-y-2">
                            <div class="skeleton h-3 w-2/5 rounded-full"></div>
                            <div class="skeleton h-3 w-3/5 rounded-full"></div>
                        </div>
                        <div class="skeleton h-5 w-14 shrink-0 rounded-full"></div>
                    </div>
                </div>
                <div v-else-if="errores.reportes" class="state-block state-block--tall">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!reportes.length" class="state-block state-block--tall">
                    <span class="state-icon">
                        <DocumentTextIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Todavía no hay reportes registrados.</p>
                    <p class="state-hint">Los últimos reportes aparecerán en esta lista.</p>
                    <router-link :to="{ name: 'reportes', query: { vista: 'nuevo' } }" class="state-action pressable">
                        Generar reporte <ArrowRightIcon class="h-3.5 w-3.5" aria-hidden="true" />
                    </router-link>
                </div>
                <div v-else class="space-y-3">
                    <div v-for="item in reportes.slice(0, 5)" :key="item.id" class="tile flex items-center gap-3 p-3">
                        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-xs font-bold text-[#14532d] ring-1 ring-inset ring-[rgba(15,23,42,0.08)]">
                            {{ (item.estudiante || '—').charAt(0).toUpperCase() }}
                        </div>
                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-semibold text-[#0f172a]">{{ item.estudiante || '—' }}</p>
                            <p class="text-xs text-[#64748b]">#{{ item.id }} · {{ categoriaLabel(item.categoria) }} · {{ nivelLabel(item.nivel) }}</p>
                        </div>
                        <span class="shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ring-black/[0.04]" :class="obtenerClaseGravedad(item.gravedad)">
                            {{ item.gravedad || '—' }}
                        </span>
                    </div>
                </div>
            </section>

            <!-- ─────── SECRETARÍA: estudiantes en alerta ─────── -->
            <section v-else class="panel p-5 sm:p-6">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <h2 class="panel-title">Estudiantes en alerta</h2>
                    <span class="icon-chip">
                        <ExclamationTriangleIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" class="space-y-3" aria-hidden="true">
                    <div v-for="n in 5" :key="n" class="flex items-center justify-between gap-3">
                        <div class="flex items-center gap-3">
                            <div class="skeleton h-10 w-10 shrink-0 rounded-full"></div>
                            <div class="space-y-2">
                                <div class="skeleton h-3 w-32 rounded-full"></div>
                                <div class="skeleton h-3 w-20 rounded-full"></div>
                            </div>
                        </div>
                        <div class="skeleton h-5 w-14 shrink-0 rounded-full"></div>
                    </div>
                </div>
                <div v-else-if="errores.pases" class="state-block state-block--tall">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!alertaEstudiantes.length" class="state-block state-block--tall">
                    <span class="state-icon">
                        <ShieldCheckIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Sin estudiantes en alerta este mes.</p>
                    <p class="state-hint">Aparecerán aquí al acumular dos o más pases.</p>
                </div>
                <div v-else class="space-y-1">
                    <div v-for="alerta in alertaEstudiantes.slice(0, 5)" :key="alerta.id" class="row flex items-center justify-between gap-3 border-b border-[rgba(15,23,42,0.05)] py-3 first:pt-0 last:border-0 last:pb-0">
                        <div class="flex min-w-0 items-center gap-3">
                            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#f0fdf4] text-xs font-bold text-[#14532d] ring-1 ring-inset ring-[rgba(22,163,74,0.12)]">
                                {{ (alerta.estudiante || '—').charAt(0).toUpperCase() }}
                            </div>
                            <div class="min-w-0">
                                <p class="truncate text-sm font-semibold text-[#0f172a]">{{ alerta.estudiante }}</p>
                                <p class="text-xs text-[#64748b]">{{ nivelLabel(alerta.nivel) }}</p>
                            </div>
                        </div>
                        <span class="shrink-0 rounded-full px-2.5 py-1 text-xs font-bold ring-1 ring-inset ring-black/[0.04]" :class="alerta.cantidad >= 3 ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'">
                            {{ alerta.cantidad }} de 3
                        </span>
                    </div>
                </div>
            </section>
        </div>

        <!-- Fila inferior: información complementaria, sin repetir el sidebar -->
        <div class="flex flex-col gap-5 lg:flex-row">

            <!-- ADMIN: comunidad por nivel -->
            <section v-if="esAdmin" class="panel min-w-0 flex-1 p-5 sm:p-6">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Comunidad por nivel</h2>
                        <p class="panel-sub">Estudiantes y secciones del período activo</p>
                    </div>
                    <span class="icon-chip">
                        <AcademicCapIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" class="grid gap-4 sm:grid-cols-2" aria-hidden="true">
                    <div v-for="n in 2" :key="n" class="tile p-4">
                        <div class="skeleton h-4 w-2/5 rounded-full"></div>
                        <div class="skeleton mt-3 h-2.5 w-full rounded-full"></div>
                        <div class="skeleton mt-3 h-3 w-1/3 rounded-full"></div>
                    </div>
                </div>
                <div v-else-if="errores.resumen" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else class="grid gap-4 sm:grid-cols-2">
                    <div v-for="nivel in nivelesComunidad" :key="nivel.etiqueta" class="tile p-4">
                        <div class="flex items-center justify-between gap-2">
                            <p class="text-sm font-bold text-[#0f172a]">{{ nivel.etiqueta }}</p>
                            <span class="text-xs font-semibold text-[#15803d]">{{ nivel.estudiantes }} estudiantes</span>
                        </div>
                        <div class="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-[#dcfce7]">
                            <div class="meter-fill h-full rounded-full bg-[#16a34a]" :style="{ width: nivel.porcentaje + '%' }"></div>
                        </div>
                        <p class="mt-2 text-xs text-[#64748b]">{{ nivel.secciones }} secciones activas</p>
                    </div>
                </div>
            </section>

            <!-- COORDINADOR: distribución por gravedad -->
            <section v-if="esCoordinador" class="panel min-w-0 flex-1 p-5 sm:p-6">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Distribución por gravedad</h2>
                        <p class="panel-sub">Proporción sobre el total de incidencias</p>
                    </div>
                    <span class="icon-chip">
                        <ChartBarIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" class="state-block" aria-hidden="true">
                    <div class="skeleton h-36 w-36 rounded-full"></div>
                    <div class="skeleton mt-4 h-3 w-40 rounded-full"></div>
                </div>
                <div v-else-if="errores.reportes" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!totalReportes" class="state-block">
                    <span class="state-icon">
                        <ChartBarIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">Sin incidencias registradas.</p>
                    <p class="state-hint">La proporción por gravedad aparecerá aquí.</p>
                </div>
                <template v-else>
                    <div
                        class="donut relative mx-auto mt-4 h-36 w-36 rounded-full"
                        role="img"
                        :aria-label="`${gravePorcentaje}% graves, ${levePorcentaje}% leves`"
                        :style="{ background: `conic-gradient(#dc2626 0 ${gravePorcentaje}%, #16a34a ${gravePorcentaje}% 100%)` }"
                    >
                        <div class="absolute inset-[12px] flex flex-col items-center justify-center rounded-full bg-white shadow-[inset_0_0_0_1px_rgba(15,23,42,0.04)]">
                            <span class="text-2xl font-extrabold tracking-[-0.02em] text-[#14532d]">{{ gravePorcentaje }}%</span>
                            <span class="text-[10px] font-semibold uppercase tracking-[0.12em] text-[#64748b]">Graves</span>
                        </div>
                    </div>
                    <div class="mt-4 flex justify-center gap-6">
                        <div class="text-center">
                            <p class="text-sm font-bold text-[#15803d]">{{ totalLeves }}</p>
                            <p class="text-xs text-[#64748b]">Leves · {{ levePorcentaje }}%</p>
                        </div>
                        <div class="text-center">
                            <p class="text-sm font-bold text-red-600">{{ totalGraves }}</p>
                            <p class="text-xs text-[#64748b]">Graves · {{ gravePorcentaje }}%</p>
                        </div>
                    </div>
                </template>
            </section>

            <!-- COORDINADOR: ficha del período (dato no mostrado en los KPIs) -->
            <section v-if="esCoordinador" class="panel-dark min-w-0 flex-1 p-5 sm:p-6">
                <div class="flex items-start justify-between gap-3">
                    <h2 class="panel-title text-white">Último registro</h2>
                    <span class="icon-chip icon-chip-dark">
                        <DocumentTextIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <template v-if="cargando">
                    <div class="mt-6 space-y-3" aria-hidden="true">
                        <div class="skeleton h-8 w-24 rounded-lg"></div>
                        <div class="skeleton h-3 w-2/3 rounded-full"></div>
                        <div class="skeleton mt-5 h-3 w-full rounded-full"></div>
                        <div class="skeleton h-3 w-4/5 rounded-full"></div>
                    </div>
                </template>
                <template v-else-if="ultimoReporte">
                    <p class="mt-6 text-3xl font-extrabold tracking-[-0.02em] text-white">{{ ultimoReporte.periodoLectivo || '—' }}</p>
                    <p class="text-xs text-[#bbf7d0]">Período lectivo del reporte #{{ ultimoReporte.id }}</p>
                    <div class="mt-5 space-y-2 border-t border-white/10 pt-4 text-sm">
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Área</span><span class="font-semibold">{{ especialidadUsuario || '—' }}</span></p>
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Fecha</span><span class="font-semibold">{{ fechaCorta(ultimoReporte.fechaISO) }}</span></p>
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Gravedad</span><span class="font-semibold">{{ ultimoReporte.gravedad || '—' }}</span></p>
                    </div>
                </template>
                <div v-else class="state-block state-block--dark">
                    <span class="state-icon icon-chip-dark">
                        <DocumentTextIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title text-white">Aún no hay reportes registrados.</p>
                    <p class="state-hint text-[#bbf7d0]">El último registro del período se mostrará aquí.</p>
                </div>
            </section>

            <!-- COORDINADOR ACADÉMICO: comunidad educativa de su nivel -->
            <section v-if="esAcademico" class="panel min-w-0 flex-1 p-5 sm:p-6">
                <div class="mb-5 flex items-start justify-between gap-3">
                    <div class="min-w-0">
                        <h2 class="panel-title">Comunidad educativa</h2>
                        <p class="panel-sub">{{ nivelUsuario }} · {{ etiquetaPeriodo }}</p>
                    </div>
                    <span class="icon-chip">
                        <BuildingOffice2Icon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <div v-if="cargando" class="grid grid-cols-2 gap-3 sm:grid-cols-3" aria-hidden="true">
                    <div v-for="n in 5" :key="n" class="tile h-[74px] p-3">
                        <div class="skeleton h-3 w-16 rounded-full"></div>
                        <div class="skeleton mt-3 h-5 w-10 rounded-md"></div>
                    </div>
                </div>
                <div v-else-if="errores.resumen" class="state-block">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <div v-for="metrica in comunidadAcademica" :key="metrica.titulo" class="tile p-3">
                        <p class="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#64748b]">{{ metrica.titulo }}</p>
                        <p class="mt-1 text-xl font-extrabold tracking-[-0.02em] text-[#0f172a]">{{ metrica.valor }}</p>
                    </div>
                </div>
            </section>

            <!-- SECRETARÍA: últimos retardos de hoy -->
            <section v-if="esSecretaria" class="panel min-w-0 flex-1 p-5 sm:p-6">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="panel-title">Últimos retardos de hoy</h2>
                    <router-link :to="{ name: 'pases' }" class="text-link pressable inline-flex items-center gap-1 text-xs font-bold text-[#15803d]">
                        Ver todos <ArrowRightIcon class="cta-arrow h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <div v-if="cargando" class="space-y-3" aria-hidden="true">
                    <div v-for="n in 5" :key="n" class="tile flex items-center gap-3 p-3">
                        <div class="skeleton h-9 w-9 shrink-0 rounded-full"></div>
                        <div class="min-w-0 flex-1 space-y-2">
                            <div class="skeleton h-3 w-2/5 rounded-full"></div>
                            <div class="skeleton h-3 w-1/4 rounded-full"></div>
                        </div>
                        <div class="skeleton h-3 w-10 shrink-0 rounded-full"></div>
                    </div>
                </div>
                <div v-else-if="errores.pases" class="state-block state-block--tall">
                    <span class="state-icon state-icon-error">
                        <ExclamationTriangleIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No se pudo cargar esta sección.</p>
                    <button type="button" class="state-action pressable" @click="cargarDatos">Reintentar</button>
                </div>
                <div v-else-if="!retardosHoy.length" class="state-block state-block--tall">
                    <span class="state-icon">
                        <ClockIcon class="h-5 w-5" aria-hidden="true" />
                    </span>
                    <p class="state-title">No hay retardos registrados hoy.</p>
                    <p class="state-hint">Los registros de entrada de hoy aparecerán aquí.</p>
                    <router-link :to="{ name: 'pases' }" class="state-action pressable">
                        Registrar retardo <ArrowRightIcon class="h-3.5 w-3.5" aria-hidden="true" />
                    </router-link>
                </div>
                <div v-else class="space-y-3">
                    <div v-for="item in retardosHoy.slice(0, 5)" :key="item.id" class="tile flex items-center gap-3 p-3">
                        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#f0fdf4] text-xs font-bold text-[#14532d] ring-1 ring-inset ring-[rgba(22,163,74,0.12)]">
                            {{ (item.estudiante || '—').charAt(0).toUpperCase() }}
                        </span>
                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-semibold text-[#0f172a]">{{ item.estudiante || '—' }}</p>
                            <p class="text-xs text-[#64748b]">{{ nivelLabel(item.nivel) }}</p>
                        </div>
                        <span class="shrink-0 text-xs font-bold text-[#15803d]">{{ item.hora || '—' }}</span>
                    </div>
                </div>
            </section>

            <!-- SECRETARÍA: pases del mes -->
            <section v-if="esSecretaria" class="panel-dark min-w-0 flex-1 p-5 sm:p-6">
                <div class="flex items-start justify-between gap-3">
                    <h2 class="panel-title text-white">Pases del mes</h2>
                    <span class="icon-chip icon-chip-dark">
                        <ClipboardDocumentListIcon class="h-4 w-4" aria-hidden="true" />
                    </span>
                </div>
                <template v-if="cargando">
                    <div class="mt-6 space-y-3" aria-hidden="true">
                        <div class="skeleton h-8 w-20 rounded-lg"></div>
                        <div class="skeleton h-3 w-2/3 rounded-full"></div>
                        <div class="skeleton mt-4 h-2.5 w-full rounded-full"></div>
                    </div>
                </template>
                <template v-else>
                    <p class="mt-6 text-3xl font-extrabold tracking-[-0.02em] text-white">{{ totalPasesMes }}</p>
                    <p class="text-xs text-[#bbf7d0]">Entradas y salidas registradas</p>
                    <div class="mt-4 flex h-2.5 w-full overflow-hidden rounded-full bg-white/20">
                        <div class="meter-fill h-full rounded-full bg-[#86efac]" :style="{ width: entradasPorcentaje + '%' }"></div>
                    </div>
                    <div class="mt-3 flex justify-between text-sm">
                        <span>Entradas <strong class="ml-1 font-semibold">{{ entradasMes.length }}</strong></span>
                        <span>Salidas <strong class="ml-1 font-semibold">{{ salidasMes }}</strong></span>
                    </div>
                </template>
            </section>
        </div>

    </div>
</template>

<style scoped>
/* ───────────── Tokens de geometría y movimiento ───────────── */
.dashboard {
  --line: rgba(15, 23, 42, 0.08);
  --line-soft: rgba(15, 23, 42, 0.05);
  --surface-muted: #f8fafc;
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  font-variant-numeric: tabular-nums;
}

.dashboard h1 {
  letter-spacing: -0.02em;
}

.dashboard h2 {
  letter-spacing: -0.012em;
}

/* ───────────── Superficies y bordes ───────────── */
.panel {
  border: 1px solid var(--line);
  border-radius: 20px;
  background: #fff;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.04),
    0 12px 32px -24px rgba(15, 23, 42, 0.22);
}

.panel-dark {
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 20px;
  background:
    radial-gradient(120% 120% at 100% 0%, rgba(134, 239, 172, 0.16) 0%, rgba(134, 239, 172, 0) 55%),
    linear-gradient(160deg, #14532d 0%, #0f3d22 100%);
  color: #fff;
  box-shadow:
    0 1px 2px rgba(15, 23, 42, 0.12),
    0 18px 40px -26px rgba(20, 83, 45, 0.45);
}

.panel-dark .panel-title {
  color: #fff;
}

.tile {
  border: 1px solid var(--line-soft);
  border-radius: 14px;
  background: var(--surface-muted);
}

.panel-title {
  color: #14532d;
  font-size: 1.0625rem;
  font-weight: 700;
  line-height: 1.35;
  letter-spacing: -0.012em;
}

.panel-sub {
  margin-top: 2px;
  color: #64748b;
  font-size: 0.75rem;
  line-height: 1.5;
}

.icon-chip {
  display: inline-flex;
  width: 2.25rem;
  height: 2.25rem;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(22, 163, 74, 0.12);
  border-radius: 10px;
  background: #f0fdf4;
  color: #15803d;
}

.icon-chip-dark {
  border-color: rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.08);
  color: #bbf7d0;
}

/* ───────────── Feedback táctil ───────────── */
.pressable {
  transition:
    transform 160ms var(--ease-out),
    background-color 180ms ease,
    border-color 180ms ease,
    color 180ms ease,
    box-shadow 180ms var(--ease-out);
}

.pressable:active {
  transform: scale(0.97);
}

.pressable:focus-visible {
  outline: 2px solid #16a34a;
  outline-offset: 2px;
}

.text-link:active {
  transform: none;
}

.cta-arrow {
  transition: transform 160ms var(--ease-out);
}

@media (hover: hover) and (pointer: fine) {
  .cta:hover .cta-arrow,
  .text-link:hover .cta-arrow {
    transform: translateX(2px);
  }

  .text-link:hover {
    text-decoration: underline;
    text-underline-offset: 3px;
  }

  .state-action:hover {
    border-color: rgba(22, 163, 74, 0.28);
    background: #dcfce7;
  }
}

/* ───────────── Gráficas: solo transform y opacity ───────────── */
.bar {
  transform-origin: bottom;
  animation: bar-rise 280ms var(--ease-out) both;
}

.chart-bars > div:nth-child(2) .bar {
  animation-delay: 40ms;
}

.chart-bars > div:nth-child(3) .bar {
  animation-delay: 80ms;
}

.chart-bars > div:nth-child(4) .bar {
  animation-delay: 120ms;
}

.chart-bars > div:nth-child(5) .bar {
  animation-delay: 160ms;
}

.meter-fill {
  transform-origin: left;
  animation: meter-grow 280ms var(--ease-out) both;
}

.donut {
  animation: fade-scale-in 280ms var(--ease-out) both;
}

@keyframes bar-rise {
  from {
    opacity: 0;
    transform: scaleY(0.6);
  }
  to {
    opacity: 1;
    transform: scaleY(1);
  }
}

@keyframes meter-grow {
  from {
    opacity: 0.4;
    transform: scaleX(0.02);
  }
  to {
    opacity: 1;
    transform: scaleX(1);
  }
}

@keyframes fade-scale-in {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

/* ───────────── Carga y vacío sin saltos de layout ───────────── */
.skeleton {
  position: relative;
  overflow: hidden;
  background: #eef2f7;
}

.skeleton::after {
  content: "";
  position: absolute;
  inset: 0;
  transform: translateX(-100%);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.75), transparent);
  animation: skeleton-sweep 1.6s linear infinite;
}

.panel-dark .skeleton {
  background: rgba(255, 255, 255, 0.14);
}

.panel-dark .skeleton::after {
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.22), transparent);
}

@keyframes skeleton-sweep {
  to {
    transform: translateX(100%);
  }
}

.state-block {
  display: flex;
  min-height: 11.5rem;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  padding: 1.5rem 1rem;
  text-align: center;
}

.state-block--tall {
  min-height: 17rem;
}

.state-block--dark {
  min-height: 14rem;
}

.state-block--dark .state-title {
  color: #fff;
}

.state-block--dark .state-hint {
  color: #bbf7d0;
}

.state-icon {
  display: inline-flex;
  width: 2.5rem;
  height: 2.5rem;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(22, 163, 74, 0.12);
  border-radius: 9999px;
  background: #f0fdf4;
  color: #15803d;
}

.state-icon-error {
  border-color: rgba(185, 28, 28, 0.12);
  background: #fef2f2;
  color: #b91c1c;
}

.state-title {
  max-width: 30ch;
  color: #334155;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.5;
}

.state-hint {
  max-width: 34ch;
  color: #94a3b8;
  font-size: 0.75rem;
  line-height: 1.5;
}

.state-action {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  margin-top: 0.25rem;
  border: 1px solid rgba(22, 163, 74, 0.18);
  border-radius: 10px;
  background: #f0fdf4;
  padding: 0.4rem 0.75rem;
  color: #15803d;
  font-size: 0.75rem;
  font-weight: 700;
}

/* ───────────── Movimiento reducido ───────────── */
@media (prefers-reduced-motion: reduce) {
  .pressable,
  .cta-arrow {
    transition-property: background-color, border-color, color, box-shadow;
  }

  .pressable:active,
  .text-link:active {
    transform: none;
  }

  .bar,
  .meter-fill,
  .donut {
    animation: none;
  }

  .skeleton::after {
    opacity: 0.4;
    animation: none;
  }
}

@media (prefers-reduced-motion: reduce) and (hover: hover) and (pointer: fine) {
  .cta:hover .cta-arrow,
  .text-link:hover .cta-arrow {
    transform: none;
  }
}
</style>
