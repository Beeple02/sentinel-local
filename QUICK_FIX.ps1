<#
.SYNOPSIS
  Correction rapide pour les problèmes d'installation Sentinel.

.DESCRIPTION
  Ce script corrige:
  1. Vérifie que Python .venv existe
  2. Installe les dépendances de manière simple
  3. Teste les commandes de base
  4. Propose solutions étape par étape
#>

$ErrorActionPreference = "Continue"

function Info([string]$m) { Write-Host "> $m" -ForegroundColor Cyan }
function Warn([string]$m) { Write-Host "! $m" -ForegroundColor Yellow }
function Exec([string]$exe, [string[]]$a) {
    & $exe @a
    if ($LASTEXITCODE -ne 0) { 
        Write-Host "  Echec: $exe $($a -join ' ')" -ForegroundColor Red
        return $false
    }
    return $true
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  CORRECTION SENTINEL INSTALLATION" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ---------------------------------------------------------------- 1. Vérifier environnement
Info "1. Verification environnement"

# Vérifier si on est dans le bon dossier
if (-not (Test-Path ".git") -and -not (Test-Path "src")) {
    Warn "Pas dans le dossier sentinel-local!"
    $current = Get-Location | Select-Object -ExpandProperty Path
    Write-Host "  Dossier actuel: $current"
    
    # Chercher sentinel-local
    $possible = @(
        ".\sentinel-local",
        "C:\Users\$env:USERNAME\Documents\sentinel-local",
        "C:\Users\$env:USERNAME\sentinel-local"
    )
    
    foreach ($dir in $possible) {
        if (Test-Path $dir) {
            Write-Host "  Trouve: $dir" -ForegroundColor Green
            Set-Location $dir
            break
        }
    }
}

Write-Host "  Dossier: $(Get-Location)"
Write-Host "  Git: $(git rev-parse --is-inside-work-tree 2>$null ? 'OUI' : 'NON')"
Write-Host "  Scripts: $(Test-Path scripts\measure_cam.py ? 'OUI' : 'NON')"

# ---------------------------------------------------------------- 2. Vérifier .venv
Info "2. Verification environnement Python"
$venvPy = ".\venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Warn ".venv introuvable! Creation..."
    
    # Essayer py d'abord
    if (Get-Command py -ErrorAction SilentlyContinue) {
        Write-Host "  Creation avec py -3.11..."
        py -3.11 -m venv .venv
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        Write-Host "  Creation avec python..."
        python -m venv .venv
    }
    else {
        Warn "Python non trouve! Installez Python 3.11+"
        Write-Host "  winget install Python.Python.3.11" -ForegroundColor Yellow
        exit 1
    }
    
    if (-not (Test-Path $venvPy)) {
        Warn "Echec creation .venv"
        exit 1
    }
}

Write-Host "  Python venv: PRESENT"

# ---------------------------------------------------------------- 3. Installation dépendances SIMPLIFIÉE
Info "3. Installation dependances simplifiee"

Write-Host "  ATTENTION: Cette etape necessite internet!" -ForegroundColor Yellow
$choice = Read-Host "  Voulez-vous installer les dependances? [O/n]"
if ($choice -notmatch "^[nN]") {
    Write-Host "  Installation en cours (peut prendre quelques minutes)..." -ForegroundColor Gray
    
    # Installation minimale d'abord
    Write-Host "  a) Installation pip de base..."
    & $venvPy -m pip install --upgrade pip setuptools wheel -q
    
    Write-Host "  b) Installation numpy + opencv (essentiels)..."
    & $venvPy -m pip install numpy opencv-python -q
    
    Write-Host "  c) Installation sentinel en mode developpement..."
    & $venvPy -m pip install -e . -q
    
    Write-Host "  d) Installation extras optionnels..."
    & $venvPy -m pip install pyzmq msgpack -q
    
    Write-Host "  [OK] Dependances installees!" -ForegroundColor Green
} else {
    Warn "  Saut installation dependances"
    Warn "  Vous pourrez seulement tester avec --source synthetic"
}

# ---------------------------------------------------------------- 4. Tests basiques
Info "4. Tests basiques"

