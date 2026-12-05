<#
.SYNOPSIS
  Legacy compatibility entry point.

.DESCRIPTION
  The previous destructive reinstall behavior was removed. This script is kept
  so existing shortcuts do not break, but it now runs only non-destructive
  verification. It never deletes files, resets Git, or removes itself.

.EXAMPLE
  .\CLEAN_REINSTALL.ps1
#>

Write-Host "[WARN] CLEAN_REINSTALL.ps1 no longer deletes or resets anything." -ForegroundColor Yellow
Write-Host "       Running the read-only installation verifier instead." -ForegroundColor Yellow
Write-Host ""

& (Join-Path $PSScriptRoot "scripts\verify_install.ps1")
exit $LASTEXITCODE
