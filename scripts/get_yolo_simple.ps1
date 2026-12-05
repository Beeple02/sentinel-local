<#
.SYNOPSIS
  Download YOLOv8n.pt with SHA-256 verification.

.DESCRIPTION
  Delegates to scripts/download_yolo.py, which verifies the pinned digest before
  replacing the target file. Existing files are never deleted automatically.
#>

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

$python = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "[ERROR] .venv not found. Run install_local.ps1 first." -ForegroundColor Red
    exit 1
}

& $python (Join-Path $repo "scripts\download_yolo.py") @args
exit $LASTEXITCODE
