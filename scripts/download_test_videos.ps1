# Compatibility wrapper. The nine benchmark videos are tracked in the repository.
# This script no longer downloads unverified media; it only checks the local files.
param(
    [string]$OutputDir = "./videos",
    [switch]$OstrichOnly
)

Write-Host "[CHECK] BENCHMARK VIDEO AVAILABILITY" -ForegroundColor Cyan
Write-Host "===================================="

if ($OstrichOnly) {
    Write-Host "[WARN] -OstrichOnly is deprecated; all tracked benchmark videos are checked." -ForegroundColor Yellow
}

$expected = @(
    "BDCdroneE1.mp4",
    "BDCdroneE2.mp4",
    "BDCdroneE3.mp4",
    "BDCdroneE4.mp4",
    "BDCdroneE5.mp4",
    "BDCdroneE6.mp4",
    "BDCdroneE7.mp4",
    "CRSbdcE1.mp4",
    "CRSbdcE2.mp4"
)

$missing = 0
foreach ($name in $expected) {
    $path = Join-Path $OutputDir $name
    if (Test-Path $path) {
        $sizeMB = [math]::Round((Get-Item $path).Length / 1MB, 2)
        Write-Host "   [OK] $name ($sizeMB MB)" -ForegroundColor Green
    } else {
        Write-Host "   [ERROR] Missing: $path" -ForegroundColor Red
        $missing++
    }
}

Write-Host ""
if ($missing -gt 0) {
    Write-Host "[ERROR] $missing tracked video(s) missing." -ForegroundColor Red
    Write-Host "       Restore them with: git restore -- videos" -ForegroundColor Yellow
    exit 1
}

Write-Host "[OK] All tracked benchmark videos are present." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath `".\videos\BDCdroneE1.mp4`" -FastDuration 10"
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -SlowDuration 5"
exit 0
