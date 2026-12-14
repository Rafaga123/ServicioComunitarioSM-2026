# Compila el núcleo del actualizador con el manifiesto (y opcionalmente el
# payload) embebido. En esta etapa genera un EXE de consola para probar la
# detección y las comprobaciones previas sin tocar la instalación.
#
# Ejemplos:
#   .\build_updater.ps1
#   .\build_updater.ps1 -Payload .\payload.zip -IncluirWheels
#   .\build_updater.ps1 -Winexe

param(
  [string]$Manifiesto,
  [string]$Payload,
  [string]$Salida,
  [string]$Version,
  [string]$MinVersion = '1.0.0',
  [switch]$IncluirWheels,
  [switch]$ArmarPayload,
  [switch]$OmitirFrontend,
  [switch]$Winexe
)

# csc de .NET Framework solo está en Windows PowerShell 5.1. Si se invoca desde
# PowerShell 7+, se relanza en powershell.exe igual que build_release.ps1.
if ($PSVersionTable.PSEdition -eq 'Core') {
  $powershell51 = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  if (-not (Test-Path $powershell51)) {
    throw 'Se requiere Windows PowerShell 5.1 (powershell.exe) para compilar el actualizador.'
  }
  $reintento = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
  if ($Manifiesto) { $reintento += @('-Manifiesto', $Manifiesto) }
  if ($Payload) { $reintento += @('-Payload', $Payload) }
  if ($Salida) { $reintento += @('-Salida', $Salida) }
  if ($Version) { $reintento += @('-Version', $Version) }
  if ($MinVersion) { $reintento += @('-MinVersion', $MinVersion) }
  if ($IncluirWheels) { $reintento += '-IncluirWheels' }
  if ($ArmarPayload) { $reintento += '-ArmarPayload' }
  if ($OmitirFrontend) { $reintento += '-OmitirFrontend' }
  if ($Winexe) { $reintento += '-Winexe' }
  & $powershell51 @reintento
  exit $LASTEXITCODE
}

$ErrorActionPreference = 'Stop'

$UpdaterDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallerDir = Split-Path -Parent $UpdaterDir
$BackendDir = Split-Path -Parent $InstallerDir
$RepoRoot = Split-Path -Parent $BackendDir
$BuildDir = Join-Path $UpdaterDir '.build'
$OutputDir = Join-Path $UpdaterDir 'output'

function Get-Sha256([string]$Ruta) {
  return (Get-FileHash -Algorithm SHA256 -Path $Ruta).Hash.ToLowerInvariant()
}

function Get-HashCombinado([string[]]$Rutas, [string]$BaseDir) {
  $sha = [System.Security.Cryptography.SHA256]::Create()
  $memoria = New-Object System.IO.MemoryStream
  try {
    foreach ($relativa in $Rutas) {
      $normalizada = $relativa.Replace('\', '/')
      $nombre = [System.Text.Encoding]::UTF8.GetBytes($normalizada + "`n")
      $memoria.Write($nombre, 0, $nombre.Length)
      $ruta = Join-Path $BaseDir $relativa
      $contenido = [System.IO.File]::ReadAllBytes($ruta)
      $memoria.Write($contenido, 0, $contenido.Length)
    }
    $memoria.Position = 0
    $hash = $sha.ComputeHash($memoria)
    return ([System.BitConverter]::ToString($hash) -replace '-', '').ToLowerInvariant()
  }
  finally {
    $memoria.Dispose()
    $sha.Dispose()
  }
}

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

function Assert-Comando([string]$Nombre) {
  if (-not (Get-Command $Nombre -ErrorAction SilentlyContinue)) {
    throw "Falta el comando $Nombre en el PATH."
  }
}

function New-FrontendBuild {
  if ($OmitirFrontend) {
    Write-Host 'Frontend: se usa la SPA que ya está en backend\app\static.'
    return
  }

  Assert-Comando 'npm'
  $frontend = Join-Path $RepoRoot 'frontend'
  Push-Location $frontend
  try {
    Write-Host 'Compilando frontend...'
    & npm ci 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'npm ci falló.' }
    & npm run build 2>&1 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'npm run build falló.' }
  }
  finally {
    Pop-Location
  }

  $static = Join-Path $BackendDir 'app\static'
  if (Test-Path $static) { Remove-Item $static -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $static | Out-Null
  Copy-Item (Join-Path $frontend 'dist\*') $static -Recurse -Force
  Write-Host "SPA copiada a $static"
}

