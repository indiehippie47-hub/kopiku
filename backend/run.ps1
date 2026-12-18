# Run the KopiKu FastAPI backend so that it is reachable from other devices.
# Binds to 0.0.0.0 (all interfaces), not just 127.0.0.1.
#
# Sebelum uvicorn dijalankan, script ini memastikan PostgreSQL portable
# (folder `.postgres/`) sudah hidup. Dulu backend bisa berhenti dengan
# "Application startup failed. Exiting." hanya karena database belum siap,
# sehingga daftar warkop kosong di browser sampai backend direstart manual.
#
# Usage (from backend/):
#   .\run.ps1
#   .\run.ps1 -Port 8000
#   .\run.ps1 -NoReload
param(
    [int]$Port = 8000,
    [string]$HostAddress = '0.0.0.0',
    [switch]$NoReload
)

$ErrorActionPreference = 'Stop'
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) {
    $Python = 'python'
}

function Test-PortOpen([int]$PortNumber) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $client.Connect('127.0.0.1', $PortNumber)
        return $client.Connected
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

# --- Cek port API: pesan jelas, bukan error uvicorn yang membingungkan ------
if (Test-PortOpen $Port) {
    $owner = (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1).OwningProcess
    Write-Host "Port $Port sudah dipakai (PID $owner). Backend mungkin sudah jalan, atau hentikan proses itu dulu."
    exit 1
}

# --- Pastikan database siap sebelum backend start ---------------------------
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DbPort = 5432
$DbIsSqlite = $false
$EnvFile = Join-Path $PSScriptRoot '.env'
if (Test-Path $EnvFile) {
    $dbLine = Select-String -Path $EnvFile -Pattern '^\s*DATABASE_URL\s*=' | Select-Object -First 1
    if ($dbLine) {
        if ($dbLine.Line -match 'sqlite') {
            $DbIsSqlite = $true
        } elseif ($dbLine.Line -match '@[^:/]+:(\d+)') {
            $DbPort = [int]$Matches[1]
        }
    }
}

$PgRoot = Join-Path $ProjectRoot '.postgres'
$PgCtl = Join-Path $PgRoot 'pgsql\bin\pg_ctl.exe'
if (-not $DbIsSqlite -and (Test-Path $PgCtl) -and -not (Test-PortOpen $DbPort)) {
    Write-Host "PostgreSQL belum jalan, menyalakan (setara .\db.ps1 start)..."
    # Jangan di-pipe (`| Out-Host`): proses postgres mewarisi handle output
    # sehingga pipeline tidak pernah selesai dan uvicorn tidak pernah start.
    & $PgCtl -D (Join-Path $PgRoot 'data') -l (Join-Path $PgRoot 'postgres.log') start
    for ($i = 0; $i -lt 60 -and -not (Test-PortOpen $DbPort); $i++) {
        Start-Sleep -Milliseconds 500
    }
    if (-not (Test-PortOpen $DbPort)) {
        Write-Host "PostgreSQL tidak merespons di port $DbPort. Cek .postgres\postgres.log lalu jalankan .\db.ps1 status."
        exit 1
    }
    Write-Host "PostgreSQL siap di port $DbPort."
}

$uvicornArgs = @('-m', 'uvicorn', 'app.main:app', '--host', $HostAddress, '--port', "$Port")
if (-not $NoReload) {
    $uvicornArgs += '--reload'
}

Write-Host "KopiKu API -> http://${HostAddress}:${Port} (docs: /docs)"
& $Python @uvicornArgs
