# Actualizaciones del sistema

Este documento describe el actualizador pensado para la PC de la institución.
El `setup.exe` sigue siendo el instalador completo; el actualizador es un
artefacto aparte que reemplaza código y SPA sin tocar la base de datos, el
`.env`, el administrador, Tailscale ni los archivos adjuntos.

> **Estado (2026-12-14):** el motor ya detecta la instalación, simula las
> comprobaciones previas, aplica el payload con respaldo y hace rollback
> automático. Falta la interfaz de un botón, el empaquetado final y la prueba
> sobre una instalación real con servicio de Windows.

## Regla principal

Una actualización normal **no toca la base de datos**. Si el paquete cambia los
modelos, las migraciones o la semilla, el actualizador se detiene y avisa que
hace falta un procedimiento aparte con respaldo y prueba previa.

Tampoco modifica `.env`, usuarios, PostgreSQL, Tailscale ni `archivos/`. El
respaldo y el reemplazo se limitan al código y a la SPA.

## Artefacto final

La institución recibirá un único archivo:

```text
Actualizar-ServicioComunitario-1.1.0.exe
```

El EXE lleva embebidos:

- el motor de actualización;
- el `manifest.json`;
- el payload (`app` con código, `static`, assets y `requirements.txt`);
- los wheels offline cuando cambian las dependencias.

## Contrato del manifiesto

```json
{
  "formato": 1,
  "version": "1.1.0",
  "commit": "8dc45ab",
  "fecha": "2026-12-14",
  "min_version": "1.0.0",
  "python": "3.11",
  "health": "/health",
  "database": "none",
  "db_impact_sha256": "…",
  "requirements_sha256": "…",
  "env_required": ["POSTGRES_USER", "SECRET_KEY"],
  "wheels": false,
  "payload_sha256": "…",
  "notas": ""
}
```

El motor usa estos campos para decidir:

| Comprobación | Si no se cumple |
| --- | --- |
| Versión instalada >= `min_version` | Aborta y pide actualización intermedia o instalador completo |
| Python instalado == `python` | Aborta: requiere instalador completo |
| `db_impact_sha256` coincide | Aborta: el paquete toca la base de datos |
| `requirements_sha256` cambió y `wheels` es verdadero | Instala dependencias desde los wheels |
| `requirements_sha256` cambió y `wheels` es falso | Aborta: falta el paquete de dependencias |
| Variables de `env_required` presentes | Aborta antes de detener el servicio |
| `payload_sha256` coincide | Aborta sin tocar nada |

## Detección de la instalación

El actualizador no pregunta rutas. Busca:

1. `HKLM\Software\ServicioComunitario\AppDir` (se agregará al instalador).
2. La clave de desinstalación de Inno Setup, valor `InstallLocation`.
3. Fallback: `C:\Program Files\ServicioComunitario`.

La carpeta de datos sale de `HKLM\Software\ServicioComunitario\DataDir` y, si no
existe, de `C:\ServicioComunitario\datos`.

Después verifica que existan `main.py`, `.venv\Scripts\python.exe`, `.env`, el
servicio `servicio-comunitario-sm` y `acceso.txt`.

## Flujo implementado

1. Verificar paquete y manifiesto.
2. Detectar instalación, datos y servicio.
3. Ejecutar comprobaciones previas completas.
4. Respaldar código, `.env` y `version.json` en `{datos}\backups`.
5. Escribir el marcador `{datos}\actualizacion-en-progreso.json`.
6. Detener el servicio.
7. Reemplazar el contenido de `{app}\app` conservando `.venv` y
   `servicio-comunitario.xml`.
8. Instalar dependencias solo si cambió `requirements.txt`, creando un `.venv`
   nuevo desde `{app}\python` e intercambiándolo.
9. Arrancar el servicio.
10. Verificar `/health` con reintentos usando `acceso.txt`.
11. Escribir `version.json` en la carpeta de datos.
12. Eliminar el marcador y el `.venv` anterior.

Si algo falla después de haber tocado la instalación, se detiene el servicio,
se restaura el respaldo, se recupera el `.venv` anterior y se vuelve a arrancar.
El resultado queda en `{datos}\logs\actualizacion-<versión>-<fecha>.log`.

## Garantías de seguridad

- El payload se verifica por SHA256 antes de detener el servicio.
- El servicio no se detiene si falla cualquier comprobación previa.
- Los cambios de esquema (`db_impact_sha256`) abortan la actualización.
- Los cambios de dependencias sin wheels abortan antes de reemplazar archivos.
- El marcador impide iniciar otra actualización si la anterior quedó a medias.
- El respaldo permite volver a la versión anterior sin tocar la base ni los
  adjuntos.
- Nunca se borra `{datos}` ni `{app}\app\.venv`.

## Uso durante el desarrollo

Compilar el núcleo de consola:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1
```

Generar un payload desde el código actual (sin recompilar el frontend):

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Version 1.1.0
```

Simular contra una instalación existente:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular
```

Aplicar de verdad (requiere Administrador y una instalación con servicio):

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --aplicar
```

Para probar sin una instalación real se pueden forzar las rutas y usar un
manifiesto/payload de desarrollo:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular `
  --app-dir "C:\Program Files\ServicioComunitario\app" `
  --datos-dir "C:\ServicioComunitario\datos" `
  --manifest backend\installer\updater\.build\manifest.json `
  --payload backend\installer\updater\.build\payload.zip
```

Ejecutar las pruebas automáticas del motor (sin servicio ni administrador):

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\tests\ejecutar_pruebas.ps1
```

## Próximos pasos

1. Interfaz WinForms de un botón con progreso y resultado.
2. Generación del EXE único con payload y wheels.
3. Pruebas en una VM con una instalación previa.
4. Integración de `AppDir` y `version.json` en el `setup.exe`.
5. Publicación del procedimiento para la persona designada.
