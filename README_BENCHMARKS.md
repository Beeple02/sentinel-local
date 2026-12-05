# Sentinel benchmarks

The benchmark suite measures detector throughput, latency, detection stability,
and ground-truth precision/recall. Results are machine-specific; treat them as a
baseline, not a guarantee.

> Benchmark v2 is the current suite: seven levels, eleven variants, GT v2/v3
> handling, real resource constraints, reports and a Jupyter notebook. See
> [benchmarks/v2/README.md](benchmarks/v2/README.md). The v1 scripts and results
> below are preserved unchanged.

## Prerequisites

- Python 3.11+ and the project environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,bench]"
```

- At least one real MP4 video. This repository tracks nine videos in `videos\`.
- For hybrid/YOLO runs, `yolov8n.pt` in the repository root. It is not tracked;
  see [docs/models.md](docs/models.md) for the verified download and SHA-256.
- `psutil` is optional. Without it, CPU/RSS fields stay at zero.

Optional extras:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[onnx]"
.\.venv\Scripts\python.exe -m pip install -e ".[openvino]"
```

## Fast benchmark

The fast benchmark requires a real video file. It does not accept `synthetic`.

```powershell
.\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath ".\videos\BDCdroneE1.mp4" -FastDuration 10
```

Direct Python form:

```powershell
.\.venv\Scripts\python.exe -m benchmarks.fast_benchmark `
    --video ".\videos\BDCdroneE1.mp4" `
    --duration 10 `
    --models motion,yolo,hybrid `
    --output-dir ".\benchmark_results"
```

Options:

| Option | Meaning |
|---|---|
| `--video` | Real MP4 file (required) |
| `--duration` | Seconds per model (default 60) |
| `--models` | Comma-separated list: `motion`, `yolo`, `hybrid` |
| `--output-dir` | CSV/JSON/Markdown output directory |
| `--target-fps` | FPS target used for the `target_fps_achieved` flag |
| `--gt` | Explicit Ostrich v2 ground-truth JSON |
| `--iou-threshold` | IoU threshold for a true positive (default 0.5) |

Ground truth is discovered automatically at
`datasets\ground_truth_v2\ostrich_v2_gt_<video-stem>.json`.

## Slow/comprehensive benchmark

The slow benchmark discovers every `*.mp4` in `--videos-dir`, maps ground truth
by file stem, and runs the selected models on each video.

```powershell
# All tracked videos, short duration for a smoke test
.\benchmarks\run_benchmarks.ps1 -SlowOnly -SlowDuration 5

# One video
.\.venv\Scripts\python.exe -m benchmarks.slow_benchmark `
    --video ".\videos\BDCdroneE1.mp4" `
    --duration 5 `
    --models motion
```

Options:

| Option | Meaning |
|---|---|
| `--videos-dir` | Directory scanned for `*.mp4` (default `./videos`) |
| `--video` | Benchmark one file instead of the directory |
| `--duration` | Maximum seconds per scenario (default 300) |
| `--models` | Space-separated list: `motion yolo hybrid` |
| `--output-dir` | JSON/CSV/Markdown output directory |
| `--scenario` | Accepted for compatibility; all discovered videos run |

The slow run includes 10-second pauses between models and 30-second pauses
between videos. Use a short `--duration` and a single video when validating the
setup.

## Metrics

- Throughput: average FPS, 5th/95th percentile FPS.
- Latency: mean, standard deviation, 95th percentile, jitter.
- Detection quality: TP/FP/FN at IoU thresholds, precision, recall, F1, AP@0.5.
- Stability: variation in detections per frame, confidence and box-size stats.
- Resources: process CPU and RSS when `psutil` is installed.

Ground truth uses the Ostrich v2 format:

```json
{"frames": {"frame_000208": [{"bbox": [x, y, w, h]}, ...]}}
```

## Output

```text
benchmark_results\
  benchmark_fast_<timestamp>.csv
  benchmark_fast_<timestamp>.json
  benchmark_fast_<timestamp>.md
  benchmark_comprehensive_<timestamp>.json
  benchmark_summary_<timestamp>.csv
  benchmark_report_<timestamp>.md
```

## Measured baseline

On the development Windows CPU, a 1-second fast run on `BDCdroneE1.mp4` measured:

- motion: about 22 FPS, 36 ms latency;
- hybrid (YOLO check every 30 frames): about 6 FPS, 150 ms latency;
- yolo: slower than real time on CPU.

Earlier runs measured motion around 14 FPS and hybrid around 13 FPS. The spread
depends on CPU load, detector settings, and whether the YOLO model is cached.

These values are a baseline for this machine, not a performance promise. The
motion detector reports moving blobs, not semantic people; high FP counts on the
Ostrich footage are expected until detector/metric improvements land.

## Troubleshooting

| Symptom | Action |
|---|---|
| `Fichier video non trouve` | Pass a real MP4 path; `synthetic` is not a video |
| `Aucune video de test trouvee` | Put MP4 files in `videos\` or pass `--video` |
| `yolov8n.pt` missing | Run `scripts\download_yolo.py` |
| `psutil` missing | Install `.[bench]`; CPU/RSS stay zero otherwise |
| Slow run takes too long | Reduce `--duration`, use `--video`, or select one model |

Environment-variable overrides and buffer flags from older drafts were never
implemented. Use the CLI options above instead.
