# Daily run for Windows: opens the SSH tunnel, runs the collector, closes the tunnel.
# Needs VPS_SSH=user@your-vps-ip in collector\.env and SSH key login (installation guide, B7).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$line = Get-Content .env | Where-Object { $_ -match '^VPS_SSH=' } | Select-Object -First 1
$vps = if ($line) { ($line -replace '^VPS_SSH=', '').Trim().Trim('"', "'") } else { '' }
if (-not $vps) { throw 'VPS_SSH is missing in collector\.env' }

$tunnel = Start-Process ssh -PassThru -WindowStyle Hidden -ArgumentList @(
    '-N', '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30',
    '-L', '5678:127.0.0.1:5678', $vps
)
try {
    Start-Sleep -Seconds 5
    & .\.venv\Scripts\python.exe collect.py @args
}
finally {
    Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue
}
