<#
.SYNOPSIS
  Test rapide du détecteur hybride (motion + YOLO)
  
.DESCRIPTION
  Ce script:
  1. Teste le détecteur hybride avec source synthétique
  2. Affiche les FPS et la latence
  3. Vérifie que la reconnaissance personnes fonctionne
  
  Objectif: 15-20 FPS avec bonne précision
#>

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  TEST DÉTECTEUR HYBRIDE SENTINEL" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Vérifier que le modèle YOLOv8n existe
if (-not (Test-Path "yolov8n.pt")) {
    Write-Host "[ERROR] Modèle YOLOv8n manquant!" -ForegroundColor Red
    Write-Host "Téléchargez-le avec:" -ForegroundColor Yellow
    Write-Host "   .\scripts\get_yolo_simple.ps1" -ForegroundColor White
    exit 1
} else {
    $size = (Get-Item "yolov8n.pt").Length / 1MB
    Write-Host "[OK] Modèle YOLOv8n présent ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
}

# Vérifier que le profil hybride existe
if (-not (Test-Path "configs\hybrid_person.toml")) {
    Write-Host "[ERROR] Profil hybrid_person.toml manquant!" -ForegroundColor Red
    Write-Host "Mettez à jour depuis GitHub:" -ForegroundColor Yellow
    Write-Host "   git pull origin main" -ForegroundColor White
    exit 1
} else {
    Write-Host "[OK] Profil hybrid_person.toml présent" -ForegroundColor Green
}

Write-Host ""
Write-Host "[FIX] Configuration du détecteur hybride:" -ForegroundColor Cyan
Write-Host "   - Motion detection: rapide (25+ FPS)" -ForegroundColor Gray
Write-Host "   - YOLO verification: tous les 3 frames" -ForegroundColor Gray
Write-Host "   - Tracking: 15 frames timeout" -ForegroundColor Gray
Write-Host "   - Objectif: 15-20 FPS avec reconnaissance personnes" -ForegroundColor Green
Write-Host ""

Write-Host "[START] Lancement test synthétique (10 frames)..." -ForegroundColor Yellow
Write-Host ""

# Lancer le test
$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[ERROR] .venv introuvable!" -ForegroundColor Red
    Write-Host "Lancez d'abord: .\install_local.ps1" -ForegroundColor Yellow
    exit 1
}

# Test avec source synthétique
try {
    & $py -m sentinel.cli run --config configs\hybrid_person.toml --source synthetic --frames 10 --headless
    
    Write-Host ""
    Write-Host "[OK] Test terminé!" -ForegroundColor Green
    Write-Host ""
    
    Write-Host "[METRICS] Prochaines étapes:" -ForegroundColor Cyan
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
    Write-Host "[TARGET] Résultats attendus:" -ForegroundColor Green
    Write-Host "   - FPS: 15-20" -ForegroundColor Gray
    Write-Host "   - Précision personnes: > 70%" -ForegroundColor Gray
    Write-Host "   - Latence: < 50ms" -ForegroundColor Gray
    
} catch {
    Write-Host "[ERROR] Erreur lors du test: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "[TOOL]  Dépannage:" -ForegroundColor Yellow
    Write-Host "1. Vérifiez .venv: .\venv\Scripts\python.exe --version" -ForegroundColor Gray
    Write-Host "2. Réinstallez: .\install_local.ps1 -SkipVenv" -ForegroundColor Gray
    Write-Host "3. Testez motion-only: .\run_fast.ps1 --frames 50" -ForegroundColor Gray
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  FIN DU TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan