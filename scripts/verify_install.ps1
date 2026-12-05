<#
.SYNOPSIS
  Non-destructive installation checks for Sentinel.

.DESCRIPTION
  Verifies the Python environment, required imports, tracked configuration
  files, benchmark media/ground-truth pairing, and optional model presence.
  This script never deletes, moves, or rewrites repository files.

.EXAMPLE
  .\scripts\verify_install.ps1
#>

$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

$errors = 0
$warnings = 0

function Ok([string]$message) {
    Write-Host "[OK] $message" -ForegroundColor Green
}

function Warn([string]$message) {
    Write-Host "[WARN] $message" -ForegroundColor Yellow
    $script:warnings++
}

function Fail([string]$message) {
    Write-Host "[ERROR] $message" -ForegroundColor Red
    $script:errors++
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  SENTINEL INSTALL VERIFICATION" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Repository: $repo"
Write-Host ""

$python = Join-Path $repo ".venv\Scripts\python.exe"
if (Test-Path $python) {
    Ok "Virtual environment found: .venv"
    $version = & $python --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Ok "Python: $version"
    } else {
        Fail "The .venv interpreter does not run"
    }

    & $python -c "import sentinel, numpy, cv2, zmq, msgpack" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Ok "Core imports: sentinel, numpy, cv2, zmq, msgpack"
    } else {
        Fail "Core imports failed; run: .venv\Scripts\python.exe -m pip install -e ."
    }

    & $python -c "import psutil" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Ok "Optional benchmark dependency: psutil"
    } else {
        Warn "psutil is missing; slow benchmark CPU/RSS metrics stay at zero"
    }

    & $python -c "import openvino" 2>$null
    if ($LASTEXITCODE -eq 0) {
        Ok "Optional OpenVINO runtime is installed"
    } else {
        Warn "OpenVINO is not installed; detector='openvino' is unavailable"
    }
} else {
    Fail "Virtual environment missing: .venv\Scripts\python.exe"
    Write-Host "       Create it with: py -3.11 -m venv .venv"
}

Write-Host ""
Write-Host "Configuration files:"
$configFiles = @(
    "configs\laptop.toml",
    "configs\rpi.toml",
    "configs\person.toml",
    "configs\fast_motion.toml",
    "configs\fast_person.toml",
    "configs\hybrid_person.toml",
    "configs\remote-console.toml",
    "configs\benchmark_light.toml",
    "configs\benchmark_motion.toml"
)
foreach ($config in $configFiles) {
    if (Test-Path $config) {
        Ok $config
    } else {
        Fail "Missing configuration: $config"
    }
}

Write-Host ""
Write-Host "Benchmark media and ground truth:"
$videos = @(Get-ChildItem -Path "videos" -Filter "*.mp4" -File -ErrorAction SilentlyContinue)
if ($videos.Count -eq 0) {
    Warn "No MP4 videos in videos\; benchmarks need at least one real video"
} else {
    Ok "$($videos.Count) MP4 video(s) found in videos\"
    foreach ($video in $videos) {
        $gt = Join-Path "datasets\ground_truth_v2" ("ostrich_v2_gt_{0}.json" -f $video.BaseName)
        if (Test-Path $gt) {
            Ok "Ground truth: $gt"
        } else {
            Warn "No ground truth for $($video.Name) (expected $gt)"
        }
    }
}

Write-Host ""
Write-Host "Optional local model:"
if (Test-Path "yolov8n.pt") {
    $size = (Get-Item "yolov8n.pt").Length / 1MB
    Ok ("yolov8n.pt present ({0:N2} MB, untracked)" -f $size)
    $hash = (Get-FileHash -Algorithm SHA256 "yolov8n.pt").Hash.ToLowerInvariant()
    Write-Host "       SHA-256: $hash"
} else {
    Warn "yolov8n.pt missing; hybrid and YOLO benchmarks require it"
}

Write-Host ""
Write-Host "Suggested commands (nothing is executed automatically):"
Write-Host "  .venv\Scripts\python.exe -m pytest -q"
Write-Host "  .venv\Scripts\python.exe -m compileall -q src tests benchmarks scripts"
Write-Host "  .venv\Scripts\python.exe -m sentinel.cli run --source synthetic --headless --frames 5 --no-record"
Write-Host "  .\benchmarks\run_benchmarks.ps1 -FastOnly -FastDuration 1"
Write-Host "  git pull --ff-only origin main"
Write-Host ""

if ($errors -gt 0) {
    Write-Host "[ERROR] $errors error(s), $warnings warning(s)" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Verification complete: 0 errors, $warnings warning(s)" -ForegroundColor Green
exit 0
