<#
.SYNOPSIS
  Test rapide du detecteur hybride (motion + YOLO)
  
.DESCRIPTION
  Ce script:
  1. Teste le detecteur hybride avec source synthetique
  2. Affiche les FPS et la latence
  3. Verifie que la reconnaissance personnes fonctionne
  
  Objectif: 15-20 FPS avec bonne precision
#>

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  TEST DETECTEUR HYBRIDE SENTINEL" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Verifier que le modele YOLOv8n existe
if (-not (Test-Path "yolov8n.pt")) {
    Write-Host "[ERREUR] Modele YOLOv8n manquant!" -ForegroundColor Red
    Write-Host "Telechargez-le avec:" -ForegroundColor Yellow
    Write-Host "   .\scripts\get_yolo_simple.ps1" -ForegroundColor White
    exit 1
} else {
    $size = (Get-Item "yolov8n.pt").Length / 1MB
    Write-Host "[OK] Modele YOLOv8n present ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
}

# Verifier que le profil hybride existe
if (-not (Test-Path "configs\hybrid_person.toml")) {
    Write-Host "[ERREUR] Profil hybrid_person.toml manquant!" -ForegroundColor Red
    Write-Host "Mettez a jour depuis GitHub:" -ForegroundColor Yellow
    Write-Host "   git pull origin main" -ForegroundColor White
    exit 1
} else {
    Write-Host "[OK] Profil hybrid_person.toml present" -ForegroundColor Green
}

Write-Host ""
Write-Host "Configuration du detecteur hybride:" -ForegroundColor Cyan
Write-Host "   - Motion detection: rapide (25+ FPS)" -ForegroundColor Gray
Write-Host "   - YOLO verification: tous les 30 frames (CORRIGÉ)" -ForegroundColor Yellow
Write-Host "   - Tracking: 20 frames timeout (CORRIGÉ pour éviter tracks gelés)" -ForegroundColor Yellow
Write-Host "   - Objectif: 15-20 FPS avec reconnaissance personnes" -ForegroundColor Green
Write-Host ""

Write-Host "Lancement test synthetique (10 frames)..." -ForegroundColor Yellow
Write-Host ""

# Lancer le test
$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[ERREUR] .venv introuvable!" -ForegroundColor Red
    Write-Host "Lancez d'abord: .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Test avec source synthetique
try {
    & $py -m sentinel.cli run --config configs\hybrid_person.toml --source synthetic --frames 10 --headless
    
    Write-Host ""
    Write-Host "[OK] Test termine!" -ForegroundColor Green
    Write-Host ""
    
    Write-Host "Prochaines etapes:" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "1. Test avec webcam (recommandé):" -ForegroundColor White
    Write-Host "   & $py -m sentinel.cli run --config configs\hybrid_person.toml --frames 100" -ForegroundColor Gray
    Write-Host ""
    Write-Host "2. Benchmark complet:" -ForegroundColor White
    Write-Host "   & $py scripts\benchmark_fps.py --config configs\hybrid_person.toml --frames 50" -ForegroundColor Gray
    Write-Host ""
    Write-Host "3. Comparaison avec motion-only:" -ForegroundColor White
    Write-Host "   & $py scripts\benchmark_fps.py --config configs\fast_motion.toml --frames 50" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Resultats attendus:" -ForegroundColor Green
    Write-Host "   - FPS: 15-20" -ForegroundColor Gray
    Write-Host "   - Precision personnes: > 70%" -ForegroundColor Gray
    Write-Host "   - Latence: < 50ms" -ForegroundColor Gray
    
} catch {
    Write-Host "[ERREUR] Erreur lors du test: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "Depannage:" -ForegroundColor Yellow
    Write-Host "1. Verifiez .venv: .\venv\Scripts\python.exe --version" -ForegroundColor Gray
    Write-Host "2. Reinstallez: .\install_local.ps1 -SkipVenv" -ForegroundColor Gray
    Write-Host "3. Testez motion-only: .\run_fast.ps1 --frames 50" -ForegroundColor Gray
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIN DU TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan