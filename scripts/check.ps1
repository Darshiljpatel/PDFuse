$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== PDFuse Local Environment Check ===" -ForegroundColor Cyan

$Python = if (Test-Path "$RepoRoot\.venv\Scripts\python.exe") {
    "$RepoRoot\.venv\Scripts\python.exe"
} else {
    "python"
}

Write-Host ("Python:  " + (& $Python --version))
Write-Host ("Venv:    " + (Test-Path "$RepoRoot\.venv\Scripts\python.exe"))
Write-Host ("UI dist: " + (Test-Path "$RepoRoot\web\dist\index.html"))

$DistFonts = Get-ChildItem "$RepoRoot\web\dist\assets\inter-latin-wght-normal-*.woff2" -ErrorAction SilentlyContinue
Write-Host ("Offline Inter font bundled: " + ($null -ne $DistFonts))

Write-Host "`n--- Capabilities (JSON) ---" -ForegroundColor Cyan
& $Python -c "import json; from engines.capabilities import detect_capabilities; print(json.dumps(detect_capabilities(), indent=2))"

Write-Host "`nRun .\scripts\start.ps1 to launch PDFuse at http://127.0.0.1:8000" -ForegroundColor Green