function New-Payload {
  New-FrontendBuild

  $stage = Join-Path $BuildDir 'payload-stage'
  if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
  $stageApp = Join-Path $stage 'app'
  New-Item -ItemType Directory -Force -Path $stageApp | Out-Null

  Write-Host 'Copiando código de la aplicación al payload...'
  $null = robocopy (Join-Path $BackendDir 'app') $stageApp /E `
    /XD .venv __pycache__ .pytest_cache `
    /XF *.pyc *.pyo .env database.db
  if ($LASTEXITCODE -ge 8) { throw 'No se pudo copiar el código de la aplicación.' }

  Copy-Item (Join-Path $BackendDir 'requirements.txt') (Join-Path $stageApp 'requirements.txt') -Force

  $scriptsStage = Join-Path $stageApp 'scripts'
  New-Item -ItemType Directory -Force -Path $scriptsStage | Out-Null
  $scripts = Get-ChildItem -Path (Join-Path $BackendDir 'scripts') -Filter '*.py' -File
  if ($scripts) { Copy-Item $scripts.FullName $scriptsStage -Force }

  $configStage = Join-Path $stageApp 'installer\tools'
  New-Item -ItemType Directory -Force -Path $configStage | Out-Null
  Copy-Item (Join-Path $BackendDir 'installer\tools\configurar_instalacion.py') $configStage -Force

  $winswStage = Join-Path $stageApp 'installer\winsw'
  New-Item -ItemType Directory -Force -Path $winswStage | Out-Null
  Copy-Item (Join-Path $BackendDir 'installer\winsw\servicio-comunitario.xml') $winswStage -Force

  if (-not (Test-Path (Join-Path $stageApp 'static\index.html'))) {
    Write-Warning 'El payload no tiene static\index.html. La SPA podría no actualizarse.'
  }

  if ($IncluirWheels) {
    $wheelsOrigen = Join-Path $InstallerDir 'payload\wheels'
    if (-not (Test-Path $wheelsOrigen)) {
      throw 'No hay wheels offline. Ejecutá build_release.ps1 una vez o compilá sin -IncluirWheels.'
    }
    Write-Host 'Copiando wheels offline al payload...'
    $null = robocopy $wheelsOrigen (Join-Path $stage 'wheels') /E
    if ($LASTEXITCODE -ge 8) { throw 'No se pudieron copiar los wheels.' }
  }

  $payload = Join-Path $BuildDir 'payload.zip'
  if (Test-Path $payload) { Remove-Item $payload -Force }
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [System.IO.Compression.ZipFile]::CreateFromDirectory(
    $stage,
    $payload,
    [System.IO.Compression.CompressionLevel]::Optimal,
    $false)

  $info = Get-Item $payload
  Write-Host "Payload generado: $payload ($([math]::Round($info.Length / 1MB, 1)) MB)"
  return $payload
}

if (-not $Version) {
  $Version = (Get-Content (Join-Path $BackendDir 'VERSION') -Raw).Trim()
}
if ($Version -notmatch '^\d+\.\d+\.\d+$') {
  throw "Versión inválida: '$Version'. Usá el formato 1.2.3."
}

$commit = ''
try {
  $commit = (& git -C $RepoRoot rev-parse --short HEAD 2>$null | Out-String).Trim()
} catch {
  $commit = ''
}

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

if ($ArmarPayload) {
  $Payload = New-Payload
}

