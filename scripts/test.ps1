$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$Python = if (Test-Path "$RepoRoot\.venv\Scripts\python.exe") {
    "$RepoRoot\.venv\Scripts\python.exe"
} else {
    "python"
}

Write-Host "==> Running PDFuse Step 1 pytest suite..." -ForegroundColor Cyan
& $Python -m pytest -v

Write-Host "==> Verifying frontend TypeScript + production build..." -ForegroundColor Cyan
Push-Location "$RepoRoot\web"
try {
    npm run build
} finally {
    Pop-Location
}

Write-Host "All Step 1 checks passed." -ForegroundColor Green
