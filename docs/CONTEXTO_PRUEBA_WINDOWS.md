# Contexto para probar en Windows

Documento de traspaso para el agente de OpenCode en la PC con Windows.
Resume los cambios hechos en el repositorio y cómo probarlos.

> Los cambios ya están commiteados en la rama `backend-dev`. En la PC con
> Windows hay que actualizar el repositorio (`git pull`) o copiar los archivos
> indicados antes de probar.

## 1. Problema original

Al ejecutar el cargador de nóminas desde el pendrive apareció:

```text
File "C:\Program Files\ServicioComunitario\app\scripts\cargar_datos_produccion.py", line 24
    from app.models.session import create_db_tables, engine
ModuleNotFoundError: No module named 'app'
```

### Causa

El instalador deja el paquete `app` así:

```text
C:\Program Files\ServicioComunitario\        <- padre
└── app\                                     <- ESTE es el paquete "app"
    ├── main.py
    ├── servicio.py
    ├── .venv\Scripts\python.exe
    └── scripts\cargar_datos_produccion.py
```

El `.cmd` anterior ejecutaba:

```bat
cd /d "C:\Program Files\ServicioComunitario\app"
python -m scripts.cargar_datos_produccion
```

Eso carga el script **instalado** (versión vieja). Desde esa carpeta `scripts`
sí es importable, pero `app` no: para importar `app` hace falta que el padre
`C:\Program Files\ServicioComunitario` esté en `sys.path`.

El servicio funciona porque `app/servicio.py` agrega ese padre manualmente
(`PADRE_APP`). El script de carga instalado no lo hacía.

## 2. Cambios hechos

| Archivo | Cambio |
| --- | --- |
| `backend/scripts/cargar_nominas_usb.cmd` | Ejecuta el `cargar_datos_produccion.py` que está junto al `.cmd`, con `--app-dir "%APP%"`, en vez de `-m scripts.cargar_datos_produccion`. |
| `backend/scripts/cargar_datos_produccion.py` | Se agregó `_bootstrap_app()` y el argumento `--app-dir` para que funcione desde el layout instalado. |
| `backend/installer/tools/abrir.cmd` | Inicia el servicio si está detenido, espera a que esté `Running` y luego abre la URL. También relanza el icono de bandeja si no está corriendo. |
| `docs/DESPLIEGUE.md` | Documenta el nuevo comportamiento del `.cmd` y del acceso directo. |
| `.gitattributes` | Fuerza CRLF en `*.cmd`/`*.bat` para que Windows los reciba correctamente. |
| `backend/scripts/cargar_datos_prueba.py` | Trae `--limpiar` y `--si` para resetear la base de pruebas. |
| `backend/tests/test_cargador_datos.py` | Pruebas del vaciado de tablas. |

Verificación hecha en Linux:

```text
102 passed, 4 skipped
```

También se verificó que el bootstrap agrega correctamente el padre y la carpeta
`app` en un layout instalado simulado.

## 3. Prueba del cargador desde el pendrive

### Archivos en el pendrive

```text
PENDRIVE\
├── cargar_nominas_usb.cmd
├── cargar_datos_produccion.py   <- autocontenido, con _bootstrap_app
└── nominas\
    ├── 00_todo_seed.sql
    └── horarios_liceo_2026.json
```

### Pasos

1. Copiar el nuevo `backend/scripts/cargar_nominas_usb.cmd` a la raíz del
   pendrive (sobrescribiendo el anterior).
2. Ejecutarlo con la cuenta del instalador o como administrador.
3. Escribir `SI` cuando pida confirmación.
4. Revisar el log:

```text
C:\ServicioComunitario\datos\logs\carga_nominas.log
```

### Resultado esperado

- No aparece `ModuleNotFoundError: No module named 'app'`.
- Al final del log se lee `Carga finalizada.`; la consola del `.cmd` agrega
  `Carga finalizada correctamente.`
- El `.cmd` muestra el resumen de la carga (catálogo, SQL, horarios, docentes).

### Prueba rápida del bootstrap (sin cargar datos)

