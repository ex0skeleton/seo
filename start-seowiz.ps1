# SEOWiz Local Dev Launcher (Windows — Portable)
# Starts FastAPI engine (:8787) + Vite frosted-glass UI (:5173) and optionally opens Edge app window.
param(
    [switch]$NoWindow
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot

if (-not $env:SEOWIZ_DATA_DIR) {
    if (Test-Path "D:\") {
        $env:SEOWIZ_DATA_DIR = "D:\SEOWizData"
    } else {
        $env:SEOWIZ_DATA_DIR = Join-Path $env:LOCALAPPDATA "SEOWizData"
    }
}

$EngineExe = Join-Path $RepoRoot "services\engine\.venv\Scripts\seowiz.exe"
if (-not (Test-Path $EngineExe)) {
    Write-Error "Python engine venv not found at $EngineExe. Follow docs\SETUP_NEW_MACHINE.md first."
    exit 1
}

Write-Host "Using SEOWIZ_DATA_DIR = $env:SEOWIZ_DATA_DIR" -ForegroundColor Gray
Write-Host "Starting SEOWiz Engine on http://127.0.0.1:8787 ..." -ForegroundColor White
$engineProc = Start-Process -FilePath $EngineExe `
    -ArgumentList "serve", "--host", "127.0.0.1", "--port", "8787" `
    -WorkingDirectory (Join-Path $RepoRoot "services\engine") `
    -PassThru -WindowStyle Minimized

Write-Host "Starting SEOWiz UI on http://127.0.0.1:5173 ..." -ForegroundColor White
$webProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $RepoRoot "apps\web") `
    -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 3

if (-not $NoWindow) {
    $edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if (-not (Test-Path $edge)) {
        $edge = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    }
    if (Test-Path $edge) {
        Start-Process -FilePath $edge -ArgumentList "--app=http://127.0.0.1:5173"
    } else {
        Start-Process "http://127.0.0.1:5173"
    }
}

Write-Host "SEOWiz is running! (Engine PID: $($engineProc.Id), UI PID: $($webProc.Id))" -ForegroundColor Green
Write-Host "Close the minimized terminals or stop those PIDs to exit." -ForegroundColor Gray
