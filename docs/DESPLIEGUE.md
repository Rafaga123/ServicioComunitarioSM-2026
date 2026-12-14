# Despliegue e instalador

El backend ya está preparado para correrse como servicio de Windows (Fase A) y el proyecto genera `setup.exe` con Inno Setup (Fase B). El artefacto actual está compilado en `backend/installer/output/setup.exe` (~156 MB) y se regenera en una PC Windows con `build_release.ps1`.

> **Estado (2026-11-30):** instalación limpia probada en una PC con solo PostgreSQL y Tailscale; el servicio arrancó y se accedió desde otra PC por Tailscale. La desinstalación también se probó. El **upgrade** sobre una instalación existente sigue pendiente.

## Arquitectura prevista

```text
C:\Program Files\ServicioComunitario\
  app\                        # código, sin subnivel "app"
    main.py, servicio.py, ...
    static\                   # copia de frontend/dist
    assets\                   # logo PNG, logo_santa_marta.ico y plantillas PDF
    scripts\
    installer\tools\          # configurador
    installer\winsw\          # plantilla XML
    .venv\
    servicio-comunitario.xml
  python\                     # Python privado, offline
  wheels\                     # dependencias offline
  WinSW.NET4.exe
  ServicioComunitarioBandeja.exe  # icono de bandeja con nombre propio
  tools\abrir.cmd
  tools\bandeja.ps1           # alternativa si no hay .NET Framework
  tools\permisos_servicio.ps1

C:\ServicioComunitario\datos\
  .env                        # secretos y configuración; se conserva en upgrades
  archivos\                   # STORAGE_ROOT
  logs\
  backups\
  acceso.txt                  # URL final para las clientas
```

Python no se instala globalmente ni se descarga en la PC de la institución: viaja dentro del instalador.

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

## Red y seguridad

**El servicio escucha solo en la IP resuelta de Tailscale** (por ejemplo `100.x.y.z:8000`), no en `0.0.0.0` ni en la IP de la LAN. Es una decisión de seguridad, no una limitación accidental:

- el acceso queda restringido a dispositivos autenticados en el tailnet;
- el tráfico va cifrado por WireGuard;
- no se abre el puerto 8000 al router, a la Wi‑Fi de invitados ni a otras PCs de la misma red;
- el instalador **no crea reglas de firewall entrantes**.

Por eso una computadora conectada a la misma red **sin Tailscale no puede conectarse**, aunque conozca la IP local del servidor (por ejemplo `192.168.1.19`): no hay un listener en esa dirección. Las clientas deben tener Tailscale conectado y abrir la URL de `acceso.txt` (normalmente el nombre MagicDNS).

Si se necesitara acceso por LAN, sería un **cambio explícito y opcional**, no el comportamiento por defecto: escuchar en todas las interfaces (o en una IP LAN fija), escribir esa IP en `acceso.txt` y agregar una regla de firewall restringida a IPs concretas. No se recomienda exponer la API a toda la LAN sin esas medidas.

Detalle operativo: si Tailscale está desconectado pero `SERVICIO_HOSTNAME` sigue apuntando a una IP `100.x`, el servicio puede intentar enlazar una dirección que ya no existe localmente. En ese caso conviene dejar el hostname vacío y usar `127.0.0.1` para uso solo local, o reconectar Tailscale.

## Configurador

`backend/installer/tools/configurar_instalacion.py` recibe un JSON con los datos del asistente del instalador y:

1. Verifica la conexión a PostgreSQL y crea el rol `servicio_sm` y la BD si faltan.
2. Genera `SECRET_KEY` y la clave del rol, o las reutiliza si ya existe `.env`.
3. Detecta nombre MagicDNS e IP desde `tailscale.exe` si el asistente los dejó vacíos.
4. Escribe `datos/.env` con permisos restringidos (`icacls` en Windows, `0600` en pruebas).
5. Genera `servicio-comunitario.xml` desde la plantilla de `installer/winsw/`.
6. Escribe `datos/acceso.txt` con la URL final.
7. Crea el esquema, la semilla y el administrador inicial si no existen.

El instalador empaqueta solo los `*.py` de `scripts/` (el cargador del USB
importa `scripts.cargar_datos_prueba` desde la app instalada). Los SQL/JSON de
nóminas **no** se copian al servidor: viajan en el USB junto al cargador
(`backend/scripts/cargar_datos_produccion.py` y `scripts/nominas/`). El llenado
de la base de datos se hace con ese script del USB, no dentro del `setup.exe`.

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

