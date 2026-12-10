# Frontend — guía corta

Esta guía resume cómo conectarse a la API. El detalle del backend está en [`BACKEND.md`](BACKEND.md).

## Conexión

- Base URL: `import.meta.env.VITE_API_URL ?? "/api"`. En desarrollo con Vite en otro puerto: `http://localhost:8000/api`.
- Login: `POST /auth/login` con `application/x-www-form-urlencoded`, campos `username` y `password`. Devuelve `{ access_token, token_type: "bearer" }`.
- Autorización: enviar `Authorization: Bearer <access_token>` en todas las demás rutas.
- Cierre de sesión: llamar `POST /auth/logout` con el Bearer y después borrar el token local. Borrar solo el localStorage deja el token válido hasta `exp`.
- CORS: `allow_origins=["*"]` y `allow_credentials=False`; la autenticación viaja en el header, no en cookies.

## Sesión y permisos en la UI

- El JWT trae `rol`, `nivel` y `esp` (`ACADEMICO` | `CONDUCTUAL`). `/auth/me` manda sobre el token.
- Menú y guard de rutas usan la misma matriz:
  - Administrador: Dashboard, Gestión, Promoción, Usuarios, Auditoría. No ve Pases ni Reportes.
  - Secretaría: Dashboard, Pases, Gestión (solo lectura).
  - Coordinador académico: Dashboard, Reportes, Gestión (editable) y Promoción de su nivel.
  - Coordinador conductual: Dashboard y Reportes. No accede a Gestión ni a Promoción.
- Ayuda: disponible para todos los roles desde el botón «Ayuda» de la barra superior. La página explica los módulos y procesos que el rol puede abrir y filtra el contenido por módulo, rol, especialidad y nivel, así que no muestra tareas ajenas a la sesión.
- Inactividad: la sesión se cierra sola después de 15 minutos sin interacción. Al volver a la pestaña (`visibilitychange`) también se comprueba el tiempo.
- El enlace de recuperación de contraseña está deshabilitado: desde "Mi cuenta" se cambia el nombre de usuario y la clave propia (al guardar la clave se cierra la sesión y se pide login) y, si un usuario olvidó la suya, el administrador puede restablecerla desde la acción "Restablecer clave" del listado de usuarios.

## Respuestas

- Los listados devuelven `{ items, total, offset, size }`. Usar siempre `total` para la paginación; `size` por defecto es 15 (10 en buscadores).
- `401`: token inválido, expirado, revocado u obsoleto. Limpiar sesión y redirigir al login; no hay refresh token.
- `403`: sin permisos o fuera del nivel asignado. `404`: registro inexistente o dado de baja.
- `409`: conflicto de negocio. En cierre de año cubre tanto un cierre concurrente como un período que ya estaba cerrado al empezar la petición: recargar estados y no reintentar.
- `422`: error de validación del body. `429`: demasiados logins; esperar los segundos de `Retry-After`.
- Las fechas se envían ISO sin zona (`YYYY-MM-DDTHH:MM:SS`); el backend las interpreta en `America/Caracas` y responde sin offset.
- `fecha_egreso` solo aparece en lectura de estudiantes; el backend lo escribe en el cierre de año.

## Formularios y reglas de negocio

- Usuarios: `COORDINADOR` exige `especialidad` (`ACADEMICO` o `CONDUCTUAL`); `SECRETARIA` no la lleva. `POST /usuarios/{id}/transferir-admin` da de baja al administrador saliente e invalida su sesión. `PUT /usuarios/{id}` con `{ "clave": "..." }` restablece la clave de otro usuario y cierra sus sesiones; no aplica a cuentas administradoras.
- Reportes: los conductuales exigen reglamento y un artículo del catálogo (`GET /catalogos/articulos`); la gravedad debe coincidir con la del artículo. Los académicos no llevan reglamento ni artículo. La ficha del reporte muestra reglamento y artículo solo en conductuales; el formulario ya oculta esos campos para académicos.
- El buscador de estudiantes de Reportes usa `GET /estudiantes/buscar/?termino=` y envía `id_estudiante` al listado; no se carga el catálogo completo ni se filtra en cliente.
- Docente y asignatura se derivan del horario (Liceo) o del titular de la sección (Escuela) y viajan deshabilitados en el formulario.
- Promoción/Cierre: `POST /gestion/cerrar-anio/escuela|liceo` con `{ periodo_actual, periodo_siguiente?, estudiantes_retenidos? }`; `estudiantes_retenidos` por defecto `[]`. La respuesta incluye `nivel`, `periodo_cerrado`, `periodo_activado`, `documentos_generados`, `estudiantes_promovidos`, `egresados`, `estudiantes_retenidos`, `secciones_creadas`, `asignaturas_creadas`, `estudiantes_que_entran_desde_otro_nivel` y `advertencias`. El resultado se muestra en pantalla; el cierre no genera PDFs (`documentos_generados = 0`).

## Refresco de datos

No hay WebSocket ni SSE. Para mantener las pantallas alineadas con el backend:

1. **Refetch al enfocar la ventana**: al recibir `focus` o `visibilitychange` con la pestaña visible, recargar la vista activa.
2. **Poll ligero**: en pantallas operativas (pases, reportes, gestión, listados) consultar cada **15–30 s**. Usar el intervalo mayor para vistas de solo lectura.
3. **Perfil periódico**: `GET /auth/me` cada **~30 s** para detectar cambios de rol, nivel o baja. Un `401` debe cerrar la sesión de inmediato.
4. **Tras una mutación propia**: invalidar y volver a cargar la vista afectada; no hace falta esperar al poll.
5. Evitar el poll mientras haya un formulario sin guardar y deduplicar peticiones solapadas para no saturar la API.

## Usuarios y reportes

- `PUT /api/usuarios/me/datos` cambia el nombre propio con body `{ "nombre": "..." }` (1–100 caracteres, `strip()`, único entre activos). Devuelve `PeticionUsuario`; no cambia rol, nivel ni especialidad, no toca `version_tokens` y no cierra la sesión.
- PDF de reportes: título `REPORTE CONDUCTUAL` / `REPORTE ACADÉMICO` según `categoria`. El bloque “DERECHO A LA DEFENSA” con el texto registrado y la cita `Art. 88, LOPNNA` aparecen en ambos; `FUNDAMENTO REGLAMENTARIO` solo en conductuales.

## Pendiente del backend

- `GET /api/gestion/periodos` sigue siendo solo administrador. Solicitar que acepte lectura de gestión (`requerir_lectura_gestion`) para que el coordinador académico vea todos los períodos. Mientras tanto el frontend cae al período activo si recibe `403`.
- No se implementó historial/ZIP de listados en la UI: no está en el alcance acordado, aunque el backend expone los endpoints.
