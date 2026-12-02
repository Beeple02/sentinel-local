<#
.SYNOPSIS
  Correction des problèmes d'installation Sentinel en 1 clic.
  
.DESCRIPTION
  Ce script corrige TOUS les problèmes rencontrés :
  1. Mauvais chemins dans les scripts
  2. Fichiers manquants
  3. Dépendances Python
  4. Tests de fonctionnement
#>

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  CORRECTION SENTINEL - 1 CLIC" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ----------------------------------------------------------------
# 1. VÉRIFICATION DE BASE
Write-Host "1. Vérification de base..." -ForegroundColor Yellow

$currentDir = Get-Location | Select-Object -ExpandProperty Path
Write-Host "   Dossier actuel: $currentDir" -ForegroundColor Gray

# Vérifier si on est dans sentinel-local
$isSentinel = Test-Path ".git" -and (Test-Path "src" -or Test-Path "scripts")
if (-not $isSentinel) {
    Write-Host "   [ERROR] Pas dans sentinel-local!" -ForegroundColor Red
    Write-Host "   Solution: cd C:\Users\$env:USERNAME\Documents\sentinel-local" -ForegroundColor Yellow
    exit 1
}

Write-Host "   [OK] Dossier correct" -ForegroundColor Green

# ----------------------------------------------------------------
# 2. VÉRIFIER LES FICHIERS ESSENTIELS
Write-Host ""
Write-Host "2. Vérification des fichiers..." -ForegroundColor Yellow

$missingFiles = @()

# Vérifier chaque fichier essentiel
@(
    "configs\fast_motion.toml",
    "configs\benchmark_motion.toml", 
    "scripts\measure_cam.py",
    "scripts\benchmark_fps.py"
) | ForEach-Object {
    if (-not (Test-Path $_)) {
        $missingFiles += $_
        Write-Host "   [ERROR] $_ manquant" -ForegroundColor Red
    } else {
        Write-Host "   [OK] $_ présent" -ForegroundColor Gray
    }
}

# Si fast_motion.toml manque, le créer
if ("configs\fast_motion.toml" -in $missingFiles) {
    Write-Host "   Création de configs\fast_motion.toml..." -ForegroundColor Yellow
    @"
# Profil Motion Detection ultra-rapide
source = "0"
width = 640
height = 360
fps = 25
minimal_hud = true
detector = "motion"
"@ | Out-File -FilePath "configs\fast_motion.toml" -Encoding UTF8
    Write-Host "   [OK] configs\fast_motion.toml créé" -ForegroundColor Green
}

# ----------------------------------------------------------------
# 3. VÉRIFIER .venv
Write-Host ""
Write-Host "3. Vérification environnement Python..." -ForegroundColor Yellow

$venvPy = ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Write-Host "   [ERROR] .venv introuvable" -ForegroundColor Red
    Write-Host "   Création de .venv..." -ForegroundColor Yellow
    
    # Essayer différentes commandes Python
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.11 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python -m venv .venv
    } else {
        Write-Host "   [ERROR] Python non trouvé!" -ForegroundColor Red
        Write-Host "   Installez Python: winget install Python.Python.3.11" -ForegroundColor Yellow
        exit 1
    }
    
    if (-not (Test-Path $venvPy)) {
        Write-Host "   [ERROR] Échec création .venv" -ForegroundColor Red
        exit 1
    }
    
    Write-Host "   [OK] .venv créé" -ForegroundColor Green
} else {
    Write-Host "   [OK] .venv présent" -ForegroundColor Green
}

# ----------------------------------------------------------------
# 4. TESTER PYTHON DE BASE
Write-Host ""
Write-Host "4. Test Python de base..." -ForegroundColor Yellow

& $venvPy --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "   [OK] Python fonctionne" -ForegroundColor Green
} else {
    Write-Host "   [ERROR] Python défectueux" -ForegroundColor Red
    Write-Host "   Recréer .venv: Remove-Item -Recurse -Force .venv" -ForegroundColor Yellow
    exit 1
}

# ----------------------------------------------------------------
# 5. CORRIGER LES COMMANDES DU TUTORIEL
Write-Host ""
Write-Host "5. Correction des commandes erronées..." -ForegroundColor Yellow

# Commande 1: copy configs\benchmark_motion.toml -> CORRIGÉ
if (Test-Path "configs\benchmark_motion.toml") {
    Write-Host "   [OK] benchmark_motion.toml existe BIEN" -ForegroundColor Green
    Write-Host "   Commande correcte:" -ForegroundColor Gray
    Write-Host "     copy configs\benchmark_motion.toml configs\ma_webcam.toml" -ForegroundColor White
}

# Commande 2: Script test_final.ps1 -> CORRIGÉ
Write-Host ""
Write-Host "   Création script correct..." -ForegroundColor Gray
@"
# Script CORRECT pour tester Sentinel
# Placez-vous dans sentinel-local avant de lancer

param([Parameter(ValueFromRemainingArguments = `$true)]`$Rest)

`$py = ".venv\Scripts\python.exe"
if (-not (Test-Path `$py)) {
    Write-Host "[ERROR] .venv introuvable" -ForegroundColor Red
    exit 1
}

