<#
.SYNOPSIS
  Legacy compatibility entry point.

.DESCRIPTION
  The previous destructive reinstall behavior (forced Git rollback and clean,
  forced pull, directory deletion, self-delete) was removed. This script now
  runs only the non-destructive installation verifier.

  To update safely, use: git pull --ff-only origin main

.EXAMPLE
  .\CLEAN_REINSTALL_FROM_GITHUB.ps1
#>

Write-Host "[WARN] CLEAN_REINSTALL_FROM_GITHUB.ps1 is now read-only." -ForegroundColor Yellow
Write-Host "       The destructive reset/clean/self-delete logic was removed." -ForegroundColor Yellow
Write-Host "       To update safely: git pull --ff-only origin main" -ForegroundColor Gray
Write-Host ""

& (Join-Path $PSScriptRoot "scripts\verify_install.ps1")
exit $LASTEXITCODE
