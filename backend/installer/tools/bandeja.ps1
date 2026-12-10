param(
  [Parameter(Mandatory = $true)]
  [string]$DatosDir
)

# Icono de bandeja para controlar el servicio sin abrir services.msc.
# Se lanza desde el acceso directo en Inicio con -WindowStyle Hidden.

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$NombreServicio = 'servicio-comunitario-sm'
$rutaIcono = Join-Path $PSScriptRoot '..\app\assets\logo_santa_marta_grande.png'
$mapaBits = $null
$icono = $null

if (Test-Path $rutaIcono) {
  $mapaBits = [System.Drawing.Bitmap]::FromFile($rutaIcono)
  $icono = [System.Drawing.Icon]::FromHandle($mapaBits.GetHicon())
}
else {
  $icono = [System.Drawing.SystemIcons]::Application
}

$bandeja = New-Object System.Windows.Forms.NotifyIcon
$bandeja.Icon = $icono
$bandeja.Text = 'Servicio Comunitario SM'
$bandeja.Visible = $true

$menu = New-Object System.Windows.Forms.ContextMenuStrip

function Mostrar-Aviso([string]$Titulo, [string]$Texto, [string]$Tipo) {
  $iconoAviso = [System.Windows.Forms.ToolTipIcon]::Info
  if ($Tipo -eq 'Error') { $iconoAviso = [System.Windows.Forms.ToolTipIcon]::Error }
  $bandeja.ShowBalloonTip(2500, $Titulo, $Texto, $iconoAviso)
}

$itemAbrir = $menu.Items.Add('Abrir sistema')
$itemAbrir.add_Click({
    $archivo = Join-Path $DatosDir 'acceso.txt'
    if (Test-Path $archivo) {
      $url = (Get-Content $archivo -TotalCount 1).Trim()
      if ($url) { Start-Process $url }
    }
    else {
      Mostrar-Aviso 'Servicio Comunitario' 'No se encontró acceso.txt.' 'Error'
    }
  })

$null = $menu.Items.Add('-')

$itemDetener = $menu.Items.Add('Detener servicio')
$itemDetener.add_Click({
    try {
      Stop-Service -Name $NombreServicio -ErrorAction Stop
      Mostrar-Aviso 'Servicio Comunitario' 'Servicio detenido.' 'Info'
    }
    catch {
      Mostrar-Aviso 'Servicio Comunitario' "No se pudo detener: $($_.Exception.Message)" 'Error'
    }
  })

$itemIniciar = $menu.Items.Add('Iniciar servicio')
$itemIniciar.add_Click({
    try {
      Start-Service -Name $NombreServicio -ErrorAction Stop
      Mostrar-Aviso 'Servicio Comunitario' 'Servicio iniciado.' 'Info'
    }
    catch {
      Mostrar-Aviso 'Servicio Comunitario' "No se pudo iniciar: $($_.Exception.Message)" 'Error'
    }
  })

$null = $menu.Items.Add('-')

$itemSalir = $menu.Items.Add('Salir')
$itemSalir.add_Click({
    try { Stop-Service -Name $NombreServicio -ErrorAction SilentlyContinue } catch { }
    $bandeja.Visible = $false
    $bandeja.Dispose()
    if ($mapaBits) { $mapaBits.Dispose() }
    [System.Windows.Forms.Application]::Exit()
  })

$bandeja.ContextMenuStrip = $menu
[System.Windows.Forms.Application]::Run()
