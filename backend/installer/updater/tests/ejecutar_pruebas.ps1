# Compila y ejecuta las pruebas del motor del actualizador. No necesita
# servicio de Windows, PostgreSQL ni permisos de administrador.
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File backend\installer\updater\tests\ejecutar_pruebas.ps1

if ($PSVersionTable.PSEdition -eq 'Core') {
  $powershell51 = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  if (-not (Test-Path $powershell51)) {
    throw 'Se requiere Windows PowerShell 5.1 (powershell.exe) para compilar las pruebas.'
  }
  & $powershell51 -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath
  exit $LASTEXITCODE
}

$ErrorActionPreference = 'Stop'

$TestsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UpdaterDir = Split-Path -Parent $TestsDir
$BuildDir = Join-Path $TestsDir '.build'
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null

function Find-Csc {
  $candidatos = @(
    "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "$env:WINDIR\Microsoft.NET\Framework\v4.0.30319\csc.exe"
  )
  foreach ($candidato in $candidatos) {
    if ($candidato -and (Test-Path $candidato)) { return $candidato }
  }
  throw 'No se encontró csc.exe de .NET Framework 4.x.'
}

$fuentes = @(Get-ChildItem -Path $UpdaterDir -Filter '*.cs' -File |
  Where-Object { $_.Name -ne 'Programa.cs' -and $_.Name -ne 'Interfaz.cs' } |
  Sort-Object Name |
  ForEach-Object { $_.FullName })
if ($fuentes.Count -eq 0) { throw 'No hay archivos .cs del actualizador.' }

$salida = Join-Path $BuildDir 'PruebasActualizador.exe'
$csc = Find-Csc
$argumentos = @(
  '/nologo',
  '/target:exe',
  '/main:TestHarness',
  "/out:`"$salida`"",
  '/r:System.Runtime.Serialization.dll',
  '/r:System.ServiceProcess.dll',
  '/r:System.IO.Compression.dll',
  '/r:System.IO.Compression.FileSystem.dll',
  (Join-Path $TestsDir 'ProgramaPruebas.cs')
) + $fuentes

Write-Host 'Compilando pruebas del actualizador...'
& $csc @argumentos
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $salida)) {
  throw 'No se pudieron compilar las pruebas.'
}

Write-Host 'Ejecutando pruebas...'
$payload = Join-Path $UpdaterDir '.build\payload.zip'
$manifiesto = Join-Path $UpdaterDir '.build\manifest.json'
$argumentosPrueba = @()
if ((Test-Path $payload) -and (Test-Path $manifiesto)) {
  $argumentosPrueba = @($payload, $manifiesto)
  Write-Host 'Se probará también con el payload real generado.'
}
else {
  Write-Host 'Sin payload real generado: se omiten las pruebas con el paquete completo.'
}

& $salida @argumentosPrueba
if ($LASTEXITCODE -ne 0) {
  throw "Las pruebas fallaron (código $LASTEXITCODE)."
}
