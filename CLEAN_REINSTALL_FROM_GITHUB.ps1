#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Script pour nettoyer COMPLETEMENT Sentinel et reinstaller depuis GitHub.

.DESCRIPTION
  Ce script fait:
  1. Supprime tout l'environnement local (.venv, fichiers temporaires)
  2. Nettoie le repository git (reset hard)
  3. Telecharge les dernieres sources depuis GitHub
  4. Reinstalle proprement

  ATTENTION: Cela supprime toutes les modifications locales non commitees!

.EXAMPLE
  .\CLEAN_REINSTALL_FROM_GITHUB_FIXED.ps1
#>

param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Red
Write-Host "[NETTOYAGE COMPLET ET REINSTALLATION SENTINEL]" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Red
Write-Host ""
Write-Host "Cette operation va:" -ForegroundColor White
Write-Host "  [SUPPRIMER] l'environnement .venv" -ForegroundColor Red
Write-Host "  [SUPPRIMER] tous les fichiers temporaires" -ForegroundColor Red
Write-Host "  [SUPPRIMER] les modifications git non commitees" -ForegroundColor Red
Write-Host "  [TELECHARGER] les dernieres sources depuis GitHub" -ForegroundColor Green
Write-Host "  [REINSTALLER] Sentinel proprement" -ForegroundColor Green
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "[CONFIRMATION] Es-tu SUR? Tape 'OUI' pour continuer"
    if ($confirm -ne "OUI") {
        Write-Host "[ANNULE]" -ForegroundColor Yellow
        exit 0
    }
}

Write-Host ""
Write-Host "[ETAPE 1/6] Sauvegarde des videos personnelles..." -ForegroundColor Cyan
# Sauvegarder les videos personnelles si elles existent
$videosBackup = "$env:TEMP\sentinel_videos_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
if (Test-Path ".\videos" -PathType Container) {
    $videoFiles = Get-ChildItem -Path ".\videos" -File | Where-Object { $_.Name -ne ".gitignore" }
    if ($videoFiles.Count -gt 0) {
        New-Item -ItemType Directory -Path $videosBackup -Force | Out-Null
        foreach ($video in $videoFiles) {
            Copy-Item -Path $video.FullName -Destination "$videosBackup\" -Force
        }
        Write-Host "  [OK] $($videoFiles.Count) videos sauvegardees dans: $videosBackup" -ForegroundColor Green
    }
}

Write-Host "`n[ETAPE 2/6] Suppression de l'environnement virtuel..." -ForegroundColor Cyan
if (Test-Path ".\venv" -PathType Container) {
    Remove-Item -Path ".\venv" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  [OK] venv supprime" -ForegroundColor Green
}
if (Test-Path ".venv" -PathType Container) {
    Remove-Item -Path ".venv" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  [OK] .venv supprime" -ForegroundColor Green
}

Write-Host "`n[ETAPE 3/6] Nettoyage des fichiers temporaires..." -ForegroundColor Cyan
$tempFolders = @("__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".coverage", 
                 "htmlcov", "*.egg-info", "data", "outputs", "models", "benchmark_results",
                 "temp_*", "*.log", "*.tmp", "*.bak")
foreach ($pattern in $tempFolders) {
    Get-ChildItem -Path . -Filter $pattern -Recurse -ErrorAction SilentlyContinue | 
        ForEach-Object {
            try {
                Remove-Item -Path $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
            } catch {}
        }
}
Write-Host "  [OK] Fichiers temporaires nettoyes" -ForegroundColor Green

Write-Host "`n[ETAPE 4/6] Reinitialisation du repository git..." -ForegroundColor Cyan
try {
    # Stash les changements si necessaire
    $hasChanges = git status --porcelain 2>$null
    if ($hasChanges) {
        git stash push -m "clean_reinstall_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')" 2>$null
        Write-Host "  [OK] Modifications stashees" -ForegroundColor Green
    }
    
    # Reset au dernier commit connu
    git fetch origin 2>$null
    git reset --hard origin/main 2>$null
    git clean -fd 2>$null
    Write-Host "  [OK] Repository reinitialise" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Git non disponible, continuation..." -ForegroundColor Yellow
}

Write-Host "`n[ETAPE 5/6] Telechargement des dernieres sources..." -ForegroundColor Cyan
Write-Host "  Repository: https://github.com/Beeple02/sentinel-local" -ForegroundColor Gray
Write-Host "  Branche: main" -ForegroundColor Gray

# Forcer le pull
try {
    git pull origin main --force 2>$null
    Write-Host "  [OK] Sources a jour" -ForegroundColor Green
} catch {
    Write-Host "  [WARN] Impossible de pull, utilisation des sources locales" -ForegroundColor Yellow
}

Write-Host "`n[ETAPE 6/6] Installation propre..." -ForegroundColor Cyan
.\install_local.ps1

Write-Host "`n[ETAPE BONUS] Restauration des videos personnelles..." -ForegroundColor Cyan
if (Test-Path $videosBackup -PathType Container) {
    $backupVideos = Get-ChildItem -Path $videosBackup -File
    if ($backupVideos.Count -gt 0) {
        # Creer le dossier videos s'il n'existe pas
        New-Item -ItemType Directory -Path ".\videos" -Force | Out-Null
        
        # Restaurer les videos
        foreach ($video in $backupVideos) {
            Copy-Item -Path $video.FullName -Destination ".\videos\" -Force
            Write-Host "  [RESTAURE] $($video.Name)" -ForegroundColor Gray
        }
        Write-Host "  [OK] $($backupVideos.Count) videos restaurees" -ForegroundColor Green
        
        # Nettoyer la backup
        Remove-Item -Path $videosBackup -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "[OK] NETTOYAGE ET REINSTALLATION TERMINES!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host ""
Write-Host "[VIDEOS] TES VIDEOS PERSONNELLES SONT DANS:" -ForegroundColor Cyan
Write-Host "   .\videos\" -ForegroundColor White
Write-Host ""
Write-Host "[COMMANDES] DISPONIBLES:" -ForegroundColor White
Write-Host "   .\install_local.ps1              # Reinstaller" -ForegroundColor Gray
Write-Host "   .\benchmarks\quick_test.ps1      # Tester le systeme" -ForegroundColor Gray
Write-Host "   git pull origin main             # Mettre a jour" -ForegroundColor Gray
Write-Host ""
Write-Host "[IMPORTANT] REMARQUE IMPORTANTE:" -ForegroundColor Yellow
Write-Host "   Les videos ne sont PAS sur GitHub (trop volumineuses)" -ForegroundColor White
Write-Host "   Mets-les seulement dans .\videos\ localement" -ForegroundColor White
Write-Host ""
Write-Host "[PRET] PRET A UTILISER!" -ForegroundColor Green

# Supprimer ce script apres execution
Start-Sleep -Seconds 2
Write-Host "`n[NETTOYAGE] Suppression de ce script de nettoyage..." -ForegroundColor Gray
Remove-Item -Path $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue