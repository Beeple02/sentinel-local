# Benchmark videos and ground truth

This repository tracks nine benchmark MP4 files and their Ostrich v2 ground-truth
JSON files. They are part of the checkout; no download step is required.

## Tracked media

| Video | Size (bytes) | Size (MiB) | Ground truth |
|---|---:|---:|---|
| `BDCdroneE1.mp4` | 4,152,659 | 3.96 | `ostrich_v2_gt_BDCdroneE1.json` |
| `BDCdroneE2.mp4` | 1,769,702 | 1.69 | `ostrich_v2_gt_BDCdroneE2.json` |
| `BDCdroneE3.mp4` | 3,396,534 | 3.24 | `ostrich_v2_gt_BDCdroneE3.json` |
| `BDCdroneE4.mp4` | 2,942,513 | 2.81 | `ostrich_v2_gt_BDCdroneE4.json` |
| `BDCdroneE5.mp4` | 867,869 | 0.83 | `ostrich_v2_gt_BDCdroneE5.json` |
| `BDCdroneE6.mp4` | 3,909,292 | 3.73 | `ostrich_v2_gt_BDCdroneE6.json` |
| `BDCdroneE7.mp4` | 3,105,228 | 2.96 | `ostrich_v2_gt_BDCdroneE7.json` |
| `CRSbdcE1.mp4` | 8,686,942 | 8.28 | `ostrich_v2_gt_CRSbdcE1.json` |
| `CRSbdcE2.mp4` | 3,460,968 | 3.30 | `ostrich_v2_gt_CRSbdcE2.json` |
| **Total** | **32,291,707** | **30.80** | 9 JSON files |

The largest file is 8.69 MB (decimal), smaller than older documentation claimed.

## Ignore policy

- The nine existing MP4 files are tracked deliberately, even though `.gitignore`
  contains `*.mp4`.
- New media files are ignored by default and stay local. Adopting Git LFS is an
  owner policy decision and is not configured here.
- Ground-truth JSON under `datasets/ground_truth_v2/` is versioned. The
  directory ignore files are UTF-8 and include an explicit exception for it.
- Do not delete or rewrite tracked videos or ground-truth JSON during cleanup.

Verify the tracked set with:

```powershell
git ls-files videos datasets/ground_truth_v2
```

## Ground-truth pairing

The benchmarks map a video to ground truth by file stem:

```text
videos\<stem>.mp4
datasets\ground_truth_v2\ostrich_v2_gt_<stem>.json
```

The fast benchmark also accepts an explicit `--gt` path. The slow benchmark
discovers every `*.mp4` in `--videos-dir` and attaches the matching ground truth
when it exists.

## Running the benchmarks

```powershell
# Fast benchmark on one tracked video
.\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath ".\videos\BDCdroneE1.mp4" -FastDuration 10

# Slow benchmark over every tracked video (use a short duration while testing)
.\benchmarks\run_benchmarks.ps1 -SlowOnly -SlowDuration 5

# Direct Python entry points
.\.venv\Scripts\python.exe -m benchmarks.fast_benchmark --video ".\videos\BDCdroneE1.mp4" --duration 10 --models motion,yolo,hybrid
.\.venv\Scripts\python.exe -m benchmarks.slow_benchmark --videos-dir ".\videos" --duration 5 --models motion
```

Hybrid and YOLO runs need `yolov8n.pt` in the repository root. The model is not
tracked; see [docs/models.md](docs/models.md) for the verified download command and SHA-256.

## Reinstalling or updating

The old `CLEAN_REINSTALL*.ps1` scripts no longer delete files or reset Git. They
now run the read-only `scripts/verify_install.ps1`. To update safely:

```powershell
git pull --ff-only origin main
.\scripts\verify_install.ps1
```