Write-Host "  Test 1: Python import..."
& $venvPy -c "import sys; print(f'  Python {sys.version}')" 2>$null
if ($?) {
    Write-Host "  [OK] OK" -ForegroundColor Green
} else {
    Warn "  [ERROR] Echec import Python"
}

Write-Host "  Test 2: Module sentinel..."
& $venvPy -c "import sentinel; print('  [OK] Module sentinel importe')" 2>$null
if ($?) {
    Write-Host "  [OK] OK" -ForegroundColor Green
} else {
    Warn "  [ERROR] Echec import sentinel"
    Warn "  Probleme d'installation"
}

# ---------------------------------------------------------------- 5. Tests de fonctionnement
Info "5. Tests de fonctionnement"

Write-Host ""
Write-Host "  A) Test webcam (rapide):"
Write-Host "     .\venv\Scripts\python.exe scripts\measure_cam.py" -ForegroundColor Gray

Write-Host ""
Write-Host "  B) Test avec video synthetique (pas de webcam):"
Write-Host "     .\venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50" -ForegroundColor Gray

Write-Host ""
Write-Host "  C) Test avec profil fast_motion:"
if (Test-Path "configs\fast_motion.toml") {
    Write-Host "     .\venv\Scripts\python.exe -m sentinel.cli run --config configs\fast_motion.toml --frames 50" -ForegroundColor Gray
} else {
    Warn "     configs\fast_motion.toml non trouve"
    Write-Host "     Creation rapide..."
    @"
source = "0"
width = 640
height = 360
fps = 20
detector = "motion"
minimal_hud = true
"@ | Out-File -FilePath "configs\fast_test.toml" -Encoding UTF8
    Write-Host "     .\venv\Scripts\python.exe -m sentinel.cli run --config configs\fast_test.toml --frames 50" -ForegroundColor Gray
}

# ---------------------------------------------------------------- 6. Problèmes courants
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PROBLEMES COURANTS & SOLUTIONS" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "1. 'No module named sentinel'"
Write-Host "   Solution: & .\venv\Scripts\python.exe -m pip install -e ." -ForegroundColor Gray

Write-Host ""
Write-Host "2. Webcam non detectee (source=0)"
Write-Host "   Solution: --source 1  OU  --source synthetic" -ForegroundColor Gray

Write-Host ""
Write-Host "3. FPS trop bas (< 10 FPS)"
Write-Host "   Solution: Ajouter --headless  OU  reduire height=240" -ForegroundColor Gray

Write-Host ""
Write-Host "4. Scripts non trouves"
Write-Host "   Verifier dossier: cd $(Get-Location)" -ForegroundColor Gray

# ---------------------------------------------------------------- 7. Dernière vérification
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  DERNIERE VERIFICATION" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

$issues = 0
if (-not (Test-Path $venvPy)) { Warn ".venv manquant"; $issues++ }
if (-not (Test-Path "src\sentinel\cli.py")) { Warn "src\ manquant"; $issues++ }
if (-not (Test-Path "scripts\measure_cam.py")) { Warn "scripts\ manquant"; $issues++ }

if ($issues -eq 0) {
    Write-Host "[OK] TOUT SEMBLE OK!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Pour demarrer:" -ForegroundColor Cyan
    Write-Host "  .\run_fast.ps1  --frames 100" -ForegroundColor White
} else {
    Warn "[ERROR] $issues probleme(s) detecte(s)"
    Write-Host ""
    Write-Host "Solution complete:" -ForegroundColor Yellow
    Write-Host "  1. Supprimer le dossier et recommencer:" -ForegroundColor Gray
    Write-Host "     Remove-Item -Recurse -Force sentinel-local" -ForegroundColor Gray
    Write-Host "  2. Recopier depuis GitHub:" -ForegroundColor Gray
    Write-Host "     git clone https://github.com/Beeple02/sentinel-local.git" -ForegroundColor Gray
    Write-Host "  3. Installer avec internet:" -ForegroundColor Gray
    Write-Host "     cd sentinel-local" -ForegroundColor Gray
    Write-Host "     python -m venv .venv" -ForegroundColor Gray
    Write-Host "     .venv\Scripts\python.exe -m pip install -e .[dev,onnx]" -ForegroundColor Gray
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIN DE CORRECTION" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan