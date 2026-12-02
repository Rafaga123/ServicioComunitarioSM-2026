@echo off
setlocal EnableExtensions
chcp 65001 >nul

REM ============================================================
REM  Cargar nominas en la base de datos de produccion
REM ============================================================
REM
REM  USO RECOMENDADO
REM    1. Copiar este archivo al pendrive, en la misma carpeta
REM       que la carpeta "nominas" (junto a 00_todo_seed.sql
REM       y horarios_liceo_2026.json).
REM    2. Ejecutarlo con la cuenta del instalador o como
REM       administrador. El .env de produccion solo lo pueden
REM       leer esas cuentas.
REM    3. Confirmar escribiendo SI.
REM
REM  Tambien se pueden arrastrar el SQL y el JSON sobre este
REM  archivo. Si no se arrastra nada, usa:
REM    %~dp0nominas\00_todo_seed.sql
REM    %~dp0nominas\horarios_liceo_2026.json
REM
REM  IMPORTANTE
REM    - Este cargador ejecuta el "cargar_datos_produccion.py" que
REM      esta junto a este .cmd, con el Python de la instalacion.
REM      NO crea los usuarios de prueba.
REM    - No usa --recrear-tablas ni borra el esquema.
REM    - El "cargar_datos_produccion.py" del pendrive debe ser el
REM      autocontenido (el que trae _bootstrap_app) o el del repo
REM      con bootstrap. Si es una version vieja, fallara con
REM      "No module named 'app'".
REM    - Si la instalacion no esta en la ruta por defecto,
REM      definir SERVICIO_APP_DIR antes de ejecutarlo, por
REM      ejemplo:
REM        set "SERVICIO_APP_DIR=D:\Program Files\ServicioComunitario\app"
REM
REM ============================================================

if not defined SERVICIO_APP_DIR set "SERVICIO_APP_DIR=C:\Program Files\ServicioComunitario\app"
set "APP=%SERVICIO_APP_DIR%"
set "PY=%APP%\.venv\Scripts\python.exe"

if not exist "%PY%" (
  echo No se encontro el Python instalado en:
  echo   %PY%
  echo.
  echo Si Servicio Comunitario esta en otra carpeta, define
  echo SERVICIO_APP_DIR antes de ejecutar este archivo.
  pause
  exit /b 1
)

REM La carpeta de datos puede haberse cambiado en el instalador.
set "DATOS=C:\ServicioComunitario\datos"
for /f "tokens=1,2,*" %%A in ('reg query "HKLM\SOFTWARE\ServicioComunitario" /v DataDir /reg:64 2^>nul') do (
  if /I "%%A"=="DataDir" set "DATOS=%%C"
)
set "SERVICIO_ENV_FILE=%DATOS%\.env"

if not exist "%SERVICIO_ENV_FILE%" (
  echo No se encontro el archivo de configuracion:
  echo   %SERVICIO_ENV_FILE%
  pause
  exit /b 1
)

findstr /B /C:"SECRET_KEY=" "%SERVICIO_ENV_FILE%" >nul 2>&1
if errorlevel 1 (
  echo No se pudo leer el .env de produccion:
  echo   %SERVICIO_ENV_FILE%
  echo.
  echo Ejecuta con la cuenta del instalador o como administrador.
  pause
  exit /b 1
)

REM Si se arrastran archivos, se detectan por extension. Si no,
REM se usan los que estan junto a este .cmd.
set "SQL="
set "JSON="
if /I "%~x1"==".json" (
  set "JSON=%~1"
) else if not "%~1"=="" (
  set "SQL=%~1"
)
if /I "%~x2"==".json" (
  set "JSON=%~2"
) else if not "%~2"=="" (
  set "SQL=%~2"
)
if not defined SQL set "SQL=%~dp0nominas\00_todo_seed.sql"
if not defined JSON set "JSON=%~dp0nominas\horarios_liceo_2026.json"

if not exist "%SQL%" (
  echo No se encontro el SQL:
  echo   %SQL%
  pause
  exit /b 1
)
if not exist "%JSON%" (
  echo No se encontro el JSON:
  echo   %JSON%
  pause
  exit /b 1
)

REM El log va a datos\logs. Si esa carpeta no es escribible por
REM el usuario actual, se usa la carpeta temporal.
set "LOG=%DATOS%\logs\carga_nominas.log"
if not exist "%DATOS%\logs" mkdir "%DATOS%\logs" 2>nul
(> "%LOG%" echo.) 2>nul
if errorlevel 1 set "LOG=%TEMP%\carga_nominas.log"

echo.
echo Se cargaran las nominas en la base configurada en:
echo   %SERVICIO_ENV_FILE%
echo.
echo Archivos:
echo   SQL:  %SQL%
echo   JSON: %JSON%
echo.
echo Este cargador NO crea usuarios de prueba.
set /p "CONFIRMAR=Escriba SI para continuar: "
if /I not "%CONFIRMAR%"=="SI" (
  echo Cancelado.
  exit /b 0
)

cd /d "%APP%"
if errorlevel 1 (
  echo No se pudo entrar en la carpeta de la aplicacion:
  echo   %APP%
  pause
  exit /b 1
)

set "PYTHONPATH="
set "PYTHONHOME="
set "PYTHONIOENCODING=utf-8"

REM Ejecutamos el script que esta junto a este .cmd (el del pendrive), no el
REM modulo instalado. El instalador deja el paquete "app" en "...\app", asi
REM que --app-dir le indica al bootstrap donde encontrar su padre.
"%PY%" "%~dp0cargar_datos_produccion.py" --app-dir "%APP%" --sql "%SQL%" --json "%JSON%" > "%LOG%" 2>&1
set "CODIGO=%ERRORLEVEL%"

echo.
type "%LOG%"
echo.
if "%CODIGO%"=="0" (
  echo Carga finalizada correctamente.
) else (
  echo ERROR: la carga termino con codigo %CODIGO%.
  echo Revisa el log: %LOG%
)

pause
endlocal & exit /b %CODIGO%
