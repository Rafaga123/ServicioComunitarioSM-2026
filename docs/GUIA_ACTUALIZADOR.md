# Guía del actualizador

Esta guía explica cómo **generar**, **probar** y **usar** el actualizador de
Servicio Comunitario SM. Está pensada para el desarrollador que prepara el
paquete y para la persona que lo ejecuta en la PC de la institución.

> Complementa a [`ACTUALIZACIONES.md`](ACTUALIZACIONES.md), que describe el
> contrato técnico (manifiesto, hashes, flujo y garantías).

---

## 1. Qué es el actualizador

El actualizador es un **EXE único** para Windows que actualiza una instalación
ya existente del sistema **sin tocar datos**.

Archivo que se entrega:

```text
Actualizar-ServicioComunitario-<version>.exe
```

Ejemplo:

```text
Actualizar-ServicioComunitario-1.2.0.exe
```

Ese EXE lleva embebidos:

- el motor de actualización;
- el `manifest.json` (metadatos y hashes de seguridad);
- el `payload.zip` (código nuevo de la app + SPA compilada);
- los wheels offline de Python, solo cuando se incluyen.

### Qué actualiza

- Código backend (`backend/app` empaquetado como `app`).
- Frontend compilado (SPA en `app/static`).
- `requirements.txt` y scripts incluidos en el payload.
- Archivos de soporte incluidos en el payload (`installer/tools/configurar_instalacion.py`,
  `installer/winsw/servicio-comunitario.xml`).
- Dependencias Python dentro de `.venv` **solo si** cambió `requirements.txt` y
  el paquete incluye wheels.

### Qué NO toca nunca

- Base de datos PostgreSQL (ni datos, ni esquema, ni usuarios).
- Carpeta de datos/adjuntos (`archivos/`, PDFs, uploads).
- `.env` (secretos y configuración).
- Usuario administrador de la aplicación.
- Tailscale.
- Configuración de PostgreSQL.
- `.venv` actual (salvo reemplazo controlado cuando cambian dependencias).
- `servicio-comunitario.xml` generado en la instalación.

Si el paquete implica cambios de base de datos, el actualizador **se detiene** y
pide un procedimiento aparte.

---

## 2. Cuándo usar actualizador y cuándo usar instalador

| Situación | Usar |
| --- | --- |
| Cambios normales de backend/frontend | Actualizador |
| Cambio de dependencias Python, con wheels incluidos | Actualizador |
| Instalación nueva en una PC | `setup.exe` (instalador) |
| Cambio de versión de Python embebido / WinSW / layout de instalación | `setup.exe` |
| Cambio de esquema/modelos/migraciones/semilla de BD | Procedimiento aparte (no actualizador normal) |
| Reparación de instalación corrupta | `setup.exe` o soporte manual |

---

## 3. Requisitos para compilar

### Mínimo (solo compilar el EXE)

- **Windows**.
- **.NET Framework 4.x** con `csc.exe` disponible en:
  - `C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`, o
  - `C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe`.
  No hace falta Visual Studio ni .NET SDK.
- **Windows PowerShell 5.1** (`powershell.exe`). El script se relanza solo en
  5.1 si se ejecuta desde PowerShell 7.
- Código fuente del repo.

### Para armar payload completo

Además de lo anterior:

- Código actual del repo (`backend/app`, `backend/requirements.txt`, etc.).
- `robocopy` (incluido en Windows).
- **Node.js + npm** solo si se va a recompilar el frontend.
  - Si la SPA ya está compilada en `backend/app/static`, se puede usar
    `-OmitirFrontend`.
- `backend/installer/payload/wheels` solo si se usará `-IncluirWheels`.
  - Si no existen, se preparan con `backend/installer/build_release.ps1`.

### Opcional

- `backend/installer/payload/logo_santa_marta.ico`: ícono del EXE. Si falta, el
  EXE compila igual sin ícono.
- `backend/installer/updater/app.manifest`: manifiesto de Windows (UAC/admin,
  DPI). Ya está en el repo.

---

## 4. Archivos importantes

| Ruta | Función |
| --- | --- |
| `backend/installer/updater/build_updater.ps1` | Script de build del actualizador. |
| `backend/installer/updater/*.cs` | Código fuente del actualizador. |
| `backend/installer/updater/app.manifest` | Pide ejecución como administrador y configura DPI. |
| `backend/installer/updater/tests/ejecutar_pruebas.ps1` | Compila y ejecuta pruebas automáticas. |
| `backend/installer/updater/tests/ProgramaPruebas.cs` | Casos de prueba del motor. |
| `backend/installer/updater/.build/` | Salida temporal: `payload.zip` y `manifest.json`. |
| `backend/installer/updater/output/` | EXEs generados. |
| `backend/installer/build_release.ps1` | Build completo de release (setup + actualizador + wheels). |
| `backend/VERSION` | Versión por defecto si no se pasa `-Version`. |

