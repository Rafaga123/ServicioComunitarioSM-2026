# Actualizaciones del sistema

Este documento describe el actualizador pensado para la PC de la institución.
El `setup.exe` sigue siendo el instalador completo; el actualizador es un
artefacto aparte que reemplaza código y SPA sin tocar la base de datos, el
`.env`, el administrador, Tailscale ni los archivos adjuntos.

> **Estado (2026-12-14):** en desarrollo. Esta primera etapa solo detecta la
> instalación y simula las comprobaciones previas. Todavía no reemplaza
> archivos ni se distribuye a la institución.

## Regla principal

Una actualización normal **no toca la base de datos**. Si el paquete cambia los
modelos, las migraciones o la semilla, el actualizador se detiene y avisa que
hace falta un procedimiento aparte con respaldo y prueba previa.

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

## Flujo previsto

1. Verificar paquete y manifiesto.
2. Detectar instalación, datos y servicio.
3. Ejecutar comprobaciones previas completas.
4. Respaldar código, `static`, `.env` y `version.json`.
5. Detener el servicio.
6. Reemplazar el contenido de `{app}\app` sin tocar `.venv`.
7. Instalar dependencias solo si cambió `requirements.txt`.
8. Arrancar el servicio.
9. Verificar `/health` con reintentos.
10. Escribir `version.json` en la carpeta de datos.
11. Si algo falla, restaurar el respaldo y volver a arrancar.

## Uso durante el desarrollo

Compilar el núcleo de consola:

```powershell
powershell -ExecutionPolicy Bypass -File backend\installer\updater\build_updater.ps1
```

Simular contra una instalación existente:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular
```

Para probar sin una instalación real se pueden forzar las rutas:

```powershell
backend\installer\updater\output\ActualizadorConsola.exe --simular `
  --app-dir "C:\Program Files\ServicioComunitario\app" `
  --datos-dir "C:\ServicioComunitario\datos"
```

## Próximos pasos

1. Respaldo, reemplazo atómico y rollback.
2. Interfaz WinForms de un botón.
3. Generación del EXE único con payload y wheels.
4. Pruebas en una VM con una instalación previa.
5. Integración de `AppDir` y `version.json` en el `setup.exe`.
