<#
.SYNOPSIS
  Lance Sentinel avec le profil fast_motion optimisÃ© pour performance max.

.DESCRIPTION
  Lance Sentinel avec:
  - HUD minimal (boÃ®tes + trails seulement)
  - Motion detection (pas besoin de modÃ¨le, fonctionne hors ligne)
  - RÃ©solution 640x360 optimisÃ©e pour FPS
  - Configuration prÃªte Ã  l'emploi

  Aucune connexion internet nÃ©cessaire.

.EXAMPLE
  .\run_fast.ps1                    # Lance avec webcam 0
  .\run_fast.ps1 --source 1        # Lance avec webcam 1
  .\run_fast.ps1 --headless        # Lance sans fenÃªtre
  .\run_fast.ps1 --frames 200      # Limite Ã  200 frames
#>
param([Parameter(ValueFromRemainingArguments = $true)]$Rest)

$root = $PSScriptRoot
Set-Location $root

if ([Environment]::OSVersion.Platform -eq "Win32NT") {
    $py = Join-Path $root ".venv\Scripts\python.exe"
} else {
    $py = Join-Path $root ".venv/bin/python"
}
if (-not (Test-Path $py)) { 
    Write-Host "Environnement introuvable. Relance install_local.ps1." -ForegroundColor Red
    exit 1 
}

& $py -m sentinel.cli run --config configs/fast_motion.toml @Rest
exit $LASTEXITCODE
