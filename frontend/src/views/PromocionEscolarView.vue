<template>
  <main
    class="prom-planilla relative -m-6 min-h-[calc(100%+3rem)] bg-canvas px-6 py-6 font-ui text-ink selection:bg-accent-soft selection:text-ink md:-m-8 md:min-h-[calc(100%+4rem)] md:px-8 md:py-8"
  >
    <div class="mx-auto w-full max-w-[1320px]">
      <header>
        <p class="text-[12px] font-semibold uppercase tracking-[0.1em] text-ink-muted">
          Gestión Académica
        </p>
        <h1 class="mt-1 text-2xl font-semibold leading-tight tracking-[-0.01em] text-ink">
          Promoción escolar y cierre de año
        </h1>
        <p class="mt-1.5 max-w-[80ch] text-[14px] leading-5 text-ink-soft">
          Cada nivel se cierra por separado. Antes de confirmar podrás revisar los conteos y marcar
          estudiantes repitientes por grado. Esta operación no se puede deshacer.
        </p>
        <p class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-muted">
          <span>
            Nivel de la sesión:
            <span class="font-medium text-ink-soft">
              {{ etiquetaNivel(nivelActual) || 'Todos los niveles' }}
            </span>
          </span>
          <span class="text-line" aria-hidden="true">·</span>
          <span>
            <span class="font-data tabular-nums text-ink-soft">{{ nivelesVisibles.length }}</span>
            {{ nivelesVisibles.length === 1 ? 'nivel disponible' : 'niveles disponibles' }}
          </span>
        </p>
      </header>

      <div
        v-if="error"
        role="alert"
        class="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] text-error"
      >
        <p><span class="font-semibold">Error de carga.</span> {{ error }}</p>
        <button type="button" class="shrink-0 text-[13px] font-semibold underline underline-offset-2" @click="cargarPeriodos">
          Reintentar
        </button>
      </div>

      <p
        v-if="aviso"
        role="status"
        class="mt-5 rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-4 py-3 text-[14px] font-medium text-warn"
      >
        {{ aviso }}
      </p>

      <section
        v-if="resultado"
        role="status"
        aria-live="polite"
        class="mt-5 rounded-ctl border border-line border-l-[3px] border-l-ok bg-surface p-5"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ok">Operación completada</p>
            <h2 class="mt-0.5 text-[16px] font-semibold text-ink">
              Cierre de {{ etiquetaNivelCierre(resultado.nivel) }} completado
            </h2>
            <p class="mt-0.5 font-data text-[13px] tabular-nums text-ink-soft">
              Período {{ etiquetaPeriodo(resultado.periodoCerrado) }} → {{ etiquetaPeriodo(resultado.periodoActivado) }}
            </p>
          </div>
          <button
            type="button"
            class="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-tag border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink"
            :class="focoAnillo"
            aria-label="Cerrar resumen del cierre"
            @click="resultado = null"
          >
            <XMarkIcon class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <ul class="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">{{ resultado.promovidos }}</span>
            estudiantes promovidos
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">{{ resultado.egresados }}</span>
            egresados
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">{{ resultado.retenidos }}</span>
            repitientes retenidos
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">{{ resultado.secciones }}</span>
            secciones creadas
          </li>
          <li class="rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-2.5 text-[13px] text-ink-soft">
            <span class="font-data text-[15px] font-semibold tabular-nums text-ink">{{ resultado.asignaturas }}</span>
            asignaturas creadas
          </li>
        </ul>

        <p v-if="resultado.nivel === 'ESCUELA'" class="mt-3 rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-3.5 py-2.5 text-[13px] leading-5 text-warn">
          Los egresados de 6.º Grado se eliminaron del sistema. Si continúan a Liceo, regístralos de nuevo en Gestión Académica.
        </p>
        <p v-else class="mt-3 text-[13px] leading-5 text-ink-soft">
          Los estudiantes de 5.º Año quedaron marcados como egresados.
        </p>

        <ul
          v-if="resultado.advertencias.length"
          class="mt-3 list-disc space-y-1 rounded-r-tag border-l-[3px] border-warn bg-warn-soft py-2.5 pl-8 pr-4 text-[13px] text-warn"
        >
          <li v-for="(advertencia, indice) in resultado.advertencias" :key="indice">
            {{ advertencia }}
          </li>
        </ul>
      </section>

      <div class="mt-5 grid gap-5 md:grid-cols-2">
        <section
          v-for="opcion in nivelesVisibles"
          :key="opcion.valor"
          class="flex flex-col rounded-ctl border border-line bg-surface p-5 md:p-6"
        >
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <h2 class="text-[16px] font-semibold text-ink">{{ opcion.etiqueta }}</h2>
              <p class="mt-1 text-[14px] leading-5 text-ink-soft">{{ opcion.descripcion }}</p>
            </div>

            <span
              v-if="nivelCerrado(opcion.valor)"
              class="inline-flex shrink-0 items-center gap-1.5 rounded-tag border border-line bg-surface-inset px-2 py-0.5 text-[12px] font-medium text-ink-soft"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-ink-muted" aria-hidden="true"></span>
              Cerrado
            </span>
            <span
              v-else
              class="inline-flex shrink-0 items-center gap-1.5 rounded-tag border border-ok/30 bg-ok-soft px-2 py-0.5 text-[12px] font-medium text-ok"
            >
              <span class="h-1.5 w-1.5 rounded-full bg-ok" aria-hidden="true"></span>
              En curso
            </span>
          </div>

          <div class="mt-5 grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-3 rounded-ctl border border-line-soft bg-surface-inset px-4 py-3.5">
            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">Período que cierra</p>
              <p class="mt-1 flex min-h-[28px] items-center font-data text-[20px] font-semibold leading-tight tabular-nums text-ink sm:text-[22px]">
                <span v-if="cargando" class="inline-block h-5 w-28 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none" aria-label="Cargando período"></span>
                <template v-else>{{ etiquetaPeriodo(anioCierre(opcion.valor)) }}</template>
              </p>
            </div>
            <div class="flex items-center justify-center text-ink-muted" aria-hidden="true">
              <ArrowRightIcon class="h-5 w-5" />
            </div>
            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">Nuevo período</p>
              <p class="mt-1 flex min-h-[28px] items-center font-data text-[20px] font-semibold leading-tight tabular-nums text-accent sm:text-[22px]">
                <span v-if="cargando" class="inline-block h-5 w-28 animate-pulse rounded-tag bg-line-soft motion-reduce:animate-none" aria-hidden="true"></span>
                <template v-else>{{ etiquetaPeriodo(anioSiguiente(opcion.valor)) }}</template>
              </p>
            </div>
          </div>

          <p
            v-if="cierreReciente[opcion.valor]"
            class="mt-3.5 rounded-r-tag border-l-[3px] border-ok bg-ok-soft px-3.5 py-2.5 text-[13px] leading-5 text-ok"
          >
            {{
              cierreReciente[opcion.valor].origen === 'externo'
                ? 'El período ya estaba cerrado; se actualizó el estado:'
                : 'Cierre realizado en este navegador:'
            }}
            <span class="font-data font-semibold tabular-nums">
              {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoCerrado) }} →
              {{ etiquetaPeriodo(cierreReciente[opcion.valor].periodoActivado) }}
            </span>.
            El botón queda bloqueado para evitar un doble cierre.
          </p>

          <p
            v-else-if="!cargando && !periodos[opcion.valor]?.anio"
            class="mt-3.5 text-[13px] leading-5 text-ink-muted"
          >
            No hay un período lectivo activo configurado para {{ etiquetaNivelCierre(opcion.valor).toLowerCase() }}.
          </p>

          <p v-if="!esAdministrador && nivelActual !== opcion.valor" class="mt-3 text-[13px] text-ink-muted">
            Solo el coordinador de {{ etiquetaNivelCierre(opcion.valor) }} puede cerrar este nivel.
          </p>

          <div class="mt-auto pt-5">
            <button
              type="button"
              :class="[btnP, 'w-full']"
              :disabled="!puedeCerrar(opcion.valor)"
              @click="abrirCierre(opcion.valor)"
            >
              {{
                cerrando[opcion.valor]
                  ? 'Cerrando…'
                  : cierreReciente[opcion.valor]
                    ? 'Cierre completado'
                    : 'Revisar y cerrar año'
              }}
            </button>
          </div>
        </section>
      </div>

      <div class="mt-5 flex items-start gap-2.5 rounded-ctl border border-line bg-surface px-4 py-3 text-[13px] leading-5 text-ink-soft">
        <InformationCircleIcon class="mt-0.5 h-[18px] w-[18px] shrink-0 text-ink-muted" aria-hidden="true" />
        <p>
          Antes de cerrar, descarga la nómina/listado del grado terminal desde Gestión Académica.
          El cierre no genera PDFs automáticamente.
        </p>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="modal.abierto"
        class="fixed inset-0 z-50 grid place-items-center bg-ink/50 p-4 font-ui"
        @click.self="cerrarModal"
        @keydown.esc="cerrarModal"
      >
        <div
          ref="modalRef"
          role="dialog"
          aria-modal="true"
          aria-labelledby="prom-modal-titulo"
          tabindex="-1"
          class="flex max-h-[calc(100dvh-2rem)] w-full max-w-[760px] flex-col overflow-hidden rounded-modal border border-line bg-surface text-ink shadow-[0_8px_24px_rgba(27,42,47,0.18)] focus:outline-none"
        >
          <header class="flex items-start justify-between gap-4 border-b border-line bg-surface px-6 py-4">
            <div class="min-w-0">
              <p class="text-[11px] font-semibold uppercase tracking-[0.04em] text-error">Cierre definitivo</p>
              <h2 id="prom-modal-titulo" class="mt-0.5 text-[18px] font-semibold text-ink">
                Cerrar {{ etiquetaNivelCierre(modal.nivel) }}
              </h2>
              <p class="mt-1.5 text-[14px] leading-5 text-ink-soft">
                Período <span class="font-data font-semibold tabular-nums text-ink">{{ etiquetaPeriodo(anioCierre(modal.nivel)) }}</span>
                → <span class="font-data font-semibold tabular-nums text-ink">{{ etiquetaPeriodo(anioSiguiente(modal.nivel)) }}</span>.
                Revisa los conteos, marca repitientes si aplica y confirma.
              </p>
            </div>
            <button
              type="button"
              aria-label="Cerrar ventana"
              :disabled="cerrando[modal.nivel]"
              class="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-ctl border border-line-field bg-surface text-ink-soft transition-colors hover:bg-surface-inset hover:text-ink disabled:opacity-50"
              :class="focoAnillo"
              @click="cerrarModal"
            >
              <XMarkIcon class="h-4 w-4" aria-hidden="true" />
            </button>
          </header>

          <div class="flex-1 overflow-y-auto overscroll-contain px-6 py-5 space-y-5">
            <div v-if="resumen.error" role="alert" class="flex flex-wrap items-center justify-between gap-2 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error">
              <span>{{ resumen.error }}</span>
              <button type="button" class="text-[13px] font-semibold underline underline-offset-2" @click="cargarResumen(modal.nivel)">Reintentar</button>
            </div>

            <section>
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p class="text-[15px] font-semibold text-ink">Revisión antes de cerrar</p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">Estudiantes activos del período actual, por grado.</p>
                </div>
                <span class="inline-flex items-center rounded-tag border border-line bg-surface-inset px-2.5 py-0.5 font-data text-[12px] font-medium tabular-nums text-ink-soft">
                  {{ resumen.cargando ? 'Cargando…' : `${resumen.totalEstudiantes} estudiantes` }}
                </span>
              </div>

              <div class="mt-3 overflow-x-auto rounded-ctl border border-line bg-surface">
                <table class="min-w-full border-collapse text-left text-[13px]">
                  <thead class="bg-surface-inset text-[11px] font-semibold uppercase tracking-[0.04em] text-ink-muted">
                    <tr>
                      <th class="px-3 py-2.5">Grado</th>
                      <th class="px-3 py-2.5 text-right">Estudiantes</th>
                      <th class="px-3 py-2.5">Al cerrar</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-line-soft">
                    <tr v-if="resumen.cargando">
                      <td colspan="3" class="px-3 py-6 text-center text-ink-muted">Cargando resumen…</td>
                    </tr>
                    <tr v-else-if="!resumen.grados.length">
                      <td colspan="3" class="px-3 py-6 text-center text-ink-muted">No hay grados para este nivel.</td>
                    </tr>
                    <tr v-for="grado in resumen.grados" :key="grado.id">
                      <td class="px-3 py-2.5 font-medium text-ink">{{ grado.nombre }}</td>
                      <td class="px-3 py-2.5 text-right font-data tabular-nums text-ink-soft">{{ grado.estudiantes }}</td>
                      <td class="px-3 py-2.5 text-ink-soft">
                        <span v-if="grado.numero === resumen.gradoTerminalNumero">
                          {{ modal.nivel === 'ESCUELA' ? 'Egresan y se eliminan' : 'Egresan' }}
                        </span>
                        <span v-else>Promueven al siguiente grado</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <p class="mt-3 rounded-r-tag border-l-[3px] border-warn bg-warn-soft px-3.5 py-2.5 text-[13px] leading-5 text-warn">
                <template v-if="modal.nivel === 'ESCUELA'">
                  Los estudiantes de {{ resumen.gradoTerminalNombre || '6.º Grado' }} serán eliminados del sistema.
                  Si alguno continúa a Liceo, deberás registrarlo de nuevo. Descarga la nómina antes de confirmar.
                </template>
                <template v-else>
                  Los estudiantes de {{ resumen.gradoTerminalNombre || '5.º Año' }} quedarán como egresados.
                  Descarga la nómina antes de confirmar si la necesitas.
                </template>
              </p>
            </section>

            <section class="border-t border-line-soft pt-4">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p class="text-[15px] font-semibold text-ink">Repitientes (opcional)</p>
                  <p class="mt-0.5 text-[12px] text-ink-muted">Elige un grado y marca solo los estudiantes que repiten.</p>
                </div>
                <span class="inline-flex items-center rounded-tag border border-line bg-surface-inset px-2.5 py-0.5 font-data text-[12px] font-medium tabular-nums text-ink-soft">
                  {{ totalRetenidos }} {{ totalRetenidos === 1 ? 'seleccionado' : 'seleccionados' }}
                </span>
              </div>

              <div class="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <label for="rep-grado" :class="lbl">Grado</label>
                  <div class="relative mt-1.5">
                    <select id="rep-grado" v-model="gradoRepitienteId" class="appearance-none pr-9" :class="inp" @change="cargarEstudiantesGrado">
                      <option value="">Selecciona un grado</option>
                      <option v-for="grado in resumen.grados" :key="grado.id" :value="String(grado.id)">
                        {{ grado.nombre }} ({{ grado.estudiantes }})
                      </option>
                    </select>
                    <ChevronDownIcon class="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                  </div>
                </div>
                <div>
                  <label for="rep-buscar" :class="lbl">Buscar en el grado</label>
                  <div class="relative mt-1.5">
                    <MagnifyingGlassIcon class="pointer-events-none absolute left-3 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-ink-muted" aria-hidden="true" />
                    <input
                      id="rep-buscar"
                      v-model="filtroEstudiante"
                      type="search"
                      autocomplete="off"
                      spellcheck="false"
                      placeholder="Nombre, cédula o sección"
                      class="pl-9 pr-10 [&::-webkit-search-cancel-button]:appearance-none"
                      :class="inp"
                      :disabled="!gradoRepitienteId"
                    />
                    <button
                      v-if="filtroEstudiante"
                      type="button"
                      class="absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-tag text-ink-muted transition-colors hover:bg-surface-inset hover:text-ink"
                      :class="focoAnillo"
                      aria-label="Limpiar búsqueda"
                      @click="filtroEstudiante = ''"
                    >
                      <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              </div>

              <div v-if="estudiantesGrado.error" role="alert" class="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error">
                <span>{{ estudiantesGrado.error }}</span>
                <button type="button" class="text-[13px] font-semibold underline underline-offset-2" @click="cargarEstudiantesGrado">Reintentar</button>
              </div>

              <div v-else class="mt-3 rounded-ctl border border-line bg-surface">
                <p v-if="!gradoRepitienteId" class="px-4 py-6 text-center text-[14px] text-ink-muted">
                  Selecciona un grado para cargar sus estudiantes.
                </p>
                <p v-else-if="estudiantesGrado.cargando" class="px-4 py-6 text-center text-[14px] text-ink-muted">
                  Cargando estudiantes…
                </p>
                <p v-else-if="!estudiantesFiltrados.length" class="px-4 py-6 text-center text-[14px] text-ink-muted">
                  {{ filtroEstudiante ? 'Ningún estudiante coincide con la búsqueda.' : 'No hay estudiantes activos en este grado.' }}
                </p>
                <div v-else class="max-h-60 divide-y divide-line-soft overflow-y-auto overscroll-contain">
                  <label
                    v-for="estudiante in estudiantesFiltrados"
                    :key="estudiante.id"
                    class="flex cursor-pointer items-center gap-3 px-3.5 py-2.5 transition-colors hover:bg-surface-inset"
                  >
                    <input
                      type="checkbox"
                      :checked="retenidosSet.has(estudiante.id)"
                      class="h-4 w-4 shrink-0 rounded-tag border-line-field accent-accent focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus"
                      @change="alternarRetenido(estudiante.id, $event.target.checked)"
                    />
                    <span class="min-w-0 flex-1">
                      <span class="block truncate text-[14px] font-medium text-ink" :title="nombreCompleto(estudiante)">
                        {{ nombreCompleto(estudiante) }}
                      </span>
                      <span class="block truncate font-data text-[12px] tabular-nums text-ink-muted">
                        {{ estudiante.cedula ? `V-${estudiante.cedula}` : '—' }} · Sección {{ estudiante.seccionLetra || '—' }}
                      </span>
                    </span>
                  </label>
                </div>
              </div>

              <div v-if="retenidosDetalle.length" class="mt-3 rounded-ctl border border-line-soft bg-surface-inset px-3.5 py-3">
                <div class="flex items-center justify-between gap-2">
                  <p class="text-[13px] font-medium text-ink">Repitientes seleccionados</p>
                  <button type="button" class="text-[12px] font-semibold text-accent underline-offset-2 hover:underline" :class="focoAnillo" @click="limpiarRetenidos">Limpiar</button>
                </div>
                <ul class="mt-2 flex flex-wrap gap-1.5">
                  <li
                    v-for="r in retenidosDetalle"
                    :key="r.id"
                    class="inline-flex items-center gap-1.5 rounded-tag border border-line bg-surface px-2 py-1 text-[12px] text-ink-soft"
                  >
                    <span class="max-w-[240px] truncate">{{ r.nombre }}</span>
                    <button type="button" class="text-ink-muted hover:text-ink" :aria-label="`Quitar ${r.nombre}`" @click="quitarRetenido(r.id)">×</button>
                  </li>
                </ul>
              </div>

              <p class="mt-3 text-[12px] leading-5 text-ink-muted">
                Los marcados repetirán el mismo grado en el nuevo período. Se conservará la sección si existe; si no, se asignará una disponible.
                Los no marcados del grado terminal seguirán la regla de egreso.
              </p>
            </section>
          </div>

          <footer class="border-t border-line bg-surface-inset px-6 py-4">
            <label for="prom-confirmar-anio" :class="lbl">
              Para confirmar, escribe el año
              <span class="font-data font-semibold tabular-nums text-ink">{{ anioCierre(modal.nivel) }}</span>
            </label>
            <input
              id="prom-confirmar-anio"
              v-model="textoConfirmacion"
              type="text"
              inputmode="numeric"
              autocomplete="off"
              :placeholder="String(anioCierre(modal.nivel) || '')"
              class="mt-1.5 font-data tabular-nums"
              :class="inp"
              @keydown.enter.prevent="confirmarCierre"
            />

            <p v-if="errorCierre" role="alert" class="mt-3 rounded-r-tag border-l-[3px] border-error bg-error-soft px-4 py-3 text-[14px] font-medium text-error">
              {{ errorCierre }}
            </p>

            <div class="mt-4 flex flex-wrap justify-end gap-3">
              <button type="button" :class="btnS" :disabled="cerrando[modal.nivel]" @click="cerrarModal">Cancelar</button>
              <button
                type="button"
                class="inline-flex h-10 items-center justify-center rounded-ctl bg-error px-4 text-[15px] font-medium text-surface transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                :class="focoAnillo"
                :disabled="!puedeConfirmar"
                @click="confirmarCierre"
              >
                {{ cerrando[modal.nivel] ? 'Cerrando…' : 'Confirmar cierre' }}
              </button>
            </div>
          </footer>
        </div>
      </div>
    </Teleport>
  </main>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import {
  ArrowRightIcon,
  ChevronDownIcon,
  InformationCircleIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline'
import { esAdministrador, etiquetaNivel, nivelActual } from '@/services/auth'
import {
  NIVELES_CIERRE,
  cerrarAnio,
  etiquetaNivelCierre,
  etiquetaPeriodo,
  periodoActivo,
  resumenPromocion,
} from '@/services/promocion'
import { listarTodosEstudiantes } from '@/services/estudiantes'
import { inp, lbl, btnP, btnS } from '@/components/gestion-academica/estilos'

const CLAVE_CIERRES = 'promocion:cierres'
const focoAnillo =
  'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-focus'

const cargando = ref(true)
const error = ref('')
const aviso = ref('')
const periodos = reactive({ ESCUELA: null, LICEO: null })
const cerrando = reactive({ ESCUELA: false, LICEO: false })
const resultado = ref(null)
const cierreReciente = reactive({ ESCUELA: null, LICEO: null })

const modal = reactive({ abierto: false, nivel: null })
const modalRef = ref(null)
const textoConfirmacion = ref('')
const errorCierre = ref('')

const resumen = reactive({
  grados: [],
  totalEstudiantes: 0,
  gradoTerminalNumero: null,
  gradoTerminalNombre: null,
  cargando: false,
  error: '',
})

const gradoRepitienteId = ref('')
const filtroEstudiante = ref('')
const estudiantesGrado = reactive({ items: [], cargando: false, error: '' })
const retenidosMap = ref(new Map()) // id -> {id, nombre}

let solicitudResumen = 0
let solicitudEstudiantes = 0
let focoAnterior = null

function leerCierres() {
  try {
    const datos = JSON.parse(sessionStorage.getItem(CLAVE_CIERRES) || '{}')
    if (datos?.ESCUELA) cierreReciente.ESCUELA = datos.ESCUELA
    if (datos?.LICEO) cierreReciente.LICEO = datos.LICEO
  } catch {
    // sin almacenamiento
  }
}
function guardarCierres() {
  try {
    sessionStorage.setItem(CLAVE_CIERRES, JSON.stringify({
      ESCUELA: cierreReciente.ESCUELA,
      LICEO: cierreReciente.LICEO,
    }))
  } catch {
    // sin almacenamiento
  }
}
leerCierres()

const nivelesVisibles = computed(() =>
  esAdministrador.value
    ? NIVELES_CIERRE
    : NIVELES_CIERRE.filter((opcion) => opcion.valor === nivelActual.value),
)

const anioCierre = (nivel) => cierreReciente[nivel]?.periodoCerrado ?? periodos[nivel]?.anio ?? null
const anioSiguiente = (nivel) =>
  cierreReciente[nivel]?.periodoActivado
  ?? (periodos[nivel]?.anio ? Number(periodos[nivel].anio) + 1 : null)

const nivelCerrado = (nivel) => Boolean(cierreReciente[nivel] || periodos[nivel]?.cerrado)
const puedeCerrar = (nivel) =>
  Boolean(periodos[nivel]?.anio)
  && !periodos[nivel]?.cerrado
  && !cierreReciente[nivel]
  && !cerrando[nivel]
  && !cargando.value

async function cargarPeriodos() {
  cargando.value = true
  error.value = ''
  const niveles = nivelesVisibles.value.map((opcion) => opcion.valor)
  let cambios = false
  try {
    const activos = await Promise.all(niveles.map((nivel) => periodoActivo(nivel)))
    niveles.forEach((nivel, indice) => {
      periodos[nivel] = activos[indice]
      const reciente = cierreReciente[nivel]
      if (reciente && Number(reciente.periodoActivado) !== Number(activos[indice]?.anio)) {
        cierreReciente[nivel] = null
        cambios = true
      }
    })
    if (cambios) guardarCierres()
  } catch (e) {
    error.value = e?.message || 'No se pudieron cargar los períodos activos.'
  } finally {
    cargando.value = false
  }
}
onMounted(cargarPeriodos)

const normalizar = (valor) =>
  String(valor ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

const nombreCompleto = (estudiante) =>
  [estudiante.primerNombre, estudiante.segundoNombre, estudiante.primerApellido, estudiante.segundoApellido]
    .filter(Boolean)
    .join(' ')
    .trim() || '—'

const estudiantesFiltrados = computed(() => {
  const termino = normalizar(filtroEstudiante.value)
  if (!termino) return estudiantesGrado.items
  return estudiantesGrado.items.filter((estudiante) =>
    normalizar(nombreCompleto(estudiante)).includes(termino)
    || normalizar(estudiante.cedula).includes(termino)
    || normalizar(estudiante.seccionLetra).includes(termino),
  )
})

const totalRetenidos = computed(() => retenidosMap.value.size)
const retenidosDetalle = computed(() => Array.from(retenidosMap.value.values()))

const confirmacionValida = computed(() => {
  const anio = anioCierre(modal.nivel)
  return Boolean(anio) && textoConfirmacion.value.trim() === String(anio)
})

const puedeConfirmar = computed(() =>
  Boolean(modal.nivel)
  && confirmacionValida.value
  && !resumen.cargando
  && !resumen.error
  && !cerrando[modal.nivel],
)

function limpiarRetenidos() {
  retenidosMap.value = new Map()
}

function alternarRetenido(id, marcado) {
  const siguiente = new Map(retenidosMap.value)
  if (marcado) {
    const estudiante = estudiantesGrado.items.find((item) => item.id === id)
    if (estudiante) siguiente.set(id, { id, nombre: nombreCompleto(estudiante) })
  } else {
    siguiente.delete(id)
  }
  retenidosMap.value = siguiente
}

function quitarRetenido(id) {
  const siguiente = new Map(retenidosMap.value)
  siguiente.delete(id)
  retenidosMap.value = siguiente
}

async function cargarResumen(nivel) {
  const solicitud = ++solicitudResumen
  resumen.cargando = true
  resumen.error = ''
  resumen.grados = []
  resumen.totalEstudiantes = 0
  resumen.gradoTerminalNumero = null
  resumen.gradoTerminalNombre = null
  try {
    const datos = await resumenPromocion(nivel, periodos[nivel]?.anio)
    if (solicitud !== solicitudResumen) return
    resumen.grados = datos.grados
    resumen.totalEstudiantes = datos.totalEstudiantes
    resumen.gradoTerminalNumero = datos.gradoTerminalNumero
    resumen.gradoTerminalNombre = datos.gradoTerminalNombre
  } catch (e) {
    if (solicitud !== solicitudResumen) return
    resumen.error = e?.message || 'No se pudo cargar el resumen del nivel.'
  } finally {
    if (solicitud === solicitudResumen) resumen.cargando = false
  }
}

async function cargarEstudiantesGrado() {
  const solicitud = ++solicitudEstudiantes
  estudiantesGrado.items = []
  estudiantesGrado.error = ''
  estudiantesGrado.cargando = true
  filtroEstudiante.value = ''

  const nivel = modal.nivel
  const anio = periodos[nivel]?.anio
  const idGrado = Number(gradoRepitienteId.value)
  if (!nivel || !anio || !idGrado) {
    estudiantesGrado.cargando = false
    return
  }

  try {
    const { items } = await listarTodosEstudiantes({ nivel, idGrado, periodoLectivo: anio })
    if (solicitud !== solicitudEstudiantes) return
    estudiantesGrado.items = [...items].sort(
      (a, b) =>
        String(a.seccionLetra || '').localeCompare(String(b.seccionLetra || ''))
        || nombreCompleto(a).localeCompare(nombreCompleto(b)),
    )
  } catch (e) {
    if (solicitud !== solicitudEstudiantes) return
    estudiantesGrado.error = e?.message || 'No se pudieron cargar los estudiantes. Puedes continuar sin marcar repitientes.'
  } finally {
    if (solicitud === solicitudEstudiantes) estudiantesGrado.cargando = false
  }
}

async function abrirCierre(nivel) {
  if (!puedeCerrar(nivel)) return
  aviso.value = ''
  resultado.value = null
  errorCierre.value = ''
  textoConfirmacion.value = ''
  gradoRepitienteId.value = ''
  filtroEstudiante.value = ''
  estudiantesGrado.items = []
  estudiantesGrado.error = ''
  limpiarRetenidos()
  modal.nivel = nivel
  modal.abierto = true
  await nextTick()
  focoAnterior = document.activeElement
  modalRef.value?.focus()
  cargarResumen(nivel)
}

function cerrarModal() {
  if (modal.nivel && cerrando[modal.nivel]) return
  modal.abierto = false
  modal.nivel = null
  errorCierre.value = ''
  const anterior = focoAnterior
  focoAnterior = null
  if (anterior instanceof HTMLElement && document.contains(anterior)) nextTick(() => anterior.focus())
}

async function confirmarCierre() {
  const nivel = modal.nivel
  if (!nivel || cerrando[nivel] || !puedeConfirmar.value) return

  const periodo = periodos[nivel]
  cerrando[nivel] = true
  error.value = ''
  errorCierre.value = ''
  aviso.value = ''
  resultado.value = null

  try {
    const respuesta = await cerrarAnio(nivel, periodo.anio, {
      estudiantesRetenidos: Array.from(retenidosMap.value.keys()),
    })
    const periodoCerrado = respuesta.periodo_cerrado ?? periodo.anio
    const periodoActivado = respuesta.periodo_activado ?? Number(periodo.anio) + 1

    resultado.value = {
      nivel: respuesta.nivel ?? nivel,
      periodoCerrado,
      periodoActivado,
      promovidos: respuesta.estudiantes_promovidos ?? 0,
      egresados: respuesta.egresados ?? 0,
      retenidos: respuesta.estudiantes_retenidos ?? 0,
      secciones: respuesta.secciones_creadas ?? 0,
      asignaturas: respuesta.asignaturas_creadas ?? 0,
      advertencias: respuesta.advertencias ?? [],
    }

    cierreReciente[nivel] = { periodoCerrado, periodoActivado }
    guardarCierres()
    modal.abierto = false
    modal.nivel = null
    await cargarPeriodos()
  } catch (e) {
    if (e?.status === 409) {
      const anioIntentado = Number(periodo?.anio)
      modal.abierto = false
      modal.nivel = null
      aviso.value = 'El período ya estaba cerrado. Se actualizó el estado.'
      await cargarPeriodos()
      const periodoActual = periodos[nivel]
      if (anioIntentado && periodoActual?.anio && Number(periodoActual.anio) !== anioIntentado) {
        cierreReciente[nivel] = {
          periodoCerrado: anioIntentado,
          periodoActivado: Number(periodoActual.anio),
          origen: 'externo',
        }
        guardarCierres()
      }
    } else {
      errorCierre.value = e?.status === 400
        ? `No se aplicó ningún cambio. ${e.message}`
        : `No se pudo completar el cierre. Revisa el estado antes de reintentar. ${e?.message || ''}`
    }
  } finally {
    cerrando[nivel] = false
  }
}

watch(() => modal.abierto, async (abierto) => {
  if (abierto) return
  const anterior = focoAnterior
  focoAnterior = null
  if (anterior instanceof HTMLElement && document.contains(anterior)) nextTick(() => anterior.focus())
})
</script>

<style scoped>
.prom-planilla {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.prom-planilla * {
  scrollbar-color: #b8c2d3 #f1f4f5;
  scrollbar-width: thin;
}
.prom-planilla ::-webkit-scrollbar {
  width: 10px;
  height: 10px;
}
.prom-planilla ::-webkit-scrollbar-track {
  background: #f1f4f5;
}
.prom-planilla ::-webkit-scrollbar-thumb {
  background: #c3ccd6;
  border: 2px solid #f1f4f5;
  border-radius: 8px;
}
.prom-planilla ::-webkit-scrollbar-thumb:hover {
  background: #a8b4c2;
}
</style>