---

## 5. Comandos por caso

Ejecutar desde la raíz del repo:

```powershell
cd C:\ruta\al\repo
```

La salida por defecto de `build_updater.ps1` queda en:

```text
backend\installer\updater\output\
```

> Nota: `build_release.ps1` (release completo) genera `setup.exe` y además copia
> el actualizador a `backend\installer\output\`. Para generar solo el
> actualizador, usa `build_updater.ps1`.

### Resumen rápido

| Caso | Comando base |
| --- | --- |
| Solo backend | `-ArmarPayload -OmitirFrontend -Winexe -Version X.Y.Z` |
| Solo frontend | `-ArmarPayload -Winexe -Version X.Y.Z` |
| Backend + frontend | `-ArmarPayload -Winexe -Version X.Y.Z` |
| Cambiaron dependencias Python | agregar `-IncluirWheels` |
| Solo cambió el actualizador (no la app) | reutilizar `-Manifest ... -Payload ... -Winexe` |
| Prueba de consola | sin `-Winexe` |

> Regla de oro: si hay duda sobre dependencias, incluye `-IncluirWheels`.

### 5.1 Cambios solo en backend (Python/API)

No recompila frontend; reutiliza la SPA ya existente en `backend/app/static`.

```powershell
# Sin cambios de dependencias Python
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Winexe -Version X.Y.Z

# Si TAMBIÉN cambiaron dependencias Python (requirements.txt)
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -IncluirWheels -Winexe -Version X.Y.Z
```

### 5.2 Cambios solo en frontend (React/UI)

Recompila frontend (`npm ci` + `npm run build`) y arma el payload.

```powershell
# Sin cambios de dependencias Python
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -Winexe -Version X.Y.Z

# Si TAMBIÉN cambiaron dependencias Python (requirements.txt)
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -IncluirWheels -Winexe -Version X.Y.Z
```

Si ya compilaste el frontend manualmente y `backend/app/static` ya tiene la SPA
nueva, puedes usar `-OmitirFrontend` para no recompilar:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Winexe -Version X.Y.Z
```

### 5.3 Cambios en backend y frontend

Mismo comando que frontend: recompila SPA y empaqueta todo.

```powershell
# Sin cambios de dependencias Python
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -Winexe -Version X.Y.Z

# Si TAMBIÉN cambiaron dependencias Python (requirements.txt)
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -IncluirWheels -Winexe -Version X.Y.Z
```

### 5.4 Solo recompilar el EXE del actualizador (sin rearmar payload)

Sirve cuando cambiaste la UI/lógica del actualizador pero no la app, y ya existe
un `.build/payload.zip` + `.build/manifest.json` válido.

```powershell
$u = (Resolve-Path backend\installer\updater).Path
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -Manifest "$u\.build\manifest.json" `
  -Payload "$u\.build\payload.zip" `
  -Winexe -Version X.Y.Z
```

Si cambió la app o necesitas regenerar hashes/versión del manifiesto, usa los
casos 5.1–5.3 para regenerar manifiesto y payload.

### 5.5 Build de consola (para desarrollo/pruebas)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1
```

Genera:

```text
backend\installer\updater\output\ActualizadorConsola.exe
```

Para una consola con payload real embebido (útil para `--simular`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -IncluirWheels -Version X.Y.Z
```

---

## 6. Derivados importantes

### 6.1 Cambiaron dependencias Python (`backend/requirements.txt`)

Usar `-IncluirWheels`. El paquete debe incluir wheels offline porque la PC de la
institución puede no tener internet o no debe depender de PyPI.

Ejemplo (backend cambió y también requirements):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -IncluirWheels -Winexe -Version X.Y.Z
```

Si también cambió frontend, quita `-OmitirFrontend`.

Si no existe `backend/installer/payload/wheels`, preparar el entorno de release:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\build_release.ps1
```

`build_release.ps1` también genera el actualizador final (y lo deja en
`backend/installer/output/`).

### 6.2 NO cambiaron dependencias Python

Se puede omitir `-IncluirWheels` para generar un EXE más liviano:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Winexe -Version X.Y.Z
```

Solo hacerlo si `requirements.txt` del paquete es idéntico al instalado. Si hay
duda, incluir wheels.

### 6.3 Cambió esquema/modelos/migraciones/semilla de BD

Archivos que impactan esta regla:

- `backend/app/models/db.py`
- `backend/app/models/enums.py`
- `backend/app/core/migraciones.py`
- `backend/app/core/semilla.py`

En este caso **no usar el actualizador normal**. El manifiesto incluye
`db_impact_sha256`; si no coincide con la instalación, el actualizador aborta.

### 6.4 Cambió la versión de Python

Si el paquete requiere otra versión de Python que la instalada, el actualizador
aborta. Eso requiere instalador completo (`setup.exe`).

### 6.5 Solo querés generar manifiesto/payload sin recompilar frontend

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Version X.Y.Z
```

Esto actualiza `.build/manifest.json` y `.build/payload.zip` y compila la consola
(salida por defecto).

### 6.6 Ya existe el payload y solo querés regenerar manifiesto + EXE

Útil si el armado del payload ya terminó pero falló un paso posterior, o si
quieres recompilar sin rearmar:

```powershell
$u = (Resolve-Path backend\installer\updater).Path
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -Payload "$u\.build\payload.zip" `
  -IncluirWheels -Winexe -Version X.Y.Z
```

Usa `-IncluirWheels` solo si ese payload fue armado con wheels. Si el payload no
incluye wheels, no pases `-IncluirWheels`.

---

## 7. Parámetros del script `build_updater.ps1`

| Parámetro | Qué hace | Ejemplo |
| --- | --- | --- |
| `-Version` | Versión del paquete. Si se omite, usa `backend/VERSION`. | `-Version 1.2.0` |
| `-MinVersion` | Versión mínima instalada requerida. Default `1.0.0`. | `-MinVersion 1.0.0` |
| `-ArmarPayload` | Arma `payload.zip` desde el código actual. | `-ArmarPayload` |
| `-OmitirFrontend` | No ejecuta `npm ci`/`npm run build`; usa SPA existente. | `-OmitirFrontend` |
| `-IncluirWheels` | Copia wheels offline al payload y marca `wheels=true`. | `-IncluirWheels` |
| `-Winexe` | Compila la GUI WinForms (EXE entregable). | `-Winexe` |
| `-Manifest` | Usa un manifiesto JSON existente. | `-Manifest .\.build\manifest.json` |
| `-Payload` | Usa un payload ZIP existente. | `-Payload .\.build\payload.zip` |
| `-Salida` | Ruta/nombre del EXE de salida. | `-Salida .\output\MiUpdater.exe` |

### Combinaciones típicas

```powershell
# Release GUI completo
-ArmarPayload -OmitirFrontend -IncluirWheels -Winexe -Version X.Y.Z

# Recompilar GUI reusando payload
-Manifest ... -Payload ... -Winexe -Version X.Y.Z

# Consola de desarrollo
(sin parámetros)
```

---

## 8. Qué genera el build

### Archivos temporales

```text
backend\installer\updater\.build\
  manifest.json
  payload.zip
  payload-stage\...
```

### Salidas

```text
backend\installer\updater\output\
  ActualizadorConsola.exe                      (sin -Winexe)
  Actualizar-ServicioComunitario-X.Y.Z.exe     (con -Winexe)
