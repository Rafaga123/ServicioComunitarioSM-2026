# Prepara el payload offline y compila setup.exe. Ejecutar en Windows con PowerShell.
# Requiere: Node/npm, Inno Setup 6 y conexión a internet solo en esta máquina de build.

param(
  [switch]$OmitirFrontend,
  [switch]$OmitirCompilacion,
  [switch]$OmitirActualizador
)

# Este script usa .NET Framework: System.Drawing/GDI+ para el icono y csc.exe
# para el ejecutable de la bandeja. PowerShell 7+ trae esas APIs reenviadas a
# ensamblados distintos y Add-Type falla con CS1069/CS0012. Si se invoca desde
# PowerShell 7 o superior, se relanza en Windows PowerShell 5.1.
if ($PSVersionTable.PSEdition -eq 'Core') {
  $powershell51 = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  if (-not (Test-Path $powershell51)) {
    throw 'Se requiere Windows PowerShell 5.1 (powershell.exe) para compilar el instalador.'
  }
  $reintento = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
  if ($OmitirFrontend) { $reintento += '-OmitirFrontend' }
  if ($OmitirCompilacion) { $reintento += '-OmitirCompilacion' }
  if ($OmitirActualizador) { $reintento += '-OmitirActualizador' }
  Write-Host 'PowerShell detectado: 7+. Relanzando en Windows PowerShell 5.1...'
  & $powershell51 @reintento
  exit $LASTEXITCODE
}

$ErrorActionPreference = 'Stop'

$InstallerDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Split-Path -Parent $InstallerDir
$RepoRoot = Split-Path -Parent $BackendDir
$PayloadDir = Join-Path $InstallerDir 'payload'
$DownloadsDir = Join-Path $InstallerDir '_downloads'
$OutputDir = Join-Path $InstallerDir 'output'
$Hashes = Get-Content (Join-Path $InstallerDir 'hashes.json') -Raw | ConvertFrom-Json

function Assert-Comando([string]$Nombre) {
  if (-not (Get-Command $Nombre -ErrorAction SilentlyContinue)) {
    throw "Falta el comando $Nombre en el PATH."
  }
}

function Get-Sha256([string]$Ruta) {
  return (Get-FileHash -Algorithm SHA256 -Path $Ruta).Hash.ToLowerInvariant()
}

function Assert-Hash([string]$Ruta, [string]$Esperado, [string]$Etiqueta) {
  $real = Get-Sha256 $Ruta
  if ($real -ne $Esperado.ToLowerInvariant()) {
    throw "Hash de $Etiqueta no coincide.`nEsperado: $Esperado`nReal: $real"
  }
  Write-Host "  SHA256 de $Etiqueta verificado."
}

function Invoke-Descarga([string]$Url, [string]$Destino, [string]$Hash, [string]$Etiqueta) {
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destino) | Out-Null
  if (-not (Test-Path $Destino)) {
    Write-Host "Descargando $Etiqueta..."
    Invoke-WebRequest -Uri $Url -OutFile $Destino -UseBasicParsing
  }
  Assert-Hash $Destino $Hash $Etiqueta
}