## Construcción de `setup.exe`

En una PC Windows con acceso a internet, Node/npm y Windows PowerShell 5.1 (`powershell.exe`). Inno Setup 6.7+ se instala automáticamente si no está:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\build_release.ps1
```

> **PowerShell:** el script usa `System.Drawing`/GDI+ y `csc.exe` de .NET Framework para generar el icono y el ejecutable de la bandeja. Si se invoca desde PowerShell 7+ (por ejemplo `.\backend\installer\build_release.ps1` en Windows Terminal), detecta la edición y **se relanza solo en Windows PowerShell 5.1**; no hay que cambiar de terminal.
>
> **Node:** se recomienda Node.js 22 o 24 LTS. Con Node 25, `npm` muestra advertencias `EBADENGINE` de algunas dependencias de desarrollo; no bloquean la compilación.

El script hace, en orden:

1. `npm ci` + `npm run build` y copia `frontend/dist` a `backend/app/static`.
2. Descarga Python 3.11.9 y lo instala de forma silenciosa dentro de `installer/payload/python`, sin agregarlo al PATH ni crear accesos directos.
3. Descarga WinSW 2.12.0 (`WinSW.NET4.exe`).
4. Descarga los 68 wheels de Windows desde `requirements.txt` con `--no-deps` (el archivo es un freeze completo; así no se evalúan marcadores del equipo de build).
5. Convierte `backend/app/assets/logo_santa_marta_grande.png` en `installer/payload/logo_santa_marta.ico` (7 tamaños: 16 a 256 px) y compila `installer/tools/Bandeja.cs` con el icono embebido.
6. Limpia `__pycache__` y `.pyc`/`.pyo` del código que se va a copiar.
7. Compila `installer/servicio-comunitario.iss` con `iscc`. Si no hay `ISCC.exe`, el script instala Inno Setup 6.7.3 con winget; si winget no está disponible, descarga el instalador oficial y lo ejecuta en modo silencioso.

Si la máquina de build no tiene .NET Framework 4.x, no se puede compilar `ServicioComunitarioBandeja.exe`: el script lo avisa con `Write-Warning` y el `.iss` cae al respaldo `tools\bandeja.ps1`. El instalador sigue siendo válido, pero el icono de bandeja se ejecuta como script de PowerShell en lugar de un `.exe` con nombre propio. Lo mismo aplica si falta el icono: se avisa y los accesos directos quedan sin el logo.

> **Nombre del artefacto:** Inno Setup advierte que Windows intercepta cualquier ejecutable llamado `setup.exe` con shims de compatibilidad (riesgo teórico de carga de DLL). Es una advertencia, no un error: el instalador funciona. Para eliminarla habría que cambiar `OutputBaseFilename` en el `.iss` y las referencias de esta guía.

Los SHA256 esperados de Python, WinSW e Inno Setup están en `backend/installer/hashes.json` y se verifican antes de usarlos. El resultado es:

```text
backend/installer/output/setup.exe
backend/installer/output/Actualizar-ServicioComunitario-<versión>.exe
```

El segundo es el actualizador de un solo archivo que se entrega a la institución
para las actualizaciones normales (ver [`ACTUALIZACIONES.md`](ACTUALIZACIONES.md)).
Se compila con los wheels y el payload embebidos.

Para iterar sin recompilar el frontend, sin llamar a Inno Setup o sin generar el
actualizador:

```powershell
...build_release.ps1 -OmitirFrontend
...build_release.ps1 -OmitirCompilacion
...build_release.ps1 -OmitirActualizador
```

`installer/payload`, `installer/_downloads`, `installer/output` y `app/static` están ignorados por Git.

## Instalación en el servidor

1. PostgreSQL ya corriendo como servicio de Windows.
2. Tailscale conectado al tailnet, con MagicDNS activo.
3. Ejecutar `setup.exe` como Administrador.

El asistente pide, en este orden:

- carpeta de datos (default `C:\ServicioComunitario\datos`);
- host, puerto, BD, usuario y clave de `postgres`;
- nombre MagicDNS e IP de Tailscale (se pueden dejar vacíos: se detectan en el equipo);
- usuario y clave del administrador inicial.

Después el instalador crea el `.venv`, instala los wheels sin internet, escribe el `.env`, crea/verifica el rol y la BD, crea el admin si no hay uno e instala el servicio de Windows con WinSW y lo inicia. **No carga los datos de producción**: eso lo hace el script del USB (`scripts/cargar_datos_produccion.py` con los SQL/JSON de `scripts/nominas/`). También instala `ServicioComunitarioBandeja.exe` con el logo institucional embebido, crea el acceso directo **Servicio Comunitario** en el **Escritorio** (y en el menú Inicio), crea otro en la carpeta **Inicio → Inicio** y lo arranca al terminar la instalación (sin necesidad de cerrar sesión). Ese proceso aparece en el Administrador de tareas como **`ServicioComunitarioBandeja.exe`** y muestra en la bandeja (flechita de la barra de tareas) el menú *Abrir sistema*, *Detener servicio*, *Iniciar servicio* y *Salir*. Para que cualquier usuario pueda controlarlo sin elevación, se da permiso `SERVICE_START`/`SERVICE_STOP` al grupo Usuarios. El `setup.exe`, el ejecutable de bandeja, el icono de bandeja y todos los accesos directos usan el mismo `.ico` generado desde el logo.

La URL que deben abrir las clientas queda en `C:\ServicioComunitario\datos\acceso.txt`, por ejemplo:

```text
http://servidor-servicio:8000
```

### Cargar nóminas desde un pendrive

El repositorio incluye `backend/scripts/cargar_nominas_usb.cmd`. Para usarlo:

1. Copiar el `.cmd` a la raíz del pendrive, en la misma carpeta que `nominas/`.
2. Ejecutarlo con la cuenta que instaló el sistema o como administrador. El `.env` de producción solo lo pueden leer esas cuentas.
3. Escribir `SI` cuando pida confirmación.

El `.cmd` usa el `.venv` instalado y ejecuta el `cargar_datos_produccion.py` que está junto a él, pasándole `--app-dir` para que encuentre el paquete `app` del layout instalado. Lee `C:\ServicioComunitario\datos\.env`; no copia código ni crea usuarios de prueba. Detecta la carpeta de datos desde `HKLM\Software\ServicioComunitario` y, si la instalación está en otra ruta, se le puede indicar `SERVICIO_APP_DIR` antes de ejecutarlo. Si los archivos no están junto al `.cmd`, también se pueden arrastrar el SQL y el JSON sobre él. El resultado queda en `C:\ServicioComunitario\datos\logs\carga_nominas.log` (o en `%TEMP%` si esa carpeta no es escribible).

> El instalador deja el paquete `app` en `{app}\app`, así que no hay que ejecutar `python -m scripts.cargar_datos_produccion` desde esa carpeta: `app` queda fuera del `sys.path` y falla con `No module named 'app'`. El script del pendrive incluye `_bootstrap_app()` y `--app-dir` para resolverlo, y el `.cmd` lo invoca directamente.

Antes de cargar conviene detener el servicio y tener una copia de seguridad de la base. El pendrive contiene datos personales de estudiantes: debe cifrarse y mantenerse bajo control. Este cargador es solo para producción; para pruebas locales usar `scripts.cargar_datos_prueba.py` y nunca `--recrear-tablas` en producción.

## Actualizaciones y desinstalación

- Al volver a ejecutar `setup.exe`, se detiene el servicio, se reemplaza el código y la SPA, y se conserva la carpeta de datos. El `.env` y sus secretos no se sobrescriben; si ya existe un administrador, no se crea otro.
- El instalador registra `HKLM\Software\ServicioComunitario\AppDir` y escribe `{datos}\version.json` para que el actualizador encuentre la instalación y sepa qué versión hay. Una actualización normal nunca reescribe esos valores por fuera del actualizador.
- El menú *Estado del servicio* abre `services.msc`; el nombre del servicio es `servicio-comunitario-sm`.
- El acceso directo **Servicio Comunitario** del escritorio inicia el servicio si está detenido (por ejemplo, después de *Salir* en la bandeja) y luego abre la URL. Así se puede volver a abrir el sistema sin reiniciar sesión.
- Al desinstalar se detiene y quita el servicio. Se pregunta si además se debe borrar la carpeta de datos (incluye `.env`, PDFs y adjuntos).

## Verificación rápida

```powershell
curl http://servidor-servicio:8000/health
```

También se puede revisar `C:\ServicioComunitario\datos\logs` y el visor de eventos. Las computadoras clientes solo necesitan Tailscale y abrir la URL de `acceso.txt`.

HTTPS con `tailscale cert` queda como mejora opcional posterior.
