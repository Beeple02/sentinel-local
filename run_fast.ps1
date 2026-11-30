<#
.SYNOPSIS
  Lance Sentinel avec le profil fast_motion optimisé pour performance max.

.DESCRIPTION
  Lance Sentinel avec:
  - HUD minimal (boîtes + trails seulement)
  - Motion detection (pas besoin de modèle, fonctionne hors ligne)
  - Résolution 640x360 optimisée pour FPS
  - Configuration prête à l'emploi

  Aucune connexion internet nécessaire.

.EXAMPLE
  .\run_fast.ps1                    # Lance avec webcam 0
  .\run_fast.ps1 --source 1        # Lance avec webcam 1
  .\run_fast.ps1 --headless        # Lance sans fenêtre
  .\run_fast.ps1 --frames 200      # Limite à 200 frames
#>
param([Parameter(ValueFromRemainingArguments = $true)]$Rest)

$root = $PSScriptRoot
Set-Location $root

# Vérifier si le profil fast_motion existe, sinon créer une version basique
$fastMotionPath = Join-Path $root "configs\fast_motion.toml"
if (-not (Test-Path $fastMotionPath)) {
    Write-Host "Création du profil fast_motion.toml..." -ForegroundColor Yellow
    
    $fastMotionContent = @"
# Profil Motion Detection ultra-rapide (pas besoin de modele, pas d'internet)
source = "0"
width = 640
height = 360                    # Moitie de hauteur = plus rapide
fps = 25
recording = false
data_dir = "data"
headless = false
minimal_hud = true              # HUD minimal pour max FPS

endpoint = "tcp://127.0.0.1:5556"
console_endpoint = "tcp://127.0.0.1:5557"
command_endpoint = "tcp://127.0.0.1:5558"

detector = "motion"
min_area = 300

dwell_seconds = 0.5
cooldown_seconds = 5.0
max_storage_mb = 512
max_log_mb = 5
log_backups = 1
preroll_seconds = 2
postroll_seconds = 1

pan_tilt_limits = [10, 170]
pan_tilt_max_rate = 35
pan_tilt_kp = 0.35
pan_tilt_ki = 0.015  
pan_tilt_kd = 0.02

sweep_enabled = false
sweep_rate = 5.0
sweep_command_interval = 0.5

camera_fov_h = 70.0
camera_fov_v = 43.0
camera_heading_offset_deg = 0.0
camera_elevation_offset_deg = 0.0

onnx_fallback_to_motion = false
recording_annotated = false
"@
    
    $fastMotionPath | Split-Path -Parent | % { 
        if (-not (Test-Path $_)) { New-Item -ItemType Directory -Path $_ -Force | Out-Null }
    }
    $fastMotionContent | Out-File -FilePath $fastMotionPath -Encoding UTF8
    Write-Host "Profil créé: configs\fast_motion.toml" -ForegroundColor Green
}

# Trouver l'exécutable Python
if ([Environment]::OSVersion.Platform -eq "Win32NT") {
    $py = Join-Path $root ".venv\Scripts\python.exe"
} else {
    $py = Join-Path $root ".venv/bin/python"
}

if (-not (Test-Path $py)) { 
    Write-Host "Environnement Python introuvable." -ForegroundColor Red
    Write-Host ""
    Write-Host "Pour installer Sentinel:" -ForegroundColor Yellow
    Write-Host "  .\install_local.ps1" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "OU manuellement:" -ForegroundColor Yellow
    Write-Host "  python -m venv .venv" -ForegroundColor Cyan
    Write-Host "  .venv\Scripts\python.exe -m pip install -e .[dev,onnx,arduino]" -ForegroundColor Cyan
    exit 1 
}

# Démarrer Sentinel avec le profil fast_motion
Write-Host "Lancement de Sentinel avec profil fast_motion..." -ForegroundColor Cyan
Write-Host "  - HUD: Minimal (boîtes + trails seulement)" -ForegroundColor Gray
Write-Host "  - Détecteur: Motion (hors ligne)" -ForegroundColor Gray
Write-Host "  - Résolution: 640x360 (optimisé FPS)" -ForegroundColor Gray
Write-Host "  - FPS cible: 25" -ForegroundColor Gray
Write-Host "  - Internet: Aucun nécessaire" -ForegroundColor Green
Write-Host ""

& $py -m sentinel.cli run --config configs/fast_motion.toml @Rest
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Host ""
    Write-Host "Sentinel s'est arrêté avec code: $exitCode" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Problèmes courants:" -ForegroundColor Yellow
    Write-Host "  1. Webcam non disponible: utilisez --source 1 ou --source synthetic" -ForegroundColor Gray
    Write-Host "  2. HUD minimal introuvable: vérifiez install_local.ps1" -ForegroundColor Gray
    Write-Host "  3. Dépendances manquantes: relancez install_local.ps1" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Pour tester la webcam:" -ForegroundColor Cyan
    Write-Host "  .\.venv\Scripts\python.exe scripts\measure_cam.py" -ForegroundColor Gray
}

exit $exitCode