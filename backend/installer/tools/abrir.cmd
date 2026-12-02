@echo off
setlocal
set "DATOS=%~1"
set "SERVICIO=servicio-comunitario-sm"

if not exist "%DATOS%\acceso.txt" (
  echo No se encontro el archivo de acceso en:
  echo   %DATOS%\acceso.txt
  pause
  exit /b 1
)

REM Si el servicio se detuvo desde la bandeja ("Salir"), lo iniciamos antes
REM de abrir el navegador. Los permisos de inicio/parada ya se dieron al grupo
REM Usuarios en la instalacion, por eso no hace falta elevar.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "try { $s = Get-Service -Name '%SERVICIO%' -ErrorAction Stop; if ($s.Status -ne 'Running') { $s.Start(); $s.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(15)) } } catch { }"

REM Reabre el icono de bandeja si no esta corriendo. Es opcional, pero evita
REM que el usuario tenga que cerrar sesion para recuperarlo tras "Salir".
REM /FO CSV evita que tasklist trunque el nombre de la imagen a 25 caracteres,
REM lo que hacia que esta comprobacion nunca encontrara la bandeja abierta.
tasklist /FI "IMAGENAME eq ServicioComunitarioBandeja.exe" /FO CSV /NH 2>nul | find /I "ServicioComunitarioBandeja.exe" >nul
if errorlevel 1 if exist "%~dp0..\ServicioComunitarioBandeja.exe" (
  start "" "%~dp0..\ServicioComunitarioBandeja.exe" "%DATOS%"
)

for /f "usebackq delims=" %%U in ("%DATOS%\acceso.txt") do set "URL=%%U"
start "" "%URL%"
endlocal