function New-PythonPayload {
  $pythonExe = Join-Path $PayloadDir 'python\python.exe'
  if (Test-Path $pythonExe) {
    Write-Host 'Python privado ya presente en payload\.'
    return
  }

  $info = $Hashes.python
  $instalador = Join-Path $DownloadsDir $info.file
  Invoke-Descarga $info.url $instalador $info.sha256 'Python'

  $destino = Join-Path $PayloadDir 'python'
  if (Test-Path $destino) { Remove-Item $destino -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $PayloadDir | Out-Null

  Write-Host 'Instalando Python privado (no se agrega al PATH)...'
  $argumentos = '/quiet InstallAllUsers=0 TargetDir="{0}" Include_pip=1 Include_test=0 AssociateFiles=0 Shortcuts=0 PrependPath=0 SimpleInstall=1' -f $destino
  Start-Process -FilePath $instalador -ArgumentList $argumentos -Wait -NoNewWindow

  if (-not (Test-Path $pythonExe)) {
    throw 'La instalación silenciosa de Python no dejó python.exe en payload\.'
  }
}

function New-WinSwPayload {
  $info = $Hashes.winsw
  $descarga = Join-Path $DownloadsDir $info.file
  Invoke-Descarga $info.url $descarga $info.sha256 'WinSW'
  New-Item -ItemType Directory -Force -Path $PayloadDir | Out-Null
  Copy-Item $descarga (Join-Path $PayloadDir 'WinSW.NET4.exe') -Force
}

function New-WheelsPayload {
  $pythonExe = Join-Path $PayloadDir 'python\python.exe'
  if (-not (Test-Path $pythonExe)) {
    throw 'Falta python.exe en payload\. Ejecuta primero New-PythonPayload.'
  }

  $wheels = Join-Path $PayloadDir 'wheels'
  if (Test-Path $wheels) { Remove-Item $wheels -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $wheels | Out-Null

  Write-Host 'Descargando wheels de Windows...'
  # requirements.txt es un freeze completo: --no-deps evita que pip evalúe
  # marcadores del equipo de build (por ejemplo uvloop en Linux) y deja un
  # conjunto exacto y reproducible para el equipo de destino.
  & $pythonExe -m pip download --no-deps `
    --platform win_amd64 --python-version 311 `
    --implementation cp --abi cp311 --only-binary=:all: `
    -r (Join-Path $BackendDir 'requirements.txt') `
    -d $wheels
  if ($LASTEXITCODE -ne 0) { throw 'pip download falló.' }
}

function New-Icono {
  Add-Type -AssemblyName System.Drawing
  $origen = Join-Path $BackendDir 'app\assets\logo_santa_marta_grande.png'
  $destino = Join-Path $PayloadDir 'logo_santa_marta.ico'
  if (-not (Test-Path $origen)) { throw "Falta el logo: $origen" }
  New-Item -ItemType Directory -Force -Path $PayloadDir | Out-Null

  Add-Type -Path (Join-Path $InstallerDir 'tools\Icono.cs') `
    -ReferencedAssemblies System.Drawing -ErrorAction Stop
  [ServicioComunitario.Icono]::Convertir($origen, $destino)

  # Validamos que el ICO se pueda abrir antes de usarlo en csc y en ISCC.
  $ico = New-Object System.Drawing.Icon($destino)
  try { $tamano = "$($ico.Width)x$($ico.Height)" }
  finally { $ico.Dispose() }
  Write-Host "Icono generado: $destino ($tamano, $([math]::Round((Get-Item $destino).Length/1KB,1)) KB)"
}

function New-BandejaExe {
  $destino = Join-Path $PayloadDir 'ServicioComunitarioBandeja.exe'
  $codigo = Join-Path $InstallerDir 'tools\Bandeja.cs'
  $ico = Join-Path $PayloadDir 'logo_santa_marta.ico'
  if (-not (Test-Path $codigo)) {
    throw "Falta el código fuente de la bandeja: $codigo"
  }

  # Windows incluye .NET Framework 4.x; si por alguna razón no está, el .iss
  # usa bandeja.ps1 como alternativa.
  $csc = @(
    "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "$env:WINDIR\Microsoft.NET\Framework\v4.0.30319\csc.exe"
  ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

  if (-not $csc) {
    Write-Host 'No hay csc de .NET Framework; se usará bandeja.ps1.'
    if (Test-Path $destino) { Remove-Item $destino -Force }
    return
  }

  $argumentos = @('/nologo', '/target:winexe', "/out:`"$destino`"",
    '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:System.ServiceProcess.dll')
  if (Test-Path $ico) { $argumentos += "/win32icon:`"$ico`"" }
  $argumentos += "`"$codigo`""
  & $csc @argumentos
  if ($LASTEXITCODE -ne 0 -or -not (Test-Path $destino)) {
    throw 'No se pudo compilar el icono de bandeja.'
  }
  Write-Host "Bandeja compilada: $destino"
}

function New-FrontendBuild {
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
  finally { Pop-Location }

  $static = Join-Path $BackendDir 'app\static'
  if (Test-Path $static) { Remove-Item $static -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $static | Out-Null
  Copy-Item (Join-Path $frontend 'dist\*') $static -Recurse -Force
  Write-Host "SPA copiada a $static"
}

function Find-Iscc {
  $comando = Get-Command iscc -ErrorAction SilentlyContinue
  if ($comando) { return $comando.Source }

  $candidatos = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe"
  )
  foreach ($candidato in $candidatos) {
    if ($candidato -and (Test-Path $candidato)) { return $candidato }
  }
  return $null
}

function Install-InnoSetup {
  $info = $Hashes.inno
  Write-Host "No se encontró ISCC.exe; instalando Inno Setup $($info.version)..."

  $winget = Get-Command winget -ErrorAction SilentlyContinue
  if ($winget) {
    Write-Host 'Probando con winget...'
    & $winget.Source install --id JRSoftware.InnoSetup --exact `
      --version $info.version --accept-package-agreements --accept-source-agreements `
      | Out-Host
    $encontrado = Find-Iscc
    if ($encontrado) { return $encontrado }
    Write-Host 'winget no dejó ISCC.exe visible; probando el instalador directo...'
  }

  $descarga = Join-Path $DownloadsDir $info.file
  Invoke-Descarga $info.url $descarga $info.sha256 'Inno Setup'
  Start-Process -FilePath $descarga `
    -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-' `
    -Wait -NoNewWindow

  $encontrado = Find-Iscc
  if (-not $encontrado) {
    throw 'No se pudo instalar Inno Setup. Instalalo manualmente o agregá iscc al PATH.'
  }
  return $encontrado
}

function Get-Iscc {
  $encontrado = Find-Iscc
  if ($encontrado) { return $encontrado }
  return Install-InnoSetup
}

function Limpiar-PyCache {
  $codigo = @((Join-Path $BackendDir 'app'), (Join-Path $BackendDir 'scripts'))
  Get-ChildItem -Path $codigo -Recurse -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -eq '__pycache__' } |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
  Get-ChildItem -Path $codigo -Recurse -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -in '.pyc', '.pyo' } |
    Remove-Item -Force -ErrorAction SilentlyContinue
}

