$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "==> Setting up PDFuse local environment (zero-cost, offline-capable)..." -ForegroundColor Cyan

if (-not (Test-Path "$RepoRoot\.venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment (.venv)..."
    python -m venv "$RepoRoot\.venv"
}

Write-Host "Installing pinned Python dependencies..."
& "$RepoRoot\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$RepoRoot\.venv\Scripts\python.exe" -m pip install -r "$RepoRoot\api\requirements.txt"

Write-Host "Installing frontend dependencies in web/..."
Push-Location "$RepoRoot\web"
try {
    if (Test-Path "package-lock.json") {
        npm ci
    } else {
        npm install
    }
    Write-Host "Building frontend (web/dist)..."
    npm run build
} finally {
    Pop-Location
}

Write-Host "Checking local optional engines..."
& "$RepoRoot\.venv\Scripts\python.exe" -c "import json; from engines.capabilities import detect_capabilities; print(json.dumps(detect_capabilities(), indent=2))"

Write-Host "PDFuse setup complete! Start with: .\scripts\start.ps1" -ForegroundColor Green