if (-not $Manifiesto) {
  $dbHash = Get-HashCombinado @(
    'models/db.py',
    'models/enums.py',
    'core/migraciones.py',
    'core/semilla.py'
  ) (Join-Path $BackendDir 'app')

  $requirementsHash = Get-Sha256 (Join-Path $BackendDir 'requirements.txt')
  $payloadHash = ''
  if ($Payload) {
    if (-not (Test-Path $Payload)) { throw "No existe el payload: $Payload" }
    $payloadHash = Get-Sha256 $Payload
  }

  $manifiestoObj = [ordered]@{
    formato = 1
    version = $Version
    commit = $commit
    fecha = (Get-Date -Format 'yyyy-MM-dd')
    min_version = $MinVersion
    python = '3.11'
    health = '/health'
    database = 'none'
    db_impact_sha256 = $dbHash
    requirements_sha256 = $requirementsHash
    env_required = @(
      'POSTGRES_USER',
      'POSTGRES_PASSWORD',
      'POSTGRES_HOST',
      'POSTGRES_PORT',
      'POSTGRES_DB',
      'SECRET_KEY',
      'STORAGE_ROOT',
      'SERVICIO_PORT'
    )
    wheels = [bool]$IncluirWheels
    payload_sha256 = $payloadHash
    notas = ''
  }

  $Manifiesto = Join-Path $BuildDir 'manifest.json'
  $json = $manifiestoObj | ConvertTo-Json -Depth 6
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  [System.IO.File]::WriteAllText($Manifiesto, $json, $utf8)
  Write-Host "Manifiesto generado: $Manifiesto"
}

if (-not (Test-Path $Manifiesto)) { throw "No existe el manifiesto: $Manifiesto" }

if (-not $Salida) {
  if ($Winexe) {
    $Salida = Join-Path $OutputDir "Actualizar-ServicioComunitario-$Version.exe"
  }
  else {
    $Salida = Join-Path $OutputDir 'ActualizadorConsola.exe'
  }
}

$fuentes = @(Get-ChildItem -Path $UpdaterDir -Filter '*.cs' -File |
  Sort-Object Name |
  ForEach-Object { $_.FullName })
if ($fuentes.Count -eq 0) { throw 'No hay archivos .cs para compilar.' }

$csc = Find-Csc
$argumentos = @(
  '/nologo',
  '/optimize+',
  $(if ($Winexe) { '/target:winexe' } else { '/target:exe' }),
  "/out:`"$Salida`"",
  $(if ($Winexe) { '/main:ServicioComunitario.Actualizador.InterfazPrograma' } else { '/main:ServicioComunitario.Actualizador.Programa' }),
  '/r:System.Runtime.Serialization.dll',
  '/r:System.ServiceProcess.dll',
  '/r:System.IO.Compression.dll',
  '/r:System.IO.Compression.FileSystem.dll',
  '/r:System.Windows.Forms.dll',
  '/r:System.Drawing.dll',
  "/resource:`"$Manifiesto`",manifest.json"
)

if ($Payload) {
  if (-not (Test-Path $Payload)) { throw "No existe el payload: $Payload" }
  $argumentos += "/resource:`"$Payload`",payload.zip"
}

if ($Winexe) {
  $appManifest = Join-Path $UpdaterDir 'app.manifest'
  if (Test-Path $appManifest) { $argumentos += "/win32manifest:`"$appManifest`"" }
  $icono = Join-Path $InstallerDir 'payload\logo_santa_marta.ico'
  if (Test-Path $icono) { $argumentos += "/win32icon:`"$icono`"" }
}

$argumentos += $fuentes

Write-Host "Compilando actualizador ($Version)..."
& $csc @argumentos
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $Salida)) {
  throw 'csc falló al compilar el actualizador.'
}

$info = Get-Item $Salida
Write-Host "Listo: $($info.FullName) ($([math]::Round($info.Length / 1KB, 1)) KB)"
