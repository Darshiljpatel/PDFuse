param(
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$Python = if (Test-Path "$RepoRoot\.venv\Scripts\python.exe") {
    "$RepoRoot\.venv\Scripts\python.exe"
} else {
    "python"
}

if (-not (Test-Path "$RepoRoot\web\dist\index.html")) {
    Write-Host "Building frontend first (web/dist missing)..." -ForegroundColor Yellow
    Push-Location "$RepoRoot\web"
    try {
        npm run build
    } finally {
        Pop-Location
    }
}

Write-Host "Starting PDFuse locally at http://127.0.0.1:$Port (bound to localhost only)..." -ForegroundColor Green
& $Python -m uvicorn api.main:app --host 127.0.0.1 --port $Port
