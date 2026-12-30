# Enciende la base de datos local de la demo (puerto 54330) si no está encendida.
# Va en un proceso oculto propio: si se cierra la ventana que la pidió, sigue encendida.
param([switch]$Apagar)

$bin = "$env:USERPROFILE\pg16\pgsql\bin"
$datos = "$env:USERPROFILE\pg-vetia"

function Test-Base { & "$bin\pg_isready.exe" -q -h 127.0.0.1 -p 54330; return $LASTEXITCODE -eq 0 }

if ($Apagar) {
  & "$bin\pg_ctl.exe" -D $datos stop -m fast -w | Out-Null
  Write-Host 'Base local apagada.'
  exit 0
}
if (Test-Base) { Write-Host 'Base local: ya estaba encendida.'; exit 0 }

$opciones = "-D `"$datos`" -o `"-p 54330 -h 127.0.0.1`" -l `"$datos\servidor.log`" -W start"
Start-Process -FilePath "$bin\pg_ctl.exe" -ArgumentList $opciones -WindowStyle Hidden
foreach ($i in 1..45) {
  if (Test-Base) { Write-Host 'Base local: encendida.'; exit 0 }
  Start-Sleep -Seconds 1
}
Write-Host "ERROR: la base local no arranco. Ver $datos\servidor.log"
exit 1
