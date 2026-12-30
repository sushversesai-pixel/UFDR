# UFDR Sentinel - Windows setup (no administrator rights needed)
# Usage:  powershell -ExecutionPolicy Bypass -File setup.ps1 [-Full]
#   default installs core backend dependencies (lightweight mode, zero cost)
#   -Full  installs optional AI dependencies too (sentence-transformers, FAISS, spaCy, scikit-learn)
param(
    [switch]$Full
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "== UFDR Sentinel setup ==" -ForegroundColor Cyan

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Error "Python 3.11 was not found. Install Python 3.11 from https://www.python.org/downloads/ and enable 'Add python.exe to PATH'."
    exit 1
}
$pyVersion = & python --version 2>&1
Write-Host "Found $pyVersion"

$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
    Write-Error "Node.js was not found. Install Node.js 20 or newer from https://nodejs.org/."
    exit 1
}
Write-Host "Found Node.js $(& node --version)"

# Backend virtual environment
$venv = Join-Path $Root "backend\.venv"
if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
    Write-Host "Creating backend virtual environment..."
    python -m venv $venv
}
$vpy = Join-Path $venv "Scripts\python.exe"
$req = if ($Full) { "requirements.txt" } else { "requirements-core.txt" }
Write-Host "Installing backend dependencies from $req ..."
& $vpy -m pip install --upgrade pip --quiet
& $vpy -m pip install -r (Join-Path $Root "backend\$req")

# Environment file (no secrets are preset)
$envFile = Join-Path $Root "backend\.env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $Root "backend\.env.example") $envFile
    Write-Host "Created backend\.env from .env.example (no default password is set)."
}

# Frontend
Write-Host "Installing frontend dependencies..."
& npm ci

Write-Host "Building frontend..."
& npm run build

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next:  powershell -ExecutionPolicy Bypass -File start.ps1"
Write-Host "Then open http://127.0.0.1:8000"
Write-Host "On first start the admin password is either UFDR_ADMIN_PASSWORD or the one-time file backend\data\initial_admin_credentials.txt."
