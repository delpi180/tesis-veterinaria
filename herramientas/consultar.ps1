# Abre la base local de la demo para hacer consultas SQL. Solo lectura: no puede cambiar ni borrar datos.
# Con un archivo, ejecuta todas sus consultas:  herramientas\consultar.ps1 consultas.sql
param([string]$Archivo)

& "$PSScriptRoot\base-local.ps1"
chcp.com 65001 | Out-Null   # UTF-8: sin esto la consola de Windows muestra mal tildes y eñes
$env:PGCLIENTENCODING = 'UTF8'
$env:LC_MESSAGES = 'C'
$env:PAGER = ''
$env:PGOPTIONS = '-c default_transaction_read_only=on'
$psql = "$env:USERPROFILE\pg16\pgsql\bin\psql.exe"
$conexion = '-h', '127.0.0.1', '-p', '54330', '-U', 'postgres', '-d', 'vet_demo'
if ($Archivo) { & $psql @conexion -f $Archivo } else { & $psql @conexion }
