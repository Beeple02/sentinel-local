#!/usr/bin/env pwsh
# Script PowerShell pour lancer les benchmarks Sentinel

param(
    [string]$VideoPath,
    [string]$Scenario = "all",
    [switch]$FastOnly,
    [switch]$SlowOnly,
    [int]$FastDuration = 60,
    [int]$SlowDuration = 300,
    [string]$OutputDir = "./benchmark_results"
)

Write-Host "🚀 LANCEMENT BENCHMARKS SENTINEL" -ForegroundColor Cyan
Write-Host "========================================"

# Vérifier environnement
$venvPath = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPath)) {
    Write-Host "❌ Environnement virtuel non trouvé. Exécute d'abord:" -ForegroundColor Red
    Write-Host "   .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Vérifier vidéo
if ($VideoPath -and -not (Test-Path $VideoPath)) {
    Write-Host "❌ Fichier vidéo non trouvé: $VideoPath" -ForegroundColor Red
    Write-Host "   Utilise une vidéo MP4 existante ou" -ForegroundColor Yellow
    Write-Host "   Exécute sans --VideoPath pour utiliser la vidéo synthétique" -ForegroundColor Yellow
    exit 1
}

# Créer dossier résultats
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# Fast Benchmark
if (-not $SlowOnly) {
    Write-Host "`n⚡ LANCEMENT FAST BENCHMARK (2-3 minutes)" -ForegroundColor Green
    Write-Host "----------------------------------------"
    
    if ($VideoPath) {
        Write-Host "📹 Vidéo: $(Split-Path $VideoPath -Leaf)" -ForegroundColor White
        & $venvPath -m benchmarks.fast_benchmark `
            --video $VideoPath `
            --duration $FastDuration `
            --output-dir $OutputDir
    } else {
        Write-Host "🎬 Utilisation vidéo synthétique" -ForegroundColor White
        # Lancer avec source synthétique via sentinel
        & $venvPath -m benchmarks.fast_benchmark `
            --video "synthetic" `
            --duration $FastDuration `
            --models motion,yolo,hybrid `
            --output-dir $OutputDir
    }
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Fast Benchmark a échoué" -ForegroundColor Red
    } else {
        Write-Host "✅ Fast Benchmark terminé avec succès" -ForegroundColor Green
    }
}

# Pause entre benchmarks
if ($FastOnly -and -not $SlowOnly) {
    Write-Host "`n🏁 Fast Benchmark seulement - terminé!" -ForegroundColor Cyan
    exit 0
}

Write-Host "`n⏳ Pause 10 secondes avant Slow Benchmark..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Slow Benchmark
if (-not $FastOnly) {
    Write-Host "`n🐌 LANCEMENT SLOW BENCHMARK COMPLET (15-30 minutes)" -ForegroundColor Magenta
    Write-Host "------------------------------------------------"
    
    # Vérifier si on a des vidéos dans ./videos
    $videosDir = "./videos"
    if (Test-Path $videosDir) {
        $videoCount = (Get-ChildItem $videosDir -Filter *.mp4).Count
        Write-Host "📁 $videoCount vidéo(s) trouvée(s) dans ./videos" -ForegroundColor White
        
        & $venvPath -m benchmarks.slow_benchmark `
            --videos-dir $videosDir `
            --duration $SlowDuration `
            --models motion,yolo,hybrid `
            --output-dir $OutputDir `
            --scenario $Scenario
    } else {
        Write-Host "⚠️  Dossier ./videos non trouvé" -ForegroundColor Yellow
        Write-Host "   Crée un dossier 'videos' avec des vidéos MP4 de test" -ForegroundColor White
        
        # Utiliser vidéo unique si fournie
        if ($VideoPath) {
            Write-Host "📹 Utilisation vidéo unique pour benchmark complet" -ForegroundColor White
            & $venvPath -m benchmarks.slow_benchmark `
                --videos-dir (Split-Path $VideoPath -Parent) `
                --duration $SlowDuration `
                --models motion,yolo,hybrid `
                --scenario "simple" `
                --output-dir $OutputDir
        } else {
            Write-Host "🎬 Utilisation scénarios synthétiques" -ForegroundColor White
            # Créer un dossier temporaire avec un fichier factice
            $tempDir = "./temp_benchmark_videos"
            New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
            
            & $venvPath -c "
import sys
sys.path.insert(0, '.')
from benchmarks.slow_benchmark import (
    ComprehensiveBenchmark, Scenario, BenchmarkConfig
)

# Créer scénario synthétique
scenario = Scenario(
    name='synthetic_test',
    description='Test synthétique avec détecteur interne',
    video_path='synthetic',
    duration_seconds=$SlowDuration,
    difficulty='medium'
)

config = BenchmarkConfig(
    scenarios=[scenario],
    models=['motion', 'yolo', 'hybrid'],
    output_dir='$OutputDir'
)

benchmark = ComprehensiveBenchmark(config)
results = benchmark.run_comprehensive_benchmark()
if results:
    benchmark.save_comprehensive_results(results)
    print('✅ Benchmark synthétique terminé')
else:
    print('❌ Échec benchmark synthétique')
"
        }
    }
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Slow Benchmark a échoué" -ForegroundColor Red
    } else {
        Write-Host "✅ Slow Benchmark terminé avec succès" -ForegroundColor Green
    }
}

# Résumé
Write-Host "`n📊 RÉSUMÉ DES RÉSULTATS" -ForegroundColor Cyan
Write-Host "========================"

if (Test-Path $OutputDir) {
    $resultFiles = Get-ChildItem $OutputDir -Filter *.csv | 
                   Sort-Object LastWriteTime -Descending | 
                   Select-Object -First 2
    
    if ($resultFiles) {
        Write-Host "📁 Fichiers résultats:" -ForegroundColor White
        foreach ($file in $resultFiles) {
            Write-Host "   • $($file.Name)" -ForegroundColor Gray
        }
        
        # Afficher aperçu dernier CSV
        $latestCsv = $resultFiles[0].FullName
        Write-Host "`n📈 Aperçu $($resultFiles[0].Name):" -ForegroundColor White
        
        try {
            $data = Import-Csv $latestCsv | Select-Object -First 3
            $data | Format-Table -AutoSize
        } catch {
            Write-Host "   (Impossible de lire le CSV)" -ForegroundColor Yellow
        }
    }
}

Write-Host "`n🎯 PROCHAINES ÉTAPES:" -ForegroundColor Cyan
Write-Host "1. 📊 Analyser les résultats dans $OutputDir" -ForegroundColor White
Write-Host "2. 🏆 Comparer les modèles via FPS, précision, F1-score" -ForegroundColor White
Write-Host "3. ⚙️  Ajuster configs dans configs/ selon résultats" -ForegroundColor White
Write-Host "4. 🔧 Optimiser détecteurs si nécessaire" -ForegroundColor White

Write-Host "`n✅ BENCHMARKS TERMINÉS! 🎉" -ForegroundColor Green