```

### Contenido del payload

El payload incluye:

- `app/`: copia de `backend/app` (sin `.venv`, `__pycache__`, `.pytest_cache`,
  `.pyc`, `.pyo`, `.env`, `database.db`).
- `app/requirements.txt`
- `app/scripts/*.py`
- `app/installer/tools/configurar_instalacion.py`
- `app/installer/winsw/servicio-comunitario.xml`
- `wheels/` (solo con `-IncluirWheels`)

---

## 9. Uso en la PC de la institución

1. Copiar `Actualizar-ServicioComunitario-X.Y.Z.exe` a la PC.
2. Hacer doble clic.
3. Si aparece SmartScreen: **Más información** → **Ejecutar de todas formas**.
4. Aceptar el UAC (permisos de administrador).
5. Esperar a que la ventana termine las comprobaciones.
6. Si dice **Listo para actualizar**, pulsar **Actualizar** y confirmar.
7. Esperar el mensaje final.

### Estados posibles

- **Listo para actualizar**: las comprobaciones pasaron; se puede aplicar.
- **No se puede actualizar**: hay un problema; no se tocó la instalación.
- **Actualizando...**: no cerrar la ventana.
- **Actualización completada**: el servicio volvió a levantar y el health check respondió.

### Logs

El registro queda en:

```text
C:\ServicioComunitario\datos\logs\actualizacion-<version>-<timestamp>.log
```

La ventana tiene el botón **Ver registro**.

---

## 10. Pruebas en desarrollo

### Simular contra una instalación

No modifica la instalación:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular
```

### Simular con rutas forzadas

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular `
  --app-dir "C:\Program Files\ServicioComunitario\app" `
  --datos-dir "C:\ServicioComunitario\datos" `
  --manifest backend\installer\updater\.build\manifest.json `
  --payload backend\installer\updater\.build\payload.zip
```

### Aplicar de verdad

Requiere Windows, permisos de administrador y un servicio real instalado:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --aplicar
```

### Parámetros del EXE

| Parámetro | Uso |
| --- | --- |
| `--simular` | Solo comprobaciones, no aplica cambios. |
| `--aplicar` | Aplica la actualización (consola). |
| `--app-dir <ruta>` | Fuerza la carpeta `app` de la instalación. |
| `--datos-dir <ruta>` | Fuerza la carpeta de datos. |
| `--manifest <ruta>` | Usa un manifiesto externo (dev). |
| `--payload <ruta>` | Usa un payload externo (dev). |
| `--ayuda` | Muestra ayuda. |

---

## 11. Pruebas automáticas

Ejecutar:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\tests\ejecutar_pruebas.ps1
```

Qué valida:

1. Actualización exitosa (reemplazo de código + `version.json`).
2. Rollback automático si falla el health check.
3. Rollback si cambian dependencias y faltan wheels.
4. Rechazo si hay un marcador de actualización pendiente.
5. Rechazo si el payload fue alterado (SHA256 distinto).
6. Aplicación del payload real completo (si existe `.build/payload.zip`).
7. Instalación real de dependencias desde wheels offline (si hay Python 3.11 local y el payload incluye wheels).

Estas pruebas no reemplazan la prueba real en una VM Windows con:
- servicio `servicio-comunitario-sm` instalado;
- permisos de administrador/UAC;
- PostgreSQL real;
- Tailscale real (si aplica).

---

## 12. Flujo interno (resumen)

1. Carga manifiesto y extrae payload embebido.
2. Detecta instalación por registro/rutas conocidas.
3. Ejecuta preflight (versión, Python, DB impact, requirements, .env, payload hash, PostgreSQL, escritura, Tailscale, servicio).
4. Crea backup en `datos/backups/update-<version>-<timestamp>`.
5. Escribe marcador `datos/actualizacion-en-progreso.json`.
6. Detiene servicio.
7. Reemplaza `app` (conserva `.venv` y `servicio-comunitario.xml`).
8. Si cambiaron dependencias: crea `.venv-nuevo`, instala wheels, intercambia `.venv`.
9. Inicia servicio.
10. Verifica `/health`.
11. Escribe `version.json`.
12. Limpia marcador y `.venv` anterior.

Si falla después de tocar la instalación: rollback automático (restaura app/.env/version.json, restaura `.venv` anterior si corresponde, reinicia servicio).

---

## 13. Problemas comunes

### “No se puede actualizar”
Revisar el detalle en la ventana y el log. Causas típicas:
- no se encontró la instalación;
- falta el servicio Windows;
- faltan variables en `.env`;
- PostgreSQL no responde;
- Tailscale requerido pero no conectado;
- payload corrupto;
- versión incompatible.

### “Este paquete cambia modelos, migraciones o semilla...”
El paquete toca esquema/semilla. No usar actualizador normal.

### “Cambiaron las dependencias y el paquete no incluye wheels...”
Regenerar el paquete con `-IncluirWheels`.

### “Hay una actualización pendiente o interrumpida”
Existe `datos/actualizacion-en-progreso.json`. Revisar logs/backups antes de
reintentar. No borrar a ciegas.

### El EXE se generó pero pesa ~75 KB
Falta `-Winexe` o faltó `-ArmarPayload -Payload` según el caso. Ese EXE
probablemente sea de consola y/o sin payload embebido. Para entrega usar:

```powershell
... build_updater.ps1 -ArmarPayload -OmitirFrontend -IncluirWheels -Winexe -Version X.Y.Z
```

### Error “No existe el payload: ...” con texto largo de npm/vite
Ocurre si una versión vieja del script capturó la salida de `npm` dentro del
valor de retorno de PowerShell. Actualiza el repo (el fix redirige `npm` a
`Out-Host`) o recompila reusando el payload ya generado:

```powershell
$u = (Resolve-Path backend\installer\updater).Path
powershell -NoProfile -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -Payload "$u\.build\payload.zip" -IncluirWheels -Winexe -Version X.Y.Z
```

### SmartScreen bloquea el EXE
Esperado mientras no haya firma digital. Usar **Más información → Ejecutar de
todas formas**.

---

## 14. Checklist antes de entregar

- [ ] La versión (`-Version`) es correcta.
- [ ] `backend/VERSION` coincide si se depende del valor por defecto.
- [ ] Se eligió el comando correcto (backend/frontend/ambos).
- [ ] Si cambiaron dependencias, se incluyeron wheels.
- [ ] No hubo cambios de esquema de BD; si los hubo, no se usa este actualizador.
- [ ] Se ejecutaron las pruebas automáticas.
- [ ] Se probó en VM/PC con instalación real.
- [ ] Se entregó solo `Actualizar-ServicioComunitario-X.Y.Z.exe`.