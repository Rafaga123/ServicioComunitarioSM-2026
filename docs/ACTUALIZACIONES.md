# Actualizaciones del sistema

Este documento describe el actualizador pensado para la PC de la institución.
El `setup.exe` sigue siendo el instalador completo; el actualizador es un
artefacto aparte que reemplaza código y SPA sin tocar la base de datos, el
`.env`, el administrador, Tailscale ni los archivos adjuntos.

> **Estado (2026-12-14):** el actualizador ya detecta la instalación, verifica
> todo antes de tocar nada, respalda, aplica el payload y hace rollback
> automático. Tiene una interfaz de un botón y se empaqueta como un único EXE
> con manifiesto y payload embebidos. Falta probarlo sobre una instalación real
> con servicio de Windows (VM) antes de distribuirlo.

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

1. `HKLM\Software\ServicioComunitario\AppDir` (el instalador lo escribe).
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

## Uso en la institución

La persona designada recibe un solo archivo, por ejemplo
`Actualizar-ServicioComunitario-1.1.0.exe`, y hace esto:

1. Doble clic en el archivo y aceptar el aviso de SmartScreen
   (*Más información → Ejecutar de todas formas*).
2. Aceptar el pedido de permisos de administrador (UAC).
3. Esperar a que la ventana muestre **Listo para actualizar**.
4. Pulsar **Actualizar** y confirmar.
5. Esperar el mensaje de actualización completada.

La ventana muestra el detalle de cada comprobación y una barra de progreso
mientras trabaja. Si algo no está en orden, el botón cambia a **Revisar de
nuevo** y se explican los errores; no se modificó nada.

El registro completo queda en `{datos}\logs\actualizacion-<versión>-<fecha>.log`
y se puede abrir con **Ver registro**.

## Uso durante el desarrollo

Compilar el núcleo de consola:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1
```

Generar un payload desde el código actual (sin recompilar el frontend) y el EXE
con manifiesto y payload embebidos:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1 `
  -ArmarPayload -OmitirFrontend -Winexe -Version 1.1.0
```

Para incluir los wheels offline (necesario si cambian las dependencias) agregar
`-IncluirWheels`. La compilación completa de release lo hace sola:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\build_release.ps1
```

Eso deja en `backend\installer\output` tanto `setup.exe` como
`Actualizar-ServicioComunitario-<versión>.exe`.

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

Si existe `backend\installer\updater\.build\payload.zip`, las pruebas usan también
el paquete real y cubren:

1. Actualización exitosa con reemplazo de código y `version.json`.
2. Rollback automático cuando falla el health check.
3. Rollback cuando cambian las dependencias y faltan los wheels.
4. Rechazo si quedó un marcador de actualización pendiente.
5. Rechazo si el payload fue alterado (SHA256 distinto al manifiesto).
6. Aplicación del payload real completo (SPA incluida) conservando `.venv`,
   el XML del servicio, el `.env`, `version.json` anterior y los adjuntos.
7. Cambio de dependencias instalando el entorno nuevo desde los wheels offline
   reales (requiere Python 3.11 local; si no está, la prueba se omite).

Estas pruebas no reemplazan la verificación del servicio de Windows real ni del
health check por Tailscale: eso se confirma en la VM o en la PC de la institución.

## Próximos pasos

1. Probar el EXE completo en una VM con una instalación previa y servicio real.
2. Verificar el rollback en la VM forzando un fallo de salud.
3. Publicar el procedimiento para la persona designada.
4. Firmar digitalmente el EXE más adelante, si se consigue un certificado.
