# Despliegue e instalador

Este documento describe la preparación del backend para correrse como servicio de Windows. El instalador `setup.exe` todavía no está compilado: aquí queda registrado el contrato que usa el configurador.

## Arquitecto previsto

```text
C:\Program Files\ServicioComunitario\
  app\
    ...código...
    static\                 # copia de frontend/dist
    assets\                 # logo y plantillas PDF
    python\                 # Python privado, offline
    .venv\
    servicio-comunitario.xml

C:\ServicioComunitario\datos\
  .env                      # secretos y configuración; se conserva en upgrades
  archivos\                 # STORAGE_ROOT
  logs\
  backups\
  acceso.txt                # URL final para las clientas
```

## Variables nuevas

| Variable | Default | Uso |
| --- | --- | --- |
| `SERVICIO_ENV_FILE` | — | El servicio de Windows indica qué `.env` leer. La app lo respeta antes de buscar el `.env` local. |
| `FRONTEND_DIST` | `app/static` | Carpeta con la SPA compilada. No hace falta definirla en producción. |
| `SERVICIO_HOSTNAME` | vacío | Nombre MagicDNS de Tailscale (`servidor-servicio`). Se resuelve al arrancar. |
| `SERVICIO_IP` | `127.0.0.1` | IP de Tailscale guardada; fallback si el nombre no resuelve. |
| `SERVICIO_PORT` | `8000` | Puerto de escucha. |
| `LOG_LEVEL` | `info` | Nivel de log de uvicorn. |

El backend sirve la SPA desde `app/static`. Si la carpeta no existe, `/` sigue respondiendo `{"status":"Ok"}` y las rutas `/api`, `/health`, `/docs` y `/redoc` no se ven afectadas. Los deep-links caen a `index.html`.

## Servicio

```bash
python -m servicio
```

El módulo `app/servicio.py` resuelve `SERVICIO_HOSTNAME` con `socket.gethostbyname()` al iniciar, usa `SERVICIO_IP` si falla y siempre arranca uvicorn con `workers=1`. Un solo worker es obligatorio porque el límite de login y las revocaciones de token viven en memoria por proceso.

## Configurador

`backend/installer/tools/configurar_instalacion.py` recibe un JSON con los datos del asistente del instalador y:

1. Verifica la conexión a PostgreSQL y crea el rol `servicio_sm` y la BD si faltan.
2. Genera `SECRET_KEY` y la clave del rol, o las reutiliza si ya existe `.env`.
3. Escribe `datos/.env` con permisos restringidos.
4. Genera `servicio-comunitario.xml` desde la plantilla de `installer/winsw/`.
5. Escribe `datos/acceso.txt` con la URL final.
6. Crea el esquema, la semilla y el administrador inicial si no existen.

Ejemplo de JSON de entrada:

```json
{
  "datos_dir": "C:/ServicioComunitario/datos",
  "app_dir": "C:/Program Files/ServicioComunitario/app",
  "postgres_admin_user": "postgres",
  "postgres_admin_password": "clave-del-administrador",
  "postgres_host": "127.0.0.1",
  "postgres_port": 5432,
  "postgres_db": "database",
  "admin_usuario": "admin",
  "admin_clave": "clave-larga-del-admin",
  "servicio_hostname": "servidor-servicio",
  "servicio_ip": "100.x.y.z",
  "servicio_port": 8000,
  "log_level": "info"
}
```

La clave de `postgres` solo se usa para crear el rol; **no se guarda** en el `.env`.

## Orden de instalación previsto

1. PostgreSQL corriendo como servicio de Windows.
2. Tailscale conectado al tailnet, con MagicDNS activo.
3. `setup.exe` ejecutado como administrador.

Las computadoras clientes solo necesitan Tailscale y abrir `http://servidor-servicio:8000`.
