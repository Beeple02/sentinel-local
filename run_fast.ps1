<#
.SYNOPSIS
  Lance Sentinel avec le profil fast_motion optimise pour performance max.

.DESCRIPTION
  Lance Sentinel avec:
  - HUD minimal (boites + trails seulement)
  - Motion detection (pas besoin de modele, fonctionne hors ligne)
  - Resolution 640x360 optimisee pour FPS
  - Configuration prete a l'emploi

  Aucune connexion internet apres l'installation.

.EXAMPLE
  .\run_fast.ps1                    # Lance avec webcam 0
  .\run_fast.ps1 --source 1        # Lance avec webcam 1
  .\run_fast.ps1 --headless        # Lance sans fenetre
  .\run_fast.ps1 --frames 200      # Limite a 200 frames
#>
param([Parameter(ValueFromRemainingArguments = $true)]$Rest)

$env:PYTHONIOENCODING = "utf-8"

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