```bat
set "SERVICIO_ENV_FILE=C:\ServicioComunitario\datos\.env"
"C:\Program Files\ServicioComunitario\app\.venv\Scripts\python.exe" "RUTA_DEL_PENDRIVE\cargar_datos_produccion.py" --app-dir "C:\Program Files\ServicioComunitario\app" --help
```

`SERVICIO_ENV_FILE` es necesario incluso para `--help`: al importar la app se
valida el `.env` (por ejemplo `SECRET_KEY`).

Si imprime `--sql`, `--json`, `--app-dir`, etc. sin error, el bootstrap funciona.

### Si vuelve a fallar

- Confirmar que el `cargar_datos_produccion.py` del pendrive tiene
  `_bootstrap_app()` y `--app-dir`. No debe ser una versión vieja.
- **No** ejecutar `python -m scripts.cargar_datos_produccion` desde
  `C:\Program Files\ServicioComunitario\app`.
- Revisar el log completo y pasarlo tal cual.

## 4. Prueba del acceso directo del escritorio

### Problema original

En la bandeja, **Salir** detiene el servicio de Windows y cierra el icono.
El acceso directo anterior solo abría el navegador; no iniciaba el servicio ni
volvía a lanzar la bandeja. Por eso, después de **Salir**, el navegador abría
pero el sistema no respondía.

### Pasos

1. Copiar el nuevo `backend/installer/tools/abrir.cmd` a:

```text
C:\Program Files\ServicioComunitario\tools\abrir.cmd
```

   Requiere permisos de administrador. Alternativa: reconstruir `setup.exe`
   para que lo instale.

2. En la bandeja, elegir **Salir**.
3. Verificar que el servicio quedó detenido:

```powershell
Get-Service servicio-comunitario-sm
```

4. Hacer doble clic en el acceso directo **Servicio Comunitario** del escritorio.

### Resultado esperado

- El servicio vuelve a `Running`.
- El icono de bandeja reaparece.
- El navegador abre la URL de `C:\ServicioComunitario\datos\acceso.txt`.

### Si el servicio no inicia desde el acceso directo

Los permisos de inicio/parada se configuran en la instalación con
`tools\permisos_servicio.ps1`. Para reaplicarlos como administrador:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Program Files\ServicioComunitario\tools\permisos_servicio.ps1"
```

## 5. Notas importantes

- El `.cmd` del pendrive usa el `.venv` y el código instalados; **no crea
  usuarios de prueba** ni borra el esquema.
- El `cargar_datos_produccion.py` del repo ahora tiene bootstrap, pero ese
  cambio se incorporará a la instalación cuando se reconstruya `setup.exe`.
  Para la prueba inmediata del pendrive no hace falta recompilar: el script
  autocontenido del pendrive ya lo tiene.
- El `abrir.cmd` corregido también se incorporará a la instalación al
  reconstruir `setup.exe`; para la PC de prueba se puede copiar manualmente a
  `tools\`.
- El pendrive no fue modificado en la sesión de desarrollo. Hay que copiar el
  `.cmd` nuevo.
- Los `.cmd` deben conservar CRLF. El repo incluye `.gitattributes` para eso.

## 6. Checklist de prueba

- [ ] Copiar `cargar_nominas_usb.cmd` al pendrive.
- [ ] Ejecutar con la cuenta del instalador/administrador.
- [ ] Confirmar con `SI`.
- [ ] Verificar que el log no tenga `ModuleNotFoundError`.
- [ ] Verificar en el log `Carga finalizada.` (la consola muestra
      `Carga finalizada correctamente.`).
- [ ] Copiar `abrir.cmd` a `C:\Program Files\ServicioComunitario\tools\`
      (o reconstruir `setup.exe`).
- [ ] Desde la bandeja, elegir **Salir**.
- [ ] Abrir el acceso directo del escritorio.
- [ ] Verificar que el servicio vuelve a `Running`.
- [ ] Verificar que reaparece la bandeja.
- [ ] Verificar que el navegador abre el sistema.

## 7. Referencias

- `backend/scripts/cargar_nominas_usb.cmd`
- `backend/scripts/cargar_datos_produccion.py`
- `backend/installer/tools/abrir.cmd`
- `docs/DESPLIEGUE.md`
