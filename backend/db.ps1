# Start/stop server PostgreSQL portable milik proyek ini.
# Contoh (dari folder backend/):
#   .\db.ps1 start
#   .\db.ps1 status
#   .\db.ps1 stop
param(
    [ValidateSet('start', 'stop', 'status', 'restart')]
    [string]$Action = 'start'
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PgRoot = Join-Path $ProjectRoot '.postgres'
$Bin = Join-Path $PgRoot 'pgsql\bin'
$Data = Join-Path $PgRoot 'data'
$Log = Join-Path $PgRoot 'postgres.log'

if (-not (Test-Path (Join-Path $Bin 'pg_ctl.exe'))) {
    throw "PostgreSQL portable tidak ditemukan di $Bin."
}

$pgCtl = Join-Path $Bin 'pg_ctl.exe'

switch ($Action) {
    'start' { & $pgCtl -D $Data -l $Log start }
    'stop' { & $pgCtl -D $Data stop -m fast }
    'restart' {
        & $pgCtl -D $Data stop -m fast
        & $pgCtl -D $Data -l $Log start
    }
    'status' { & $pgCtl -D $Data status }
}
