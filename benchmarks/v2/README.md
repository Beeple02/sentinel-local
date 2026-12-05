# Sentinel Benchmark v2

Benchmark v2 is the reproducible campaign suite that sits next to the legacy v1
scripts. It measures the real Sentinel detectors, the authoritative `World`
tracker and the `RuleEngine`, and it writes enough per-frame data to recompute
tracking metrics later.

## What is measured

- Detection: TP/FP/FN, precision, recall, F1, AP@0.5 and per-class AP when GT
  classes exist.
- Tracking: MOTA, IDSW, Frag and an approximate IDF1 from GT v3 track ids.
  Tracking is explicitly `N/A - GT v3 required` for GT v2.
- Events: zone-intrusion and line-crossing counts, unique tracks and events per
  minute. There is no event-level ground truth, so this is a count baseline, not
  an accuracy score.
- Resources: process RSS, process CPU, system CPU, peak RSS, memory-limit
  enforcement and pacing deadline misses.
- Timing: wall FPS, compute FPS (busy time only), mean/p50/p95/p99 latency and
  detector-only latency.

The v1 defect where the fast benchmark slept toward `target_fps` is not repeated.
Free-run levels never sleep in the frame loop. Paced levels sleep only to model a
15 fps source and report deadline misses separately from processing capacity.

## Levels

| Level | Videos | Frames per video | Variants | Reps | Constraints | Pacing |
|---|---|---:|---:|---:|---|---|
| `smoke` | BDCdroneE1 | 60 | 2 | 1 | none | free |
| `fast-simple` | CRSbdcE1 | 120 | 4 | 1 | none | free |
| `fast-full` | all 9 | 120 | 11 | 1 | none | free |
| `medium` | all 9 | all sampled | 11 | 1 | none | free |
| `long` | all 9 | all sampled | 11 | 3 | none | free |
| `stress` | BDCdroneE1, CRSbdcE1 | 300 | 6 | 1 | 1 core + 1 GB | 15 fps |
| `full` | all 9 | all sampled | 11 | 3 | 1 core + 1 GB | 15 fps |

`all sampled` means the source is sampled at 15 fps by default: a 60 fps video
uses every fourth frame, a 30 fps video every second frame. `--sample-fps 0`
processes every native frame.

## Variants

| Variant | Detector | Notes |
|---|---|---|
| `null` | none | Baseline for tracker/rules overhead |
| `motion` | MOG2 | `min_area=500` |
| `motion-sensitive` | MOG2 | `min_area=200` |
| `yolo-320` | Ultralytics YOLOv8n | 320 input, `.pt` |
| `yolo-640` | Ultralytics YOLOv8n | 640 input, `.pt` |
| `hybrid-30` | motion + YOLO | YOLO check every 30 frames |
| `hybrid-10` | motion + YOLO | YOLO check every 10 frames |
| `onnx-320` | ONNX Runtime | `models/yolov8n.onnx`, fixed 320 input |
| `onnx-640` | ONNX Runtime | `models/yolov8n-640.onnx`, fixed 640 input |
| `openvino-320` | OpenVINO | reads `models/yolov8n.onnx` directly |
| `openvino-640` | OpenVINO | reads `models/yolov8n-640.onnx` directly |

The ONNX graphs have a fixed input size, so the 320 and 640 variants cannot share
one file. `export-models` exports both from `yolov8n.pt`; a missing model makes the
affected case `skipped` instead of silently substituting another graph.

## Commands

```powershell
# Readiness and level listing
.\.venv\Scripts\python.exe -m benchmarks.v2 check
.\.venv\Scripts\python.exe -m benchmarks.v2 list

# Export the fixed-size ONNX models if they are missing
.\.venv\Scripts\python.exe -m benchmarks.v2 export-models

# Calibration first
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level smoke
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level fast-simple

# Then the campaign levels
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level fast-full
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level medium
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level long

# Constrained levels
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level stress
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level full
```

Useful overrides:

```powershell
# One explicit video, one variant, 20 frames
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level smoke `
    --video .\videos\CRSbdcE1.mp4 --variants motion --frame-limit 20

# Regenerate reports without rerunning
.\.venv\Scripts\python.exe -m benchmarks.v2 report

# When GT v3 arrives, refresh metrics from stored predictions (no inference)
.\.venv\Scripts\python.exe -m benchmarks.v2 recompute --gt-dir datasets\ground_truth_v3

# Re-run completed cases
.\.venv\Scripts\python.exe -m benchmarks.v2 run --level smoke --force

# Execute the Jupyter notebook against the current results
.\.venv\Scripts\python.exe -m benchmarks.v2 notebook --execute
```

## Outputs

```text
benchmark_results/v2/
  environment.json          machine, packages, git revision
  manifest.json             selected level and cases
  run_log.jsonl             one line per skipped/finished case
  specs/<case>.json         exact child-process input for one case
  results/<case>.json       summary and metrics for one case
  predictions/<case>.json.gz per-frame detections and tracks
  cases.csv                 one row per case
  summary.csv               one row per variant
  summary.json              machine-readable aggregate
  report.md                 readable report and calibration
  dashboard.html            offline HTML dashboard, no external assets
  benchmark_v2_executed.ipynb executed notebook (after `notebook --execute`)
```

## Ground truth

The loader accepts Ostrich v2 and v3 layouts:

- GT v2: boxes only, no class and no track id.
- GT v3: boxes with `class` and `track_id` (several common spellings are
  accepted). The dataset author owns the v3 annotation; this repository does not
  invent or relabel it.

A frame absent from `frames` is unannotated and excluded. A frame present with an
empty list is an annotated empty frame and is eligible for false positives.

Detection metrics are computed on the sampled frame indices only, so a 15 fps
sample is not penalized for the 45 native frames per second it did not process.

When GT v3 becomes available, run `recompute --gt-dir <directory>`. It rereads the
stored `predictions/*.json.gz`, recomputes detection and tracking metrics, updates
the result JSON files and regenerates the reports. No model is loaded and no video
is decoded again.

Portrait videos such as `CRSbdcE1` are resized exactly to 640x360. GT boxes use
independent `x` and `y` scale factors, which matches the exact resize. This is a
deliberate distortion trade-off, documented here rather than hidden in the
metric.

## Constraints

The 1 GB ceiling is a real Windows Job Object using
`JOB_OBJECT_LIMIT_PROCESS_MEMORY`. The run verifies the limit with
`QueryInformationJobObject` and records:

- `job.assigned`
- `job.verified_mb`
- `job.error`

If the assignment fails, the harness records the failure and falls back to an
RSS watchdog. A watchdog is not a hard limit and is labeled as such in the
report. The 1-core constraint uses process affinity. ONNX Runtime, OpenVINO,
OpenCV and torch are restricted to one thread.

A model that exceeds 1 GB and dies is a valid benchmark result. The parent
process records the child return code and stderr tail; a crash is not silently
counted as a successful run.

## Isolation and resume

Each case runs in a child process (`python -m benchmarks.v2 _one --spec ...`), so
an OOM or native crash cannot take down the campaign. The parent skips cases whose
result is already `ok` or `skipped`. Failed and timed-out cases are retried on the
next run. `--in-process` exists for debugging but is not the default.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests benchmarks
.\.venv\Scripts\python.exe -m ruff format --check src tests benchmarks
```

The v2 unit tests cover GT parsing (v2 and v3), empty vs unannotated frames,
IoU/AP/MOTA/IDSW/Frag, class-aware matching, level enumeration, report generation,
GT v3 recomputation from stored predictions and a short end-to-end harness run with
the `null` detector.
