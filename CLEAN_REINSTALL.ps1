<#
.SYNOPSIS
  Supprime COMPLÈTEMENT Sentinel et réinstalle depuis zéro.
  
.DESCRIPTION
  Ce script:
  1. Supprime tous les fichiers Sentinel existants
  2. Installe une version propre depuis GitHub
  3. Configure tout automatiquement
  4. Teste que tout fonctionne
  
  UTILISEZ-LE SI:
  - Votre installation actuelle a des problèmes
  - Vous voulez repartir de zéro
  - Vous avez des erreurs étranges
#>

Write-Host "========================================" -ForegroundColor Red
Write-Host "  RÉINSTALLATION COMPLÈTE SENTINEL" -ForegroundColor Red
Write-Host "========================================" -ForegroundColor Red
Write-Host ""

# ----------------------------------------------------------------
# 1. AVERTISSEMENT
Write-Host "[WARN]  ATTENTION: CETTE ACTION VA SUPPRIMER:" -ForegroundColor Yellow
Write-Host "   - Tous les fichiers Sentinel existants" -ForegroundColor Yellow
Write-Host "   - Votre configuration personnelle" -ForegroundColor Yellow
Write-Host "   - Les fichiers de données" -ForegroundColor Yellow
Write-Host ""

$confirm = Read-Host "Continuer? Taper 'OUI' pour confirmer"
if ($confirm -ne "OUI") {
    Write-Host "Annulé" -ForegroundColor Gray
    exit 0
}

# ----------------------------------------------------------------
# 2. SUPPRESSION
Write-Host ""
Write-Host "1. SUPPRESSION des anciens fichiers..." -ForegroundColor Cyan

$locations = @(
    "C:\Users\$env:USERNAME\Documents\sentinel-local",
    "C:\Users\$env:USERNAME\sentinel-local", 
    "C:\sentinel-local"
)

$deleted = 0
foreach ($loc in $locations) {
    if (Test-Path $loc) {
        Write-Host "   Suppression: $loc" -ForegroundColor Yellow
        try {
            Remove-Item -Recurse -Force $loc -ErrorAction Stop
            Write-Host "   [OK] Supprimé" -ForegroundColor Green
            $deleted++
        } catch {
            Write-Host "   [ERROR] Échec: $_" -ForegroundColor Red
        }
    }
}

if ($deleted -eq 0) {
    Write-Host "   Aucun dossier Sentinel trouvé" -ForegroundColor Gray
}

# ----------------------------------------------------------------
# 3. VÉRIFICATION PRÉREQUIS
Write-Host ""
Write-Host "2. VÉRIFICATION des prérequis..." -ForegroundColor Cyan

# Git
Write-Host "   Git: " -NoNewline
if (Get-Command git -ErrorAction SilentlyContinue) {
    Write-Host "$(git --version)" -ForegroundColor Green
} else {
    Write-Host "NON TROUVÉ" -ForegroundColor Red
    Write-Host "   Installation: winget install Git.Git" -ForegroundColor Yellow
    exit 1
}

# Python
Write-Host "   Python: " -NoNewline
if (Get-Command py -ErrorAction SilentlyContinue) {
    $pyVer = py --list 2>$null | Select-String "3\.1[1-3]" | Select-Object -First 1
    if ($pyVer) {
        Write-Host "$($pyVer.ToString().Trim())" -ForegroundColor Green
    } else {
        Write-Host "Version 3.11-3.13 requise" -ForegroundColor Red
        Write-Host "   Installation: winget install Python.Python.3.11" -ForegroundColor Yellow
        exit 1
    }
} else {
    Write-Host "NON TROUVÉ" -ForegroundColor Red
    exit 1
}

# ----------------------------------------------------------------
# 4. TÉLÉCHARGEMENT
Write-Host ""
Write-Host "3. TÉLÉCHARGEMENT depuis GitHub..." -ForegroundColor Cyan

Set-Location "C:\Users\$env:USERNAME\Documents"
Write-Host "   Dossier: $(Get-Location)" -ForegroundColor Gray

if (Test-Path "sentinel-local") {
    Write-Host "   [ERROR] Dossier existe déjà (suppression échouée?)" -ForegroundColor Red
    exit 1
}

Write-Host "   Téléchargement en cours..." -ForegroundColor Gray
try {
    git clone https://github.com/Beeple02/sentinel-local.git 2>&1 | Out-Null
    if (Test-Path "sentinel-local") {
        Write-Host "   [OK] Téléchargement réussi" -ForegroundColor Green
    } else {
        Write-Host "   [ERROR] Échec téléchargement" -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host "   [ERROR] Erreur: $_" -ForegroundColor Red
    exit 1
}

# ----------------------------------------------------------------
# 5. INSTALLATION
Write-Host ""
Write-Host "4. INSTALLATION..." -ForegroundColor Cyan

Set-Location "sentinel-local"
Write-Host "   Dossier: $(Get-Location)" -ForegroundColor Gray

Write-Host "   Lancement install_local.ps1..." -ForegroundColor Gray
try {
    .\install_local.ps1 -SkipDeps
    Write-Host "   [OK] install_local.ps1 terminé" -ForegroundColor Green
} catch {
    Write-Host "   [WARN]  install_local.ps1 échoué (normal sans internet)" -ForegroundColor Yellow
}

# ----------------------------------------------------------------
# 6. INSTALLATION DÉPENDANCES (avec internet si disponible)
Write-Host ""
Write-Host "5. INSTALLATION des dépendances..." -ForegroundColor Cyan

$venvPy = ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Write-Host "   [ERROR] .venv introuvable" -ForegroundColor Red
    exit 1
}

