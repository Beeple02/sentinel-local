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

$env:PYTHONIOENCODING = "utf-8"
$benchmarkFailed = $false

Write-Host "[LANCEMENT BENCHMARKS SENTINEL]" -ForegroundColor Cyan
Write-Host "========================================"

# Verifier environnement
$venvPath = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPath)) {
    Write-Host "[ERREUR] Environnement virtuel non trouve. Execute d'abord:" -ForegroundColor Red
    Write-Host "   .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Choisir une video reelle (pas de source synthetique)
$videosDir = "./videos"
if ($VideoPath -and -not (Test-Path $VideoPath)) {
    Write-Host "[ERREUR] Fichier video non trouve: $VideoPath" -ForegroundColor Red
    exit 1
}
if (-not $VideoPath -and (Test-Path $videosDir)) {
    $firstVideo = Get-ChildItem $videosDir -Filter *.mp4 | Sort-Object Name | Select-Object -First 1
    if ($firstVideo) {
        $VideoPath = $firstVideo.FullName
    }
}
if (-not $VideoPath) {
    Write-Host "[ERREUR] Aucune video MP4 trouvee." -ForegroundColor Red
    Write-Host "   Place une video dans .\videos ou utilise -VideoPath <fichier.mp4>" -ForegroundColor Yellow
    exit 1
}
Write-Host "[VIDEO] Video: $(Split-Path $VideoPath -Leaf)" -ForegroundColor White

# Creer dossier resultats
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# Fast Benchmark
if (-not $SlowOnly) {
    Write-Host "`n[FAST] LANCEMENT FAST BENCHMARK (2-3 minutes)" -ForegroundColor Green
    Write-Host "----------------------------------------"

    & $venvPath -m benchmarks.fast_benchmark `
        --video $VideoPath `
        --duration $FastDuration `
        --models "motion,yolo,hybrid" `
        --output-dir $OutputDir

    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERREUR] Fast Benchmark a echoue" -ForegroundColor Red
        $benchmarkFailed = $true
    } else {
        Write-Host "[OK] Fast Benchmark termine avec succes" -ForegroundColor Green
    }
}

# Pause entre benchmarks
if ($FastOnly -and -not $SlowOnly) {
    if ($benchmarkFailed) {
        exit 1
    }
    Write-Host "`n[INFO] Fast Benchmark seulement - termine!" -ForegroundColor Cyan
    exit 0
}

Write-Host "`n[PAUSE] Pause 10 secondes avant Slow Benchmark..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

# Slow Benchmark
if (-not $FastOnly) {
    Write-Host "`n[SLOW] LANCEMENT SLOW BENCHMARK COMPLET (15-30 minutes)" -ForegroundColor Magenta
    Write-Host "------------------------------------------------"

    if (Test-Path $videosDir) {
        $videoFiles = @(Get-ChildItem $videosDir -Filter *.mp4)
        if ($videoFiles.Count -eq 0) {
            Write-Host "[ERREUR] Aucune video MP4 dans $videosDir" -ForegroundColor Red
            exit 1
        }
        Write-Host "[VIDEOS] $($videoFiles.Count) video(s) trouvee(s) dans $videosDir" -ForegroundColor White
        & $venvPath -m benchmarks.slow_benchmark `
            --videos-dir $videosDir `
            --duration $SlowDuration `
            --models motion yolo hybrid `
            --output-dir $OutputDir `
            --scenario $Scenario
    } else {
        Write-Host "[WARN] Dossier $videosDir non trouve" -ForegroundColor Yellow
        Write-Host "[VIDEO] Utilisation de la video unique pour le benchmark complet" -ForegroundColor White
        & $venvPath -m benchmarks.slow_benchmark `
            --video $VideoPath `
            --duration $SlowDuration `
            --models motion yolo hybrid `
            --output-dir $OutputDir `
            --scenario $Scenario
    }

    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERREUR] Slow Benchmark a echoue" -ForegroundColor Red
        $benchmarkFailed = $true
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
            Write-Host "   - $($file.Name)" -ForegroundColor Gray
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

if ($benchmarkFailed) {
    Write-Host "`n[FIN] BENCHMARKS TERMINES AVEC ERREURS" -ForegroundColor Red
    exit 1
}

Write-Host "`n[FIN] BENCHMARKS TERMINES!" -ForegroundColor Green
