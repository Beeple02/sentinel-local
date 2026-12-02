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

Write-Host "[LANCEMENT BENCHMARKS SENTINEL]" -ForegroundColor Cyan
Write-Host "========================================"

# Verifier environnement
$venvPath = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPath)) {
    Write-Host "[ERREUR] Environnement virtuel non trouve. Execute d'abord:" -ForegroundColor Red
    Write-Host "   .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Verifier video
if ($VideoPath -and -not (Test-Path $VideoPath)) {
    Write-Host "[ERREUR] Fichier video non trouve: $VideoPath" -ForegroundColor Red
    Write-Host "   Utilise une video MP4 existante ou" -ForegroundColor Yellow
    Write-Host "   Execute sans --VideoPath pour utiliser la video synthetique" -ForegroundColor Yellow
    exit 1
}

# Creer dossier resultats
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# Fast Benchmark
if (-not $SlowOnly) {
    Write-Host "`n[FAST] LANCEMENT FAST BENCHMARK (2-3 minutes)" -ForegroundColor Green
    Write-Host "----------------------------------------"
    
    if ($VideoPath) {
        Write-Host "[VIDEO] Video: $(Split-Path $VideoPath -Leaf)" -ForegroundColor White
        & $venvPath -m benchmarks.fast_benchmark `
            --video $VideoPath `
            --duration $FastDuration `
            --output-dir $OutputDir
    } else {
        Write-Host "[INFO] Utilisation video synthetique" -ForegroundColor White
        # Lancer avec source synthetique via sentinel
        & $venvPath -m benchmarks.fast_benchmark `
            --video "synthetic" `
            --duration $FastDuration `
            --models motion,yolo,hybrid `
            --output-dir $OutputDir
    }
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERREUR] Fast Benchmark a echoue" -ForegroundColor Red
    } else {
        Write-Host "[OK] Fast Benchmark termine avec succes" -ForegroundColor Green
    }
}

# Pause entre benchmarks
if ($FastOnly -and -not $SlowOnly) {
    Write-Host "`n[INFO] Fast Benchmark seulement - termine!" -ForegroundColor Cyan
    exit 0
}

Write-Host "`n[PAUSE] Pause 10 secondes avant Slow Benchmark..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Slow Benchmark
if (-not $FastOnly) {
    Write-Host "`n[SLOW] LANCEMENT SLOW BENCHMARK COMPLET (15-30 minutes)" -ForegroundColor Magenta
    Write-Host "------------------------------------------------"
    
    # Verifier si on a des videos dans ./videos
    $videosDir = "./videos"
    if (Test-Path $videosDir) {
        $videoCount = (Get-ChildItem $videosDir -Filter *.mp4).Count
        Write-Host "[VIDEOS] $videoCount video(s) trouvee(s) dans ./videos" -ForegroundColor White
        
        & $venvPath -m benchmarks.slow_benchmark `
            --videos-dir $videosDir `
            --duration $SlowDuration `
            --models motion,yolo,hybrid `
            --output-dir $OutputDir `
            --scenario $Scenario
    } else {
        Write-Host "[WARN] Dossier ./videos non trouve" -ForegroundColor Yellow
        Write-Host "   Cree un dossier 'videos' avec des videos MP4 de test" -ForegroundColor White
        
        # Utiliser video unique si fournie
        if ($VideoPath) {
            Write-Host "[VIDEO] Utilisation video unique pour benchmark complet" -ForegroundColor White
            & $venvPath -m benchmarks.slow_benchmark `
                --videos-dir (Split-Path $VideoPath -Parent) `
                --duration $SlowDuration `
                --models motion,yolo,hybrid `
                --scenario "simple" `
                --output-dir $OutputDir
        } else {
            Write-Host "[INFO] Utilisation scenarios synthetiques" -ForegroundColor White
            # Creer un dossier temporaire avec un fichier factice
            $tempDir = "./temp_benchmark_videos"
            New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
            
            & $venvPath -c "
import sys
sys.path.insert(0, '.')
from benchmarks.slow_benchmark import (
    ComprehensiveBenchmark, Scenario, BenchmarkConfig
)

# Creer scenario synthetique
scenario = Scenario(
    name='synthetic_test',
    description='Test synthetique avec detecteur interne',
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
    print('[OK] Benchmark synthetique termine')
else:
    print('[ERREUR] Echec benchmark synthetique')
"
        }
    }
    
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERREUR] Slow Benchmark a echoue" -ForegroundColor Red
    } else {
        Write-Host "[OK] Slow Benchmark termine avec succes" -ForegroundColor Green
    }
}

# Resume
Write-Host "`n[RESUME] RESUME DES RESULTATS" -ForegroundColor Cyan
Write-Host "========================"

if (Test-Path $OutputDir) {
    $resultFiles = Get-ChildItem $OutputDir -Filter *.csv | 
                   Sort-Object LastWriteTime -Descending | 
                   Select-Object -First 2
    
    if ($resultFiles) {
        Write-Host "[FICHIERS] Fichiers resultats:" -ForegroundColor White
        foreach ($file in $resultFiles) {
            Write-Host "   • $($file.Name)" -ForegroundColor Gray
        }
        
        # Afficher apercu dernier CSV
        $latestCsv = $resultFiles[0].FullName
        Write-Host "`n[APERCU] Apercu $($resultFiles[0].Name):" -ForegroundColor White
        
        try {
            $data = Import-Csv $latestCsv | Select-Object -First 3
            $data | Format-Table -AutoSize
        } catch {
            Write-Host "   (Impossible de lire le CSV)" -ForegroundColor Yellow
        }
    }
}

Write-Host "`n[ETAPES] PROCHAINES ETAPES:" -ForegroundColor Cyan
Write-Host "1. Analyser les resultats dans $OutputDir" -ForegroundColor White
Write-Host "2. Comparer les modeles via FPS, precision, F1-score" -ForegroundColor White
Write-Host "3. Ajuster configs dans configs/ selon resultats" -ForegroundColor White
Write-Host "4. Optimiser detecteurs si necessaire" -ForegroundColor White

Write-Host "`n[FIN] BENCHMARKS TERMINES!" -ForegroundColor Green