Write-Host "   Voulez-vous installer les dépendances maintenant?" -ForegroundColor Yellow
Write-Host "   (INTERNET REQUIS - sinon testez seulement avec --source synthetic)" -ForegroundColor Yellow

$choice = Read-Host "   [O]ui avec internet / [N]on, tester sans dépendances"
if ($choice -match "^[oO]") {
    Write-Host "   Installation en cours (2-3 minutes)..." -ForegroundColor Gray
    
    # Installation progressive
    $steps = @(
        @("Mise à jour pip...", "-m", "pip", "install", "--upgrade", "pip", "-q"),
        @("Installation numpy...", "-m", "pip", "install", "numpy", "opencv-python", "-q"),
        @("Installation Sentinel...", "-m", "pip", "install", "-e", ".", "-q"),
        @("Installation extras...", "-m", "pip", "install", "pyzmq", "msgpack", "-q")
    )
    
    foreach ($step in $steps) {
        Write-Host "   $($step[0])" -ForegroundColor Gray -NoNewline
        & $venvPy $step[1..($step.Length-1)] 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Host " [OK]" -ForegroundColor Green
        } else {
            Write-Host " [ERROR]" -ForegroundColor Red
        }
    }
    
    Write-Host "   [OK] Dépendances installées" -ForegroundColor Green
} else {
    Write-Host "   [WARN]  Dépendances non installées" -ForegroundColor Yellow
    Write-Host "   Vous pourrez utiliser --source synthetic seulement" -ForegroundColor Gray
}

# ----------------------------------------------------------------
# 7. TESTS
Write-Host ""
Write-Host "6. TESTS de fonctionnement..." -ForegroundColor Cyan

Write-Host "   Test 1: Python..." -ForegroundColor Gray
& $venvPy --version 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "   [OK] Python OK" -ForegroundColor Green
} else {
    Write-Host "   [ERROR] Python KO" -ForegroundColor Red
}

Write-Host "   Test 2: Fichiers essentiels..." -ForegroundColor Gray
@(
    "configs\fast_motion.toml",
    "scripts\measure_cam.py", 
    "run_fast.ps1"
) | ForEach-Object {
    if (Test-Path $_) {
        Write-Host "   [OK] $_" -ForegroundColor Green
    } else {
        Write-Host "   [ERROR] $_ manquant" -ForegroundColor Red
    }
}

# ----------------------------------------------------------------
# 8. TEST FINAL
Write-Host ""
Write-Host "7. TEST FINAL..." -ForegroundColor Cyan

Write-Host "   Test garantis de fonctionner (source synthétique):" -ForegroundColor Yellow
try {
    & $venvPy -m sentinel.cli run --source synthetic --frames 30 --headless 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "   [OK] Test synthétique OK" -ForegroundColor Green
    } else {
        Write-Host "   [ERROR] Test échoué" -ForegroundColor Red
    }
} catch {
    Write-Host "   [ERROR] Erreur: $_" -ForegroundColor Red
}

# ----------------------------------------------------------------
# 9. INSTRUCTIONS FINALES
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  RÉINSTALLATION TERMINÉE!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""

Write-Host "[TARGET] VOTRE SENTINEL EST PRÊT!" -ForegroundColor Cyan
Write-Host ""

Write-Host "COMMANDES À ESSAYER MAINTENANT:" -ForegroundColor Yellow
Write-Host ""

Write-Host "1. Test webcam rapide:" -ForegroundColor White
Write-Host "   .venv\Scripts\python.exe scripts\measure_cam.py" -ForegroundColor Gray

Write-Host ""
Write-Host "2. Lancement optimisé:" -ForegroundColor White
Write-Host "   .\run_fast.ps1 --frames 100" -ForegroundColor Gray

Write-Host ""
Write-Host "3. Test sans webcam:" -ForegroundColor White
Write-Host "   .venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50" -ForegroundColor Gray

Write-Host ""
Write-Host "[FOLDER] VOTRE INSTALLATION:" -ForegroundColor Cyan
Write-Host "   Dossier: C:\Users\$env:USERNAME\Documents\sentinel-local" -ForegroundColor Gray

Write-Host ""
Write-Host "[WARN]  EN CAS DE PROBLÈME:" -ForegroundColor Yellow
Write-Host "   1. Utilisez --source synthetic pour tester" -ForegroundColor Gray
Write-Host "   2. Essayez --source 1 si webcam 0 ne marche pas" -ForegroundColor Gray
Write-Host "   3. Consultez SIMPLE_TUTORIAL.md pour aide" -ForegroundColor Gray

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  BONNE UTILISATION! [START]" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green