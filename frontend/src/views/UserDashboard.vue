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
    <div class="space-y-6">

        <!-- Encabezado: una sola acción contextual (el resto ya está en el sidebar) -->
        <header class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
                <p class="text-xs font-bold uppercase tracking-[0.18em] text-[#16a34a]">Panel de control</p>
                <h1 class="mt-1 text-2xl font-bold text-[#14532d] sm:text-3xl">Dashboard</h1>
                <p class="mt-1 text-sm text-[#6b7280]">
                    Hola, <span class="font-semibold text-[#111827]">{{ nombreUsuario || 'usuario' }}</span>
                    <span class="mx-1 text-[#d1d5db]">·</span>{{ etiquetaRol(RolesUsuario) }}
                    <template v-if="especialidadUsuario">
                        <span class="mx-1 text-[#d1d5db]">·</span>{{ especialidadUsuario }}
                    </template>
                    <span class="mx-1 text-[#d1d5db]">·</span>{{ nivelUsuario }}
                </p>
            </div>

            <router-link
                v-if="esAdmin"
                :to="{ name: 'usuarios' }"
                class="inline-flex items-center justify-center gap-2 rounded-xl bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(20,83,45,0.22)] transition hover:bg-[#166534]"
            >
                Gestionar usuarios <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
            </router-link>
            <router-link
                v-else-if="esCoordinador"
                :to="{ name: 'reportes', query: { vista: 'nuevo' } }"
                class="inline-flex items-center justify-center gap-2 rounded-xl bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(20,83,45,0.22)] transition hover:bg-[#166534]"
            >
                Generar reporte <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
            </router-link>
            <router-link
                v-else
                :to="{ name: 'pases' }"
                class="inline-flex items-center justify-center gap-2 rounded-xl bg-[#14532d] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(20,83,45,0.22)] transition hover:bg-[#166534]"
            >
                Registrar retardo <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
            </router-link>
        </header>

        <div v-if="hayErrores" role="alert" aria-live="polite" class="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#fbd5d2] px-4 py-3 text-sm font-semibold text-[#8a1c14]">
            <span>{{ primerError }}</span>
            <button type="button" class="rounded-lg border border-[#8a1c14] px-3 py-1 hover:bg-white/60" @click="cargarDatos">Reintentar</button>
        </div>

        <!-- Indicadores superiores: el primero destacado en verde -->
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <article
                v-for="(stat, index) in tarjetasActuales"
                :key="stat.titulo"
                class="relative overflow-hidden rounded-2xl border p-5 shadow-sm"
                :class="index === 0
                    ? 'border-transparent bg-[#14532d] text-white shadow-[0_10px_24px_rgba(20,83,45,0.22)]'
                    : 'border-[#e5e7eb] bg-white'"
            >
                <div class="flex items-start justify-between gap-3">
                    <p
                        class="text-xs font-semibold uppercase tracking-wider"
                        :class="index === 0 ? 'text-[#bbf7d0]' : 'text-[#6b7280]'"
                    >{{ stat.titulo }}</p>
                    <component
                        :is="stat.icono"
                        class="h-5 w-5 shrink-0"
                        :class="index === 0 ? 'text-[#86efac]' : 'text-[#16a34a]'"
                        aria-hidden="true"
                    />
                </div>
                <p
                    class="mt-3 text-3xl font-extrabold tracking-tight"
                    :class="index === 0 ? 'text-white' : 'text-[#111827]'"
                >{{ valorStat(stat.valor) }}</p>
                <p
                    class="mt-1 text-xs"
                    :class="index === 0 ? 'text-[#bbf7d0]' : 'text-[#9ca3af]'"
                >{{ stat.nota }}</p>
                <div
                    v-if="index === 0"
                    class="pointer-events-none absolute -right-8 -top-10 h-32 w-32 rounded-full bg-white/5"
                    aria-hidden="true"
                ></div>
            </article>
        </div>

        <!-- Zona principal: tarjeta ancha + tarjeta lateral -->
        <div class="grid grid-cols-1 gap-6 xl:grid-cols-3">

            <!-- ─────── ADMIN: resumen institucional ─────── -->
            <section v-if="esAdmin" class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm xl:col-span-2">
                <div class="mb-5 flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-bold text-[#14532d]">Resumen institucional</h2>
                        <p class="text-xs text-[#6b7280]">Registros activos del período lectivo en curso</p>
                    </div>
                    <span class="rounded-full bg-[#dcfce7] px-3 py-1 text-xs font-semibold text-[#15803d]">
                        {{ etiquetaPeriodo }}
                    </span>
                </div>
                <p v-if="cargando" class="py-16 text-center text-sm text-[#6b7280]">Cargando resumen…</p>
                <p v-else-if="errores.resumen" class="py-16 text-center text-sm text-[#8a1c14]">No se pudo cargar el resumen institucional.</p>
                <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <div
                        v-for="metrica in metricasInstitucionales"
                        :key="metrica.titulo"
                        class="rounded-xl border border-[#e5e7eb] bg-[#f8fafc] p-4"
                    >
                        <div class="flex items-center gap-2 text-[#16a34a]">
                            <component :is="metrica.icono" class="h-4 w-4" aria-hidden="true" />
                            <span class="text-xs font-semibold text-[#6b7280]">{{ metrica.titulo }}</span>
                        </div>
                        <p class="mt-2 text-2xl font-extrabold text-[#111827]">{{ metrica.valor }}</p>
                    </div>
                </div>
            </section>

            <!-- ─────── COORDINADOR: incidencias por categoría ─────── -->
            <section v-else-if="esCoordinador" class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm xl:col-span-2">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-bold text-[#14532d]">Incidencias por categoría</h2>
                        <p class="text-xs text-[#6b7280]">Distribución sobre {{ totalReportes }} reportes registrados</p>
                    </div>
                    <ChartBarIcon class="h-5 w-5 text-[#16a34a]" aria-hidden="true" />
                </div>
                <p v-if="cargando" class="py-16 text-center text-sm text-[#6b7280]">Cargando reportes…</p>
                <p v-else-if="errores.reportes" class="py-16 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!totalReportes" class="py-16 text-center text-sm text-[#6b7280]">
                    Todavía no hay incidencias registradas.
                    <router-link :to="{ name: 'reportes', query: { vista: 'nuevo' } }" class="font-semibold text-[#15803d] hover:underline">Generar reporte</router-link>
                </p>
                <template v-else>
                    <div class="flex h-48 items-end justify-around gap-4 rounded-xl border border-dashed border-[#e5e7eb] bg-[#f8fafc] p-5">
                        <div
                            v-for="(item, index) in reportesPorCategoria"
                            :key="item.clave"
                            class="flex h-full w-24 flex-col items-center justify-end gap-2"
                        >
                            <span class="text-sm font-bold text-[#111827]">{{ item.valor }}</span>
                            <div
                                class="w-full rounded-t-xl transition-all duration-500"
                                :class="index === 0 ? 'bg-[#16a34a]' : 'bg-[#86efac]'"
                                :style="{ height: Math.max(6, item.porcentaje) + '%' }"
                                :title="`${item.etiqueta}: ${item.valor} (${item.parte}% del total)`"
                            ></div>
                        </div>
                    </div>
                    <div class="mt-4 flex flex-wrap items-center justify-center gap-6">
                        <div v-for="(item, index) in reportesPorCategoria" :key="item.clave" class="flex items-center gap-2">
                            <span class="h-2.5 w-2.5 rounded-full" :class="index === 0 ? 'bg-[#16a34a]' : 'bg-[#86efac]'"></span>
                            <span class="text-xs font-semibold text-[#6b7280]">{{ item.etiqueta }} · {{ item.parte }}%</span>
                        </div>
                    </div>
                </template>
            </section>

            <!-- ─────── SECRETARÍA: retardos por día ─────── -->
            <section v-else class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm xl:col-span-2">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-bold text-[#14532d]">Retardos por día</h2>
                        <p class="text-xs text-[#6b7280]">Entradas registradas de lunes a hoy</p>
                    </div>
                    <ClockIcon class="h-5 w-5 text-[#16a34a]" aria-hidden="true" />
                </div>
                <p v-if="cargando" class="py-16 text-center text-sm text-[#6b7280]">Cargando gráfica…</p>
                <p v-else-if="errores.pases" class="py-16 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!hayRetardosSemana" class="py-16 text-center text-sm text-[#6b7280]">Sin retardos registrados esta semana.</p>
                <template v-else>
                    <div class="flex h-48 items-end justify-around gap-3 rounded-xl border border-dashed border-[#e5e7eb] bg-[#f8fafc] p-5">
                        <div
                            v-for="item in retardosPorDia"
                            :key="item.dia"
                            class="flex h-full w-16 flex-col items-center justify-end gap-2"
                        >
                            <span class="text-sm font-bold text-[#111827]">{{ item.cantidad }}</span>
                            <div
                                class="w-full rounded-t-xl transition-all duration-500"
                                :class="item.cantidad ? 'bg-[#16a34a] hover:bg-[#15803d]' : 'bg-[#dcfce7]'"
                                :style="{ height: Math.max(5, item.porcentaje) + '%' }"
                                :title="`${item.dia}: ${item.cantidad} retardos`"
                            ></div>
                            <span class="text-xs font-semibold text-[#6b7280]">{{ item.dia }}</span>
                        </div>
                    </div>
                </template>
            </section>

            <!-- ─────── ADMIN: movimientos recientes ─────── -->
            <section v-if="esAdmin" class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="text-lg font-bold text-[#14532d]">Movimientos recientes</h2>
                    <router-link :to="{ name: 'auditorias' }" class="inline-flex items-center gap-1 text-xs font-bold text-[#15803d] hover:underline">
                        Ver auditoría <ArrowRightIcon class="h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando movimientos…</p>
                <p v-else-if="errores.administracion" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!auditorias.length" class="py-10 text-center text-sm text-[#6b7280]">Todavía no hay movimientos registrados.</p>
                <div v-else class="space-y-4">
                    <div v-for="aud in auditorias" :key="aud.id" class="flex items-start gap-3 border-b border-[#f3f4f6] pb-3 last:border-0 last:pb-0">
                        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#dcfce7] text-xs font-bold text-[#14532d]">
                            {{ (aud.usuario || '—').charAt(0).toUpperCase() }}
                        </div>
                        <div class="min-w-0 flex-1">
                            <div class="flex items-center justify-between gap-2">
                                <p class="truncate text-sm font-semibold text-[#111827]">{{ aud.usuario || '—' }}</p>
                                <span class="shrink-0 text-[11px] font-semibold text-[#9ca3af]">{{ horaDe(aud.fechaCreacion) }}</span>
                            </div>
                            <p class="text-xs font-medium text-[#15803d]">{{ [aud.accion, aud.modulo].filter(Boolean).join(' · ') || '—' }}</p>
                            <p v-if="aud.descripcion" class="mt-0.5 text-xs text-[#6b7280]">{{ aud.descripcion }}</p>
                        </div>
                    </div>
                </div>
            </section>

            <!-- ─────── COORDINADOR: reportes recientes (única lista) ─────── -->
            <section v-else-if="esCoordinador" class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="text-lg font-bold text-[#14532d]">Reportes recientes</h2>
                    <router-link :to="{ name: 'reportes' }" class="inline-flex items-center gap-1 text-xs font-bold text-[#15803d] hover:underline">
                        Ver todos <ArrowRightIcon class="h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando reportes…</p>
                <p v-else-if="errores.reportes" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!reportes.length" class="py-10 text-center text-sm text-[#6b7280]">Todavía no hay reportes registrados.</p>
                <div v-else class="space-y-3">
                    <div v-for="item in reportes.slice(0, 5)" :key="item.id" class="flex items-center gap-3 rounded-xl border border-[#f3f4f6] bg-[#f8fafc] p-3">
                        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white text-xs font-bold text-[#14532d] ring-1 ring-[#e5e7eb]">
                            {{ (item.estudiante || '—').charAt(0).toUpperCase() }}
                        </div>
                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-semibold text-[#111827]">{{ item.estudiante || '—' }}</p>
                            <p class="text-xs text-[#6b7280]">#{{ item.id }} · {{ categoriaLabel(item.categoria) }} · {{ nivelLabel(item.nivel) }}</p>
                        </div>
                        <span class="shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold" :class="obtenerClaseGravedad(item.gravedad)">
                            {{ item.gravedad || '—' }}
                        </span>
                    </div>
                </div>
            </section>

            <!-- ─────── SECRETARÍA: estudiantes en alerta ─────── -->
            <section v-else class="rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="text-lg font-bold text-[#14532d]">Estudiantes en alerta</h2>
                    <ExclamationTriangleIcon class="h-5 w-5 text-[#16a34a]" aria-hidden="true" />
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando estudiantes…</p>
                <p v-else-if="errores.pases" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!alertaEstudiantes.length" class="py-10 text-center text-sm text-[#6b7280]">Sin estudiantes en alerta este mes.</p>
                <div v-else class="space-y-4">
                    <div v-for="alerta in alertaEstudiantes.slice(0, 5)" :key="alerta.id" class="flex items-center justify-between gap-3 border-b border-[#f3f4f6] pb-3 last:border-0 last:pb-0">
                        <div class="flex items-center gap-3">
                            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#dcfce7] text-xs font-bold text-[#14532d]">
                                {{ (alerta.estudiante || '—').charAt(0).toUpperCase() }}
                            </div>
                            <div class="min-w-0">
                                <p class="truncate text-sm font-semibold text-[#111827]">{{ alerta.estudiante }}</p>
                                <p class="text-xs text-[#6b7280]">{{ nivelLabel(alerta.nivel) }}</p>
                            </div>
                        </div>
                        <span class="shrink-0 rounded-full px-2.5 py-1 text-xs font-bold" :class="alerta.cantidad >= 3 ? 'bg-red-100 text-red-700' : 'bg-amber-100 text-amber-700'">
                            {{ alerta.cantidad }} de 3
                        </span>
                    </div>
                </div>
            </section>
        </div>

        <!-- Fila inferior: información complementaria, sin repetir el sidebar -->
        <div class="flex flex-col gap-6 lg:flex-row">

            <!-- ADMIN: comunidad por nivel -->
            <section v-if="esAdmin" class="min-w-0 flex-1 rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-bold text-[#14532d]">Comunidad por nivel</h2>
                        <p class="text-xs text-[#6b7280]">Estudiantes y secciones del período activo</p>
                    </div>
                    <AcademicCapIcon class="h-5 w-5 text-[#16a34a]" aria-hidden="true" />
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando niveles…</p>
                <p v-else-if="errores.resumen" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <div v-else class="grid gap-4 sm:grid-cols-2">
                    <div v-for="nivel in nivelesComunidad" :key="nivel.etiqueta" class="rounded-xl bg-[#f8fafc] p-4">
                        <div class="flex items-center justify-between">
                            <p class="text-sm font-bold text-[#111827]">{{ nivel.etiqueta }}</p>
                            <span class="text-xs font-semibold text-[#15803d]">{{ nivel.estudiantes }} estudiantes</span>
                        </div>
                        <div class="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-[#dcfce7]">
                            <div class="h-full rounded-full bg-[#16a34a] transition-all duration-500" :style="{ width: nivel.porcentaje + '%' }"></div>
                        </div>
                        <p class="mt-2 text-xs text-[#6b7280]">{{ nivel.secciones }} secciones activas</p>
                    </div>
                </div>
            </section>

            <!-- COORDINADOR: distribución por gravedad -->
            <section v-if="esCoordinador" class="min-w-0 flex-1 rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <h2 class="text-lg font-bold text-[#14532d]">Distribución por gravedad</h2>
                <p class="text-xs text-[#6b7280]">Proporción sobre el total de incidencias</p>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando…</p>
                <p v-else-if="errores.reportes" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!totalReportes" class="py-10 text-center text-sm text-[#6b7280]">Sin incidencias registradas.</p>
                <template v-else>
                    <div
                        class="relative mx-auto mt-4 h-36 w-36 rounded-full"
                        :style="{ background: `conic-gradient(#dc2626 0 ${gravePorcentaje}%, #16a34a ${gravePorcentaje}% 100%)` }"
                    >
                        <div class="absolute inset-[14px] flex flex-col items-center justify-center rounded-full bg-white">
                            <span class="text-2xl font-extrabold text-[#14532d]">{{ gravePorcentaje }}%</span>
                            <span class="text-[10px] font-semibold uppercase tracking-wide text-[#6b7280]">Graves</span>
                        </div>
                    </div>
                    <div class="mt-4 flex justify-center gap-6">
                        <div class="text-center">
                            <p class="text-sm font-bold text-[#15803d]">{{ totalLeves }}</p>
                            <p class="text-xs text-[#6b7280]">Leves · {{ levePorcentaje }}%</p>
                        </div>
                        <div class="text-center">
                            <p class="text-sm font-bold text-red-600">{{ totalGraves }}</p>
                            <p class="text-xs text-[#6b7280]">Graves · {{ gravePorcentaje }}%</p>
                        </div>
                    </div>
                </template>
            </section>

            <!-- COORDINADOR: ficha del período (dato no mostrado en los KPIs) -->
            <section v-if="esCoordinador" class="min-w-0 flex-1 rounded-2xl bg-[#14532d] p-6 text-white shadow-[0_10px_24px_rgba(20,83,45,0.22)]">
                <div class="flex items-start justify-between gap-3">
                    <h2 class="text-lg font-bold">Último registro</h2>
                    <DocumentTextIcon class="h-5 w-5 text-[#86efac]" aria-hidden="true" />
                </div>
                <template v-if="cargando">
                    <p class="mt-6 text-sm text-[#bbf7d0]">Cargando…</p>
                </template>
                <template v-else-if="ultimoReporte">
                    <p class="mt-6 text-3xl font-extrabold">{{ ultimoReporte.periodoLectivo || '—' }}</p>
                    <p class="text-xs text-[#bbf7d0]">Período lectivo del reporte #{{ ultimoReporte.id }}</p>
                    <div class="mt-5 space-y-2 border-t border-white/15 pt-4 text-sm">
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Área</span><span class="font-semibold">{{ especialidadUsuario || '—' }}</span></p>
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Fecha</span><span class="font-semibold">{{ fechaCorta(ultimoReporte.fechaISO) }}</span></p>
                        <p class="flex items-center justify-between gap-3"><span class="text-[#bbf7d0]">Gravedad</span><span class="font-semibold">{{ ultimoReporte.gravedad || '—' }}</span></p>
                    </div>
                </template>
                <p v-else class="mt-6 text-sm text-[#bbf7d0]">Aún no hay reportes registrados.</p>
            </section>

            <!-- COORDINADOR ACADÉMICO: comunidad educativa de su nivel -->
            <section v-if="esAcademico" class="min-w-0 flex-1 rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg font-bold text-[#14532d]">Comunidad educativa</h2>
                        <p class="text-xs text-[#6b7280]">{{ nivelUsuario }} · {{ etiquetaPeriodo }}</p>
                    </div>
                    <BuildingOffice2Icon class="h-5 w-5 text-[#16a34a]" aria-hidden="true" />
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando…</p>
                <p v-else-if="errores.resumen" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <div v-else class="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <div v-for="metrica in comunidadAcademica" :key="metrica.titulo" class="rounded-xl bg-[#f8fafc] p-3">
                        <p class="text-[11px] font-semibold uppercase tracking-wide text-[#6b7280]">{{ metrica.titulo }}</p>
                        <p class="mt-1 text-xl font-extrabold text-[#111827]">{{ metrica.valor }}</p>
                    </div>
                </div>
            </section>

            <!-- SECRETARÍA: últimos retardos de hoy -->
            <section v-if="esSecretaria" class="min-w-0 flex-1 rounded-2xl border border-[#e5e7eb] bg-white p-6 shadow-sm">
                <div class="mb-5 flex items-center justify-between gap-3">
                    <h2 class="text-lg font-bold text-[#14532d]">Últimos retardos de hoy</h2>
                    <router-link :to="{ name: 'pases' }" class="inline-flex items-center gap-1 text-xs font-bold text-[#15803d] hover:underline">
                        Ver todos <ArrowRightIcon class="h-3 w-3" aria-hidden="true" />
                    </router-link>
                </div>
                <p v-if="cargando" class="py-10 text-center text-sm text-[#6b7280]">Cargando retardos…</p>
                <p v-else-if="errores.pases" class="py-10 text-center text-sm text-[#8a1c14]">No se pudo cargar esta sección.</p>
                <p v-else-if="!retardosHoy.length" class="py-10 text-center text-sm text-[#6b7280]">No hay retardos registrados hoy.</p>
                <div v-else class="space-y-3">
                    <div v-for="item in retardosHoy.slice(0, 5)" :key="item.id" class="flex items-center gap-3 rounded-xl bg-[#f8fafc] p-3">
                        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#dcfce7] text-xs font-bold text-[#14532d]">
                            {{ (item.estudiante || '—').charAt(0).toUpperCase() }}
                        </span>
                        <div class="min-w-0 flex-1">
                            <p class="truncate text-sm font-semibold text-[#111827]">{{ item.estudiante || '—' }}</p>
                            <p class="text-xs text-[#6b7280]">{{ nivelLabel(item.nivel) }}</p>
                        </div>
                        <span class="shrink-0 text-xs font-bold text-[#15803d]">{{ item.hora || '—' }}</span>
                    </div>
                </div>
            </section>

            <!-- SECRETARÍA: pases del mes -->
            <section v-if="esSecretaria" class="min-w-0 flex-1 rounded-2xl bg-[#14532d] p-6 text-white shadow-[0_10px_24px_rgba(20,83,45,0.22)]">
                <div class="flex items-start justify-between gap-3">
                    <h2 class="text-lg font-bold">Pases del mes</h2>
                    <ClipboardDocumentListIcon class="h-5 w-5 text-[#86efac]" aria-hidden="true" />
                </div>
                <template v-if="cargando">
                    <p class="mt-6 text-sm text-[#bbf7d0]">Cargando…</p>
                </template>
                <template v-else>
                    <p class="mt-6 text-3xl font-extrabold">{{ totalPasesMes }}</p>
                    <p class="text-xs text-[#bbf7d0]">Entradas y salidas registradas</p>
                    <div class="mt-4 flex h-2.5 w-full overflow-hidden rounded-full bg-white/20">
                        <div class="h-full bg-[#86efac] transition-all duration-500" :style="{ width: entradasPorcentaje + '%' }"></div>
                    </div>
                    <div class="mt-3 flex justify-between text-sm">
                        <span>Entradas <strong class="ml-1">{{ entradasMes.length }}</strong></span>
                        <span>Salidas <strong class="ml-1">{{ salidasMes }}</strong></span>
                    </div>
                </template>
            </section>
        </div>

    </div>
</template>
