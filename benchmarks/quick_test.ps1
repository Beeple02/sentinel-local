#!/usr/bin/env pwsh
# Test rapide pour verifier que le systeme de benchmark fonctionne

Write-Host "=== TEST RAPIDE DU SYSTEME DE BENCHMARK ===" -ForegroundColor Cyan

# Verifier Python
Write-Host "`n1. VERIFICATION PYTHON:" -ForegroundColor White
try {
    $pythonVersion = .\.venv\Scripts\python.exe --version 2>&1
    Write-Host "   [OK] Python trouve: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "   [ERREUR] Python non trouve dans .venv" -ForegroundColor Red
    Write-Host "   Execute d'abord: .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Verifier imports
Write-Host "`n2. TEST IMPORTS:" -ForegroundColor White
try {
    $importResult = .\.venv\Scripts\python.exe -c "
import sys
sys.path.insert(0, '.')
try:
    from sentinel.core.world import World, Detection
    print('[OK] sentinel.core.world importe')
except ImportError as e:
    print(f'[ERREUR] sentinel.core.world: {e}')
    sys.exit(1)
try:
    from benchmarks.fast_benchmark import BenchmarkConfig
    print('[OK] benchmarks.fast_benchmark importe')
except ImportError as e:
    print(f'[ERREUR] benchmarks.fast_benchmark: {e}')
    sys.exit(1)
print('[OK] Tous les imports fonctionnent')
"
    if ($LASTEXITCODE -eq 0) {
        Write-Host "   [OK] Imports OK" -ForegroundColor Green
    } else {
        Write-Host "   [ERREUR] Erreur imports" -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host "   [ERREUR] Erreur test imports: $_" -ForegroundColor Red
    exit 1
}

# Verifier structure benchmark
Write-Host "`n3. TEST STRUCTURE BENCHMARK:" -ForegroundColor White
try {
    $structureResult = .\.venv\Scripts\python.exe -c "
import sys
sys.path.insert(0, '.')
from benchmarks.fast_benchmark import BenchmarkConfig

# Creer configuration de test
config = BenchmarkConfig(
    video_path='test.mp4',
    duration_seconds=30,
    models=['motion'],
    output_dir='./test_benchmark_output'
)

print(f'[OK] Configuration creee:')
print(f'   Video: {config.video_path}')
print(f'   Duree: {config.duration_seconds}s')
print(f'   Modeles: {config.models}')
print(f'   Sortie: {config.output_dir}')
"
    if ($LASTEXITCODE -eq 0) {
        Write-Host "   [OK] Structure benchmark OK" -ForegroundColor Green
    } else {
        Write-Host "   [ERREUR] Erreur structure" -ForegroundColor Red
    }
} catch {
    Write-Host "   [ERREUR] Erreur test structure: $_" -ForegroundColor Red
}

# Verifier dossier sortie
Write-Host "`n4. CREATION DOSSIERS:" -ForegroundColor White
$testDir = ".\test_benchmark_output"
try {
    if (Test-Path $testDir) {
        Remove-Item $testDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Force -Path $testDir | Out-Null
    Write-Host "   [OK] Dossier de test cree: $testDir" -ForegroundColor Green
    
    # Creer dossier videos si necessaire
    $videosDir = ".\videos"
    if (-not (Test-Path $videosDir)) {
        New-Item -ItemType Directory -Force -Path $videosDir | Out-Null
        Write-Host "   [OK] Dossier videos cree: $videosDir" -ForegroundColor Green
    } else {
        $videoCount = (Get-ChildItem $videosDir -Filter *.mp4).Count
        Write-Host "   [OK] Dossier videos existe ($videoCount video(s))" -ForegroundColor Green
    }
} catch {
    Write-Host "   [ERREUR] Erreur creation dossiers: $_" -ForegroundColor Red
}

# Afficher structure benchmark
Write-Host "`n5. STRUCTURE DU MODULE BENCHMARK:" -ForegroundColor White
Get-ChildItem ".\benchmarks" -File | ForEach-Object {
    Write-Host "   [FICHIER] $($_.Name)" -ForegroundColor Gray
}

# Test avec video synthetique
Write-Host "`n6. TEST SYNTHETIQUE (optionnel):" -ForegroundColor White
$runTest = Read-Host "   Lancer un test synthetique? (O/N)"
if ($runTest -match "^[OoYy]") {
    Write-Host "   [TEST] Lancement test synthetique..." -ForegroundColor Yellow
    try {
        $testResult = .\.venv\Scripts\python.exe .\benchmarks\test_benchmark.py
        if ($LASTEXITCODE -eq 0) {
            Write-Host "   [OK] Test synthetique reussi!" -ForegroundColor Green
        } else {
            Write-Host "   [WARN] Test synthetique echoue" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "   [ERREUR] Erreur test synthetique: $_" -ForegroundColor Red
    }
}

# Resume et instructions
Write-Host "`n=== RESUME DU SYSTEME ===" -ForegroundColor Cyan

Write-Host "`n[OK] VOTRE SYSTEME EST PRET POUR LES BENCHMARKS!" -ForegroundColor Green

Write-Host "`n[COMMANDES] COMMANDES DISPONIBLES:" -ForegroundColor White
Write-Host "1. Fast Benchmark (2-3 min):" -ForegroundColor Gray
Write-Host "   .\benchmarks\run_benchmarks.ps1 -VideoPath .\videos\simple_walking.mp4" -ForegroundColor DarkGray
Write-Host "2. Slow Benchmark (15-30 min):" -ForegroundColor Gray
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all" -ForegroundColor DarkGray
Write-Host "3. Telecharger videos:" -ForegroundColor Gray
Write-Host "   .\scripts\download_test_videos.ps1" -ForegroundColor DarkGray
Write-Host "4. Documentation:" -ForegroundColor Gray
Write-Host "   Get-Content .\benchmarks\README.md" -ForegroundColor DarkGray

Write-Host "`n[DEBUT] POUR COMMENCER:" -ForegroundColor Cyan
Write-Host "1. Place tes videos MP4 dans .\videos\" -ForegroundColor White
Write-Host "2. OU telecharge des videos: .\scripts\download_test_videos.ps1" -ForegroundColor White
Write-Host "3. Lance ton premier benchmark!" -ForegroundColor White

Write-Host "`n[INFO] VIDEOS OSTRICH:" -ForegroundColor Yellow
Write-Host "Si tu as genere ground truth v2 avec Ostrich:" -ForegroundColor White
Write-Host "1. Mets les videos dans .\videos\" -ForegroundColor Gray
Write-Host "2. Mets les JSON ground truth dans .\datasets\ground_truth_v2\" -ForegroundColor Gray

Write-Host "`n[FIN] TERMINE!" -ForegroundColor Green

# Nettoyer test directory
if (Test-Path $testDir) {
    Remove-Item $testDir -Recurse -Force -ErrorAction SilentlyContinue
}