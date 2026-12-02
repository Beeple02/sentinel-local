#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Script pour nettoyer COMPLÈTEMENT Sentinel et réinstaller depuis GitHub.

.DESCRIPTION
  Ce script fait:
  1. Supprime tout l'environnement local (.venv, fichiers temporaires)
  2. Nettoie le repository git (reset hard)
  3. Télécharge les dernières sources depuis GitHub
  4. Réinstalle proprement

  ATTENTION: Cela supprime toutes les modifications locales non commitées!

.EXAMPLE
  .\CLEAN_REINSTALL_FROM_GITHUB.ps1
#>

param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Red
Write-Host "⚠️  NETTOYAGE COMPLET ET RÉINSTALLATION SENTINEL" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Red
Write-Host ""
Write-Host "Cette opération va:" -ForegroundColor White
Write-Host "  ❌ Supprimer l'environnement .venv" -ForegroundColor Red
Write-Host "  ❌ Supprimer tous les fichiers temporaires" -ForegroundColor Red
Write-Host "  ❌ Supprimer les modifications git non commitées" -ForegroundColor Red
Write-Host "  ✅ Télécharger les dernières sources depuis GitHub" -ForegroundColor Green
Write-Host "  ✅ Réinstaller Sentinel proprement" -ForegroundColor Green
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "⛔ Es-tu SÛR? Tape 'OUI' pour continuer"
    if ($confirm -ne "OUI") {
        Write-Host "❌ Annulé" -ForegroundColor Yellow
        exit 0
    }
}

Write-Host ""
Write-Host "🔧 ÉTAPE 1/6: Sauvegarde des vidéos personnelles..." -ForegroundColor Cyan
# Sauvegarder les vidéos personnelles si elles existent
$videosBackup = "$env:TEMP\sentinel_videos_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
if (Test-Path ".\videos" -PathType Container) {
    $videoFiles = Get-ChildItem -Path ".\videos" -File | Where-Object { $_.Name -ne ".gitignore" }
    if ($videoFiles.Count -gt 0) {
        New-Item -ItemType Directory -Path $videosBackup -Force | Out-Null
        foreach ($video in $videoFiles) {
            Copy-Item -Path $video.FullName -Destination "$videosBackup\" -Force
        }
        Write-Host "  ✅ $($videoFiles.Count) vidéos sauvegardées dans: $videosBackup" -ForegroundColor Green
    }
}

Write-Host "`n🗑️  ÉTAPE 2/6: Suppression de l'environnement virtuel..." -ForegroundColor Cyan
if (Test-Path ".\venv" -PathType Container) {
    Remove-Item -Path ".\venv" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  ✅ venv supprimé" -ForegroundColor Green
}
if (Test-Path ".venv" -PathType Container) {
    Remove-Item -Path ".venv" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "  ✅ .venv supprimé" -ForegroundColor Green
}

Write-Host "`n🧹 ÉTAPE 3/6: Nettoyage des fichiers temporaires..." -ForegroundColor Cyan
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
Write-Host "  ✅ Fichiers temporaires nettoyés" -ForegroundColor Green

Write-Host "`n🔄 ÉTAPE 4/6: Réinitialisation du repository git..." -ForegroundColor Cyan
try {
    # Stash les changements si nécessaire
    $hasChanges = git status --porcelain 2>$null
    if ($hasChanges) {
        git stash push -m "clean_reinstall_backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')" 2>$null
        Write-Host "  ✅ Modifications stashées" -ForegroundColor Green
    }
    
    # Reset au dernier commit connu
    git fetch origin 2>$null
    git reset --hard origin/main 2>$null
    git clean -fd 2>$null
    Write-Host "  ✅ Repository réinitialisé" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️  Git non disponible, continuation..." -ForegroundColor Yellow
}

Write-Host "`n📥 ÉTAPE 5/6: Téléchargement des dernières sources..." -ForegroundColor Cyan
Write-Host "  Repository: https://github.com/Beeple02/sentinel-local" -ForegroundColor Gray
Write-Host "  Branche: main" -ForegroundColor Gray

# Forcer le pull
try {
    git pull origin main --force 2>$null
    Write-Host "  ✅ Sources à jour" -ForegroundColor Green
} catch {
    Write-Host "  ⚠️  Impossible de pull, utilisation des sources locales" -ForegroundColor Yellow
}

Write-Host "`n⚡ ÉTAPE 6/6: Installation propre..." -ForegroundColor Cyan
.\install_local.ps1

Write-Host "`n📁 ÉTAPE BONUS: Restauration des vidéos personnelles..." -ForegroundColor Cyan
if (Test-Path $videosBackup -PathType Container) {
    $backupVideos = Get-ChildItem -Path $videosBackup -File
    if ($backupVideos.Count -gt 0) {
        # Créer le dossier videos s'il n'existe pas
        New-Item -ItemType Directory -Path ".\videos" -Force | Out-Null
        
        # Restaurer les vidéos
        foreach ($video in $backupVideos) {
            Copy-Item -Path $video.FullName -Destination ".\videos\" -Force
            Write-Host "  ✅ Restauré: $($video.Name)" -ForegroundColor Gray
        }
        Write-Host "  ✅ $($backupVideos.Count) vidéos restaurées" -ForegroundColor Green
        
        # Nettoyer la backup
        Remove-Item -Path $videosBackup -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "✅ NETTOYAGE ET RÉINSTALLATION TERMINÉS!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host ""
Write-Host "🎯 TES VIDÉOS PERSONNELLES SONT DANS:" -ForegroundColor Cyan
Write-Host "   .\videos\" -ForegroundColor White
Write-Host ""
Write-Host "🔧 COMMANDES DISPONIBLES:" -ForegroundColor White
Write-Host "   .\install_local.ps1              # Réinstaller" -ForegroundColor Gray
Write-Host "   .\benchmarks\quick_test.ps1      # Tester le système" -ForegroundColor Gray
Write-Host "   git pull origin main             # Mettre à jour" -ForegroundColor Gray
Write-Host ""
Write-Host "⚠️  REMARQUE IMPORTANTE:" -ForegroundColor Yellow
Write-Host "   Les vidéos ne sont PAS sur GitHub (trop volumineuses)" -ForegroundColor White
Write-Host "   Mets-les seulement dans .\videos\ localement" -ForegroundColor White
Write-Host ""
Write-Host "🚀 PRÊT À UTILISER!" -ForegroundColor Green

# Supprimer ce script après exécution
Start-Sleep -Seconds 2
Write-Host "`n🗑️  Suppression de ce script de nettoyage..." -ForegroundColor Gray
Remove-Item -Path $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue