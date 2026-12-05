<#
.SYNOPSIS
  Quick smoke test for the hybrid detector (motion + periodic YOLO).

.DESCRIPTION
  Checks that yolov8n.pt and configs\hybrid_person.toml exist, then runs the
  hybrid pipeline on the synthetic source for 10 frames. It reports the measured
  FPS and latency; those values depend on the machine and detector settings.

.EXAMPLE
  .\TEST_HYBRID.ps1
#>

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  HYBRID DETECTOR SMOKE TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path "yolov8n.pt")) {
    Write-Host "[ERROR] yolov8n.pt is missing." -ForegroundColor Red
    Write-Host "Download it with:" -ForegroundColor Yellow
    Write-Host "   .\scripts\get_yolo_simple.ps1" -ForegroundColor White
    exit 1
}
$size = (Get-Item "yolov8n.pt").Length / 1MB
Write-Host ("[OK] yolov8n.pt present ({0:N2} MB, untracked)" -f $size) -ForegroundColor Green

if (-not (Test-Path "configs\hybrid_person.toml")) {
    Write-Host "[ERROR] configs\hybrid_person.toml is missing." -ForegroundColor Red
    Write-Host "Restore it with: git restore -- configs\hybrid_person.toml" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] configs\hybrid_person.toml present" -ForegroundColor Green

Write-Host ""
Write-Host "Hybrid profile:" -ForegroundColor Cyan
Write-Host "   - Motion detection runs every frame" -ForegroundColor Gray
Write-Host "   - YOLO verification interval comes from the profile" -ForegroundColor Gray
Write-Host "   - Track timeout comes from the profile" -ForegroundColor Gray
Write-Host ""

Write-Host "[START] Synthetic smoke test (10 frames)..." -ForegroundColor Yellow
Write-Host ""

$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[ERROR] .venv is missing." -ForegroundColor Red
    Write-Host "Create it with: py -3.11 -m venv .venv" -ForegroundColor Yellow
    exit 1
}

try {
    & $py -m sentinel.cli run --config configs\hybrid_person.toml --source synthetic --frames 10 --headless
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Hybrid smoke test failed with exit code $LASTEXITCODE" -ForegroundColor Red
        exit $LASTEXITCODE
    }

    Write-Host ""
    Write-Host "[OK] Hybrid smoke test completed." -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "   1. Webcam:   & $py -m sentinel.cli run --config configs\hybrid_person.toml --frames 100"
    Write-Host "   2. Benchmark: & $py scripts\benchmark_fps.py --config configs\hybrid_person.toml --frames 50"
    Write-Host "   3. Compare motion-only: & $py scripts\benchmark_fps.py --config configs\fast_motion.toml --frames 50"
    Write-Host ""
    Write-Host "No FPS, precision, or latency threshold is guaranteed; use the measured output." -ForegroundColor Gray
} catch {
    Write-Host "[ERROR] Hybrid smoke test failed: $_" -ForegroundColor Red
    Write-Host ""
    Write-Host "Troubleshooting:" -ForegroundColor Yellow
    Write-Host "   1. Check .venv: .venv\Scripts\python.exe --version" -ForegroundColor Gray
    Write-Host "   2. ReRun: .\scripts\verify_install.ps1" -ForegroundColor Gray
    Write-Host "   3. Motion-only: .\run_fast.ps1 --frames 50" -ForegroundColor Gray
    exit 1
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  END OF TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
