# Da al grupo Usuarios permiso para iniciar/detener el servicio desde el
# icono de bandeja, sin pedir elevación en cada clic.
# Se ejecuta en ssPostInstall, después de que WinSW instala el servicio.

$ErrorActionPreference = 'Stop'
$Servicio = 'servicio-comunitario-sm'
$sidUsuarios = 'S-1-5-32-545'

$sd = (& sc.exe sdshow $Servicio | Out-String).Trim()
if (-not $sd -or $sd -notmatch '^D:') {
  Write-Warning 'No se pudo leer el descriptor de seguridad del servicio.'
  exit 0
}

# Insertamos RPWP (SERVICE_START / SERVICE_STOP) en la sección D: antes de S:.
$partes = $sd -split 'S:', 2
$dacl = $partes[0].TrimEnd()
$resto = if ($partes.Count -gt 1) { 'S:' + $partes[1].TrimEnd() } else { '' }
$ace = "(A;;RPWP;;;$sidUsuarios)"

if ($dacl -notlike "*$sidUsuarios*") {
  $nuevo = $dacl + $ace + $resto
  & sc.exe sdset $Servicio $nuevo | Out-Null
  if ($LASTEXITCODE -ne 0) {
    Write-Warning 'No se pudieron aplicar los permisos de control del servicio.'
  }
}
