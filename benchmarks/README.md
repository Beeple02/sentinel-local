# Benchmark suite

See [../README_BENCHMARKS.md](../README_BENCHMARKS.md) for the canonical guide.

Quick reference:

```powershell
# Fast benchmark on a tracked video
.\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath ".\videos\BDCdroneE1.mp4" -FastDuration 10

# Slow benchmark over every tracked video (short smoke run)
.\benchmarks\run_benchmarks.ps1 -SlowOnly -SlowDuration 5

# Direct modules
.\.venv\Scripts\python.exe -m benchmarks.fast_benchmark --video ".\videos\BDCdroneE1.mp4" --duration 10 --models motion
.\.venv\Scripts\python.exe -m benchmarks.slow_benchmark --videos-dir ".\videos" --duration 5 --models motion
```

Notes:

- The fast benchmark requires a real MP4; there is no synthetic video fallback.
- The slow benchmark discovers `*.mp4` files and maps ground truth by stem from
  `datasets\ground_truth_v2\ostrich_v2_gt_<stem>.json`.
- `--scenario` is accepted for compatibility; all discovered videos run.
- Hybrid/YOLO need `yolov8n.pt`; see [../docs/models.md](../docs/models.md).
- `psutil` is optional (`.[bench]`) and enables CPU/RSS metrics.
- Output is written to `benchmark_results\` by default.

Measured baseline on the development Windows CPU for a 1-second run on
`BDCdroneE1.mp4`: motion about 22 FPS and hybrid about 6 FPS with a YOLO check
every 30 frames. Earlier runs measured motion around 14 FPS and hybrid around
13 FPS. Treat these as machine-specific baselines, not targets.
