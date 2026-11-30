@echo off
setlocal
set "DATOS=%~1"
if not exist "%DATOS%\acceso.txt" (
  echo No se encontro el archivo de acceso en:
  echo   %DATOS%\acceso.txt
  pause
  exit /b 1
)
for /f "usebackq delims=" %%U in ("%DATOS%\acceso.txt") do set "URL=%%U"
start "" "%URL%"
endlocal
