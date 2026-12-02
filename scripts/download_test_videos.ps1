#!/usr/bin/env pwsh
# Script pour télécharger des vidéos de test pour les benchmarks

param(
    [string]$OutputDir = "./videos",
    [switch]$OstrichOnly
)

Write-Host "[DOWNLOAD] TÉLÉCHARGEMENT VIDÉOS DE TEST" -ForegroundColor Cyan
Write-Host "=================================="

# Créer dossier de sortie
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# URLs de vidéos de test (libres de droits, éducatives)
$testVideos = @(
    @{
        Name = "simple_walking"
        Description = "Personne marchant lentement"
        URL = "https://cdn.pixabay.com/video/2023/01/20/168261_large.mp4"
        SizeMB = 8
    },
    @{
        Name = "multiple_persons"
        Description = "Groupe de personnes"
        URL = "https://cdn.pixabay.com/video/2023/01/23/168577_large.mp4"
        SizeMB = 12
    },
    @{
        Name = "low_light"
        Description = "Scène faiblement éclairée"
        URL = "https://cdn.pixabay.com/video/2023/01/25/168899_large.mp4"
        SizeMB = 6
    },
    @{
        Name = "dynamic_background"
        Description = "Fond avec mouvement d'arbres"
        URL = "https://cdn.pixabay.com/video/2023/01/27/169211_large.mp4"
        SizeMB = 10
    }
)

# Vidéos Ostrich spécifiques (si disponibles localement)
$ostrichVideos = @(
    @{
        Name = "ostrich_walking"
        Description = "Autruche marchant"
        LocalPath = "C:\Users\lucia\Ostrich_Videos\*_ostrich*.mp4"
        SizeMB = 15
    },
    @{
        Name = "ostrich_running"
        Description = "Autruche courant"
        LocalPath = "C:\Users\lucia\Ostrich_Videos\*_run*.mp4"
        SizeMB = 15
    }
)

$videosToDownload = if ($OstrichOnly) {
    $ostrichVideos
} else {
    $testVideos
}

$totalSize = 0
foreach ($video in $videosToDownload) {
    $totalSize += $video.SizeMB
}

Write-Host "`n[METRICS] PLANS DE TÉLÉCHARGEMENT:" -ForegroundColor White
Write-Host "   Dossier: $OutputDir" -ForegroundColor Gray
Write-Host "   Vidéos: $($videosToDownload.Count)" -ForegroundColor Gray
Write-Host "   Taille totale: ${totalSize}MB" -ForegroundColor Gray
Write-Host ""

$confirm = Read-Host "[?] Continuer? (O/N)"
if ($confirm -notmatch "^[OoYy]") {
    Write-Host "[ERROR] Annulé" -ForegroundColor Red
    exit 0
}

# Télécharger/copier les vidéos
$successCount = 0
foreach ($video in $videosToDownload) {
    $outputPath = Join-Path $OutputDir "$($video.Name).mp4"
    
    Write-Host "`n[DOWNLOAD] $($video.Name): $($video.Description)" -ForegroundColor White
    
    if ($video.LocalPath) {
        # Copier depuis local
        try {
            $sourceFiles = Get-ChildItem -Path $video.LocalPath -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($sourceFiles) {
                Copy-Item -Path $sourceFiles.FullName -Destination $outputPath -Force
                Write-Host "   [OK] Copié depuis $($sourceFiles.Name)" -ForegroundColor Green
                $successCount++
            } else {
                Write-Host "   [ERROR] Fichier source non trouvé: $($video.LocalPath)" -ForegroundColor Yellow
            }
        } catch {
            Write-Host "   [ERROR] Erreur copie: $_" -ForegroundColor Red
        }
    } elseif ($video.URL) {
        # Télécharger depuis URL
        try {
            Write-Host "   [WAIT] Téléchargement..." -ForegroundColor Yellow
            Invoke-WebRequest -Uri $video.URL -OutFile $outputPath -UseBasicParsing
            Write-Host "   [OK] Téléchargé" -ForegroundColor Green
            $successCount++
        } catch {
            Write-Host "   [ERROR] Erreur téléchargement: $_" -ForegroundColor Red
        }
    }
}

Write-Host "`n[METRICS] RÉSUMÉ:" -ForegroundColor Cyan
Write-Host "   [OK] $successCount/$($videosToDownload.Count) vidéos disponibles" -ForegroundColor White

if ($successCount -gt 0) {
    # Lister les fichiers
    Write-Host "`n[FOLDER] FICHIERS DISPONIBLES:" -ForegroundColor White
    Get-ChildItem $OutputDir -Filter *.mp4 | ForEach-Object {
        $sizeMB = [math]::Round($_.Length / 1MB, 1)
        Write-Host "   • $($_.Name) (${sizeMB}MB)" -ForegroundColor Gray
    }
    
    Write-Host "`n[TARGET] PROCHAINES ÉTAPES:" -ForegroundColor Cyan
    Write-Host "1. [TEST] Lancer fast benchmark:" -ForegroundColor White
    Write-Host "   .\benchmarks\run_benchmarks.ps1 -VideoPath \"$OutputDir\simple_walking.mp4\"" -ForegroundColor Gray
    Write-Host "2. [SLOW] Lancer slow benchmark complet:" -ForegroundColor White
    Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all" -ForegroundColor Gray
    Write-Host "3. [METRICS] Analyser résultats dans ./benchmark_results" -ForegroundColor White
}

Write-Host "`n[OK] TERMINÉ! [DONE]" -ForegroundColor Green