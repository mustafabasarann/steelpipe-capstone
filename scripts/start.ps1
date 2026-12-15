# Opens the application in the browser. -Demo uses invented data only.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\start.ps1 [-Demo] [-Venv <folder>]
param([switch]$Demo, [string]$Venv = "$env:USERPROFILE\.venvs\steelpipe")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
$python = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Environment not found. Run scripts\setup.ps1 first." }
$env:PYTHONUTF8 = "1"
Remove-Item Env:STEELPIPE_BUNDLE -ErrorAction SilentlyContinue
if ($Demo) {
    $env:STEELPIPE_BUNDLE = "artifacts\models\demo"
    if (-not (Test-Path "$env:STEELPIPE_BUNDLE\bundle.json")) { & $python scripts\demo_bundle.py }
}
& $python -m streamlit run app\streamlit_app.py --server.headless false