function Assert-Payload {
  # El .iss usa la bandeja y el icono con "skipifsourcedoesntexist": si faltan,
  # el setup compila pero pierde el icono de bandeja y el logo. Avisamos fuerte
  # para que no pase inadvertido (fue el origen del error de compilación previo).
  $bandeja = Join-Path $PayloadDir 'ServicioComunitarioBandeja.exe'
  if (-not (Test-Path $bandeja)) {
    Write-Warning 'No se generó payload\ServicioComunitarioBandeja.exe. El .iss usará el respaldo bandeja.ps1 (sin icono propio en la bandeja).'
  }
  $icono = Join-Path $PayloadDir 'logo_santa_marta.ico'
  if (-not (Test-Path $icono)) {
    Write-Warning 'No se generó payload\logo_santa_marta.ico. Los accesos directos y el setup quedarán sin el logo institucional.'
  }
}

function Compilar-Setup {
  $iscc = Get-Iscc
  New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
  $version = (Get-Content (Join-Path $BackendDir 'VERSION') -Raw).Trim()
  $commit = ''
  try { $commit = (& git -C $RepoRoot rev-parse --short HEAD 2>$null | Out-String).Trim() } catch { }
  Write-Host "Compilando setup.exe (versión $version)..."
  & $iscc "/DAppVersion=$version" "/DAppCommit=$commit" (Join-Path $InstallerDir 'servicio-comunitario.iss')
  if ($LASTEXITCODE -ne 0) { throw 'ISCC falló.' }
  Write-Host "Listo: $(Join-Path $OutputDir 'setup.exe')"
}

function Compilar-Actualizador {
  if ($OmitirActualizador) { return }

  $version = (Get-Content (Join-Path $BackendDir 'VERSION') -Raw).Trim()
  $script = Join-Path $InstallerDir 'updater\build_updater.ps1'
  Write-Host "Compilando actualizador de un solo archivo (versión $version)..."
  & $script -ArmarPayload -OmitirFrontend -IncluirWheels -Winexe -Version $version
  if ($LASTEXITCODE -ne 0) { throw 'Falló la compilación del actualizador.' }

  $exe = Join-Path $InstallerDir "updater\output\Actualizar-ServicioComunitario-$version.exe"
  if (-not (Test-Path $exe)) {
    throw "No se generó el actualizador: $exe"
  }

  New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
  $destino = Join-Path $OutputDir "Actualizar-ServicioComunitario-$version.exe"
  Copy-Item $exe $destino -Force
  Write-Host "Listo: $destino"
}

Write-Host '== Fase B: payload e instalador =='
if (-not $OmitirFrontend) { New-FrontendBuild }
New-PythonPayload
New-WinSwPayload
New-WheelsPayload
New-Icono
New-BandejaExe
Assert-Payload
Limpiar-PyCache
if (-not $OmitirCompilacion) { Compilar-Setup }
Compilar-Actualizador
