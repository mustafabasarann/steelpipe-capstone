# Creates the environment with the exact tested versions. Safe to run again.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 [-Venv <folder>]
param([string]$Venv = "$env:USERPROFILE\.venvs\steelpipe")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
$python = Join-Path $Venv "Scripts\python.exe"

function Invoke-Step([string]$Name, [scriptblock]$Command) {
    Write-Output "== $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit code $LASTEXITCODE)" }
}

if (-not (Test-Path $python)) {
    Invoke-Step "Create environment" { python -m venv $Venv }
}
Invoke-Step "Install tested versions" { & $python -m pip install --quiet --disable-pip-version-check -r requirements.lock.txt }
Invoke-Step "Install SteelPipe" { & $python -m pip install --quiet --disable-pip-version-check --no-deps -e . }
if (Test-Path .git) {
    Invoke-Step "Enable the privacy check before commits" { git config core.hooksPath .githooks }
}
Invoke-Step "Check environment" { & $python -m steelpipe env }
Write-Output "Ready. Start with: powershell -ExecutionPolicy Bypass -File scripts\start.ps1"
