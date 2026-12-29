# UFDR Sentinel - stop the local backend listening on a port (default 8000)
# Usage:  powershell -ExecutionPolicy Bypass -File stop.ps1 [-Port 8000]
# Only stops the process on that port when its command line looks like uvicorn/app.main.
param([int]$Port = 8000)
$ErrorActionPreference = "Stop"

$conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $conns) {
    Write-Host "Nothing is listening on port $Port. UFDR Sentinel is not running there."
    exit 0
}
$pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $pids) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $procId" -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if ($proc.CommandLine -match "uvicorn" -and $proc.CommandLine -match "app\.main") {
        Write-Host "Stopping UFDR Sentinel (PID $procId)..."
        Stop-Process -Id $procId
    } else {
        Write-Host "Port $Port is used by PID $procId ($($proc.Name)), which does not look like UFDR Sentinel. Not stopping it." -ForegroundColor Yellow
        Write-Host "Command line: $($proc.CommandLine)"
    }
}