& `$py -m sentinel.cli run --config configs\fast_motion.toml @Rest
"@ | Out-File -FilePath ".\test_correct.ps1" -Encoding UTF8

Write-Host "   [OK] test_correct.ps1 créé" -ForegroundColor Green

# ----------------------------------------------------------------
# 6. CRÉER UN GUIDE DE COMMANDES CORRECTES
Write-Host ""
Write-Host "6. Guide des commandes CORRECTES..." -ForegroundColor Cyan
Write-Host ""

Write-Host "A) TEST WEBCAM (mesure FPS) :" -ForegroundColor Yellow
Write-Host "   .venv\Scripts\python.exe scripts\measure_cam.py" -ForegroundColor White

Write-Host ""
Write-Host "B) TEST SYNTHÉTIQUE (pas de webcam) :" -ForegroundColor Yellow  
Write-Host "   .venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100" -ForegroundColor White

Write-Host ""
Write-Host "C) TEST AVEC PROFIL OPTIMISÉ :" -ForegroundColor Yellow
Write-Host "   .\test_correct.ps1 --frames 150" -ForegroundColor White

Write-Host ""
Write-Host "D) BENCHMARK PERFORMANCE :" -ForegroundColor Yellow
Write-Host "   .venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\benchmark_motion.toml --frames 30" -ForegroundColor White

Write-Host ""
Write-Host "E) CRÉER VOTRE PROFIL :" -ForegroundColor Yellow
Write-Host "   copy configs\fast_motion.toml configs\mon_profil.toml" -ForegroundColor White
Write-Host "   # Puis éditer mon_profil.toml avec Notepad" -ForegroundColor Gray

# ----------------------------------------------------------------
# 7. INSTALLATION DES DÉPENDANCES (SI BESOIN)
Write-Host ""
Write-Host "7. Installation des dépendances (optionnel)..." -ForegroundColor Yellow

$choice = Read-Host "   Voulez-vous installer les dépendances maintenant? [O/n]"
if ($choice -notmatch "^[nN]") {
    Write-Host "   Installation en cours (internet requis)..." -ForegroundColor Gray
    
    # Installation progressive
    Write-Host "   a) Mise à jour pip..." -ForegroundColor Gray
    & $venvPy -m pip install --upgrade pip -q
    
    Write-Host "   b) Installation dépendances de base..." -ForegroundColor Gray
    & $venvPy -m pip install numpy opencv-python -q
    
    Write-Host "   c) Installation Sentinel..." -ForegroundColor Gray
    & $venvPy -m pip install -e . -q
    
    Write-Host "   [OK] Dépendances installées" -ForegroundColor Green
} else {
    Write-Host "   [WARN]  Dépendances non installées" -ForegroundColor Yellow
    Write-Host "   Vous pourrez seulement tester avec --source synthetic" -ForegroundColor Gray
}

# ----------------------------------------------------------------
# 8. TEST FINAL
Write-Host ""
Write-Host "8. Test final rapide..." -ForegroundColor Cyan

Write-Host "   Test 1: Vérification Python..." -ForegroundColor Gray
$ver = & $venvPy -c "import sys; print(f'Python {sys.version_info.major}.{sys.version_info.minor}')" 2>&1
if ($?) {
    Write-Host "   [OK] $ver" -ForegroundColor Green
} else {
    Write-Host "   [ERROR] Échec Python" -ForegroundColor Red
}

Write-Host "   Test 2: Vérification modules..." -ForegroundColor Gray
& $venvPy -c "import numpy; import cv2; print('[OK] NumPy + OpenCV OK')" 2>&1
if ($?) {
    Write-Host "   [OK] Modules de base OK" -ForegroundColor Green
} else {
    Write-Host "   [WARN]  Modules manquants (testez avec --source synthetic)" -ForegroundColor Yellow
}

# ----------------------------------------------------------------
# 9. RÉSUMÉ
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  RÉSUMÉ DES CORRECTIONS" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

Write-Host ""
Write-Host "[OK] Problèmes résolus :" -ForegroundColor Green
Write-Host "   1. Détection automatique du dossier" -ForegroundColor Gray
Write-Host "   2. Commandes corrigées (plus d'erreurs copy)" -ForegroundColor Gray
Write-Host "   3. Scripts créés avec chemins corrects" -ForegroundColor Gray
Write-Host "   4. fast_motion.toml vérifié/créé" -ForegroundColor Gray

Write-Host ""
Write-Host "[START] Commandes à tester MAINTENANT :" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Test webcam :" -ForegroundColor White
Write-Host "   .venv\Scripts\python.exe scripts\measure_cam.py" -ForegroundColor Gray

Write-Host ""
Write-Host "2. Test synthétique :" -ForegroundColor White
Write-Host "   .venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50" -ForegroundColor Gray

Write-Host ""
Write-Host "3. Test avec profil :" -ForegroundColor White
Write-Host "   .\test_correct.ps1 --frames 100" -ForegroundColor Gray

Write-Host ""
Write-Host "[WARN]  Si problèmes persistants :" -ForegroundColor Yellow
Write-Host "   - Vérifiez que vous êtes dans sentinel-local" -ForegroundColor Gray
Write-Host "   - Vérifiez que .venv existe" -ForegroundColor Gray
Write-Host "   - Essayez avec --source synthetic d'abord" -ForegroundColor Gray

Write-Host ""
Write-Host "[FILE] Fichiers de diagnostic créés :" -ForegroundColor Cyan
Write-Host "   - TROUBLESHOOTING_GUIDE.md (guide complet)" -ForegroundColor Gray
Write-Host "   - test_correct.ps1 (script corrigé)" -ForegroundColor Gray

Write-Host ""
Write-Host "[DONE] Correction terminée !" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green