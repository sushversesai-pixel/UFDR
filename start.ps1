# UFDR Sentinel - Windows local start (single service: API + built frontend)
# Usage:  powershell -ExecutionPolicy Bypass -File start.ps1 [-Port 8000] [-Full] [-PublicDemo]
#   default: lightweight mode on 127.0.0.1, no external network exposure
#   -Full:   allow optional semantic model (requires setup.ps1 -Full)
#   -PublicDemo: demo mode in public environment (requires UFDR_ADMIN_PASSWORD, UFDR_VISITOR_PASSWORD, UFDR_JWT_SECRET)
param(
    [int]$Port = 8000,
    [switch]$Full,
    [switch]$PublicDemo
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
Set-Location $Backend

$vpy = Join-Path $Backend ".venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) { $vpy = "python" }

if (-not (Test-Path (Join-Path $Root "dist\index.html"))) {
    Write-Host "Frontend build not found. Run: npm ci; npm run build" -ForegroundColor Yellow
    exit 1
}

# Port conflict check (do not kill unrelated processes)
$inUse = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($inUse) {
    $owner = ($inUse | Select-Object -First 1).OwningProcess
    Write-Host "Port $Port is already in use by PID $owner." -ForegroundColor Red
    Write-Host "Stop that process yourself, or start on another port:  powershell -ExecutionPolicy Bypass -File start.ps1 -Port 8010"
    exit 1
}

if (-not (Test-Path (Join-Path $Backend ".env"))) {
    Copy-Item (Join-Path $Backend ".env.example") (Join-Path $Backend ".env")
}

if ($PublicDemo) {
    $env:UFDR_ENV = "public"
    $env:UFDR_DEMO_MODE = "true"
    $env:UFDR_LIGHTWEIGHT_MODE = "true"
    $env:UFDR_ALLOW_SELF_REGISTRATION = "false"
    if (-not $env:UFDR_JWT_SECRET -or -not $env:UFDR_ADMIN_PASSWORD -or -not $env:UFDR_VISITOR_PASSWORD) {
        Write-Host "Public demo needs UFDR_JWT_SECRET (32+ chars), UFDR_ADMIN_PASSWORD and UFDR_VISITOR_PASSWORD set in this shell." -ForegroundColor Red
        exit 1
    }
} else {
    $env:UFDR_ENV = "local"
    $env:UFDR_LIGHTWEIGHT_MODE = if ($Full) { "false" } else { "true" }
}

$env:UFDR_FRONTEND_DIR = (Join-Path $Root "dist")

Write-Host "Starting UFDR Sentinel on http://127.0.0.1:$Port" -ForegroundColor Cyan
if (-not $env:UFDR_ADMIN_PASSWORD) {
    Write-Host "No UFDR_ADMIN_PASSWORD set. On first start a random password is written to backend\data\initial_admin_credentials.txt."
    Write-Host "Read it once, sign in, change the password, then delete that file."
}
Write-Host "Press Ctrl+C to stop."
& $vpy -m uvicorn app.main:app --host 127.0.0.1 --port $Port
