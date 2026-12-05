"""Command line entry point for Benchmark v2."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

from .case import CaseSpec
from .levels import (
    ALL_VARIANTS,
    LEVELS,
    MODEL_ONNX_320,
    MODEL_ONNX_640,
    MODEL_PT,
    REPO_ROOT,
    video_paths,
)
from .resources import constraint_support
from .runner import DEFAULT_OUT_DIR, _skip_reason, run_level, run_one

NOTEBOOK_PATH = REPO_ROOT / "notebooks" / "benchmark_v2.ipynb"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m benchmarks.v2",
        description="Sentinel Benchmark v2: seven campaign levels, GT metrics, constraints and reports.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list levels and detector variants")
    sub.add_parser("check", help="check videos, ground truth, models and dependencies")

    export = sub.add_parser(
        "export-models",
        help="export the fixed-size ONNX models used by the onnx/openvino variants",
    )
    export.add_argument("--force", action="store_true", help="re-export existing models")

    run = sub.add_parser("run", help="run one campaign level")
    run.add_argument("--level", required=True, choices=[level.name for level in LEVELS])
    run.add_argument("--out", default=DEFAULT_OUT_DIR)
    run.add_argument("--variants", nargs="*", choices=ALL_VARIANTS)
    run.add_argument("--video", action="append", dest="videos")
    run.add_argument("--reps", type=int)
    run.add_argument("--frame-limit", type=int)
    run.add_argument("--sample-fps", type=float)
    run.add_argument("--free", action="store_true", help="disable 15 fps pacing")
    run.add_argument("--paced", action="store_true", help="force 15 fps pacing")
    run.add_argument("--force", action="store_true", help="rerun completed cases")
    run.add_argument(
        "--in-process", action="store_true", help="do not isolate cases in child processes"
    )

    one = sub.add_parser("_one", help="internal child-process entry point")
    one.add_argument("--spec", required=True)

    report = sub.add_parser("report", help="regenerate CSV, Markdown and HTML outputs")
    report.add_argument("--out", default=DEFAULT_OUT_DIR)

    recompute = sub.add_parser(
        "recompute",
        help="recompute metrics from stored predictions (for example when GT v3 arrives)",
    )
    recompute.add_argument("--out", default=DEFAULT_OUT_DIR)
    recompute.add_argument("--gt-dir", help="directory containing the new GT JSON files")

    notebook = sub.add_parser("notebook", help="execute the Jupyter analysis notebook")
    notebook.add_argument("--out", default=DEFAULT_OUT_DIR)
    notebook.add_argument("--execute", action="store_true")
    return parser


def _list() -> int:
    print("Levels:")
    for level in LEVELS:
        constraints = "1 core + 1 GB" if level.constraints else "none"
        pacing = "paced" if level.realtime else "free-run"
        videos = len(video_paths(level))
        cases = len(level.variants) * videos * level.reps
        print(
            f"  {level.name:<12} cases={cases:>3} "
            f"limit={level.frame_limit or 'all':>4} constraints={constraints:<13} "
            f"{pacing:<8} {level.description}"
        )
    print("\nVariants:")
    for name in ALL_VARIANTS:
        print(f"  {name}")
    return 0


def _check() -> int:
    print("Sentinel Benchmark v2 readiness")
    print(f"  repository: {REPO_ROOT}")
    print(f"  python: {sys.version.split()[0]}")
    support = constraint_support()
    print(
        f"  constraints: Job Objects={support['windows_job_objects']} "
        f"affinity={support['cpu_affinity']} cores={support['logical_cores']}"
    )
    print(f"  model .pt: {'OK' if MODEL_PT.is_file() else 'MISSING'} {MODEL_PT}")
    for size, model in ((320, MODEL_ONNX_320), (640, MODEL_ONNX_640)):
        print(f"  model .onnx {size}: {'OK' if model.is_file() else 'MISSING'} {model}")
    for package in (
        "onnxruntime",
        "openvino",
        "psutil",
        "matplotlib",
        "nbformat",
        "nbclient",
        "ipykernel",
    ):
        found = importlib.util.find_spec(package) is not None
        print(f"  package {package}: {'OK' if found else 'MISSING'}")
    gt_dirs = [
        REPO_ROOT / "datasets" / "ground_truth_v3",
        REPO_ROOT / "datasets" / "ground_truth_v2",
    ]
    print("  ground truth:")
    for directory in gt_dirs:
        count = len(list(directory.glob("*.json"))) if directory.is_dir() else 0
        print(f"    {directory.name}: {count} JSON file(s)")
    print("  levels:")
    for level in LEVELS:
        missing = []
        for variant in level.selected_variants():
            spec = CaseSpec(
                level=level.name,
                variant=variant.name,
                video=str(REPO_ROOT / "videos" / "BDCdroneE1.mp4"),
            )
            reason = _skip_reason(spec)
            if reason and reason not in missing:
                missing.append(reason)
        suffix = f" warnings={'; '.join(missing)}" if missing else " OK"
        print(f"    {level.name:<12}{suffix}")
    print("\nRun a first calibration with: python -m benchmarks.v2 run --level smoke")
    return 0


def _export_models(args) -> int:
    if not MODEL_PT.is_file():
        print(f"model not found: {MODEL_PT}")
        return 1
    from ultralytics import YOLO

    targets = ((320, MODEL_ONNX_320), (640, MODEL_ONNX_640))
    for size, target in targets:
        if target.is_file() and not args.force:
            print(f"[SKIP] {target} already exists (use --force to re-export)")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        print(f"[EXPORT] imgsz={size} -> {target}")
        exported = Path(YOLO(str(MODEL_PT)).export(format="onnx", imgsz=size, opset=12))
        exported.replace(target)
        print(f"[OK] {target} ({target.stat().st_size / (1024 * 1024):.1f} MB)")
    return 0


def _run(args) -> int:
    realtime = None
    if args.free and args.paced:
        print("--free and --paced are mutually exclusive")
        return 2
    if args.free:
        realtime = False
    elif args.paced:
        realtime = True
    results = run_level(
        args.level,
        out_dir=args.out,
        variants=args.variants,
        videos=args.videos,
        reps=args.reps,
        frame_limit=args.frame_limit,
        sample_fps=args.sample_fps,
        realtime=realtime,
        force=args.force,
        in_process=args.in_process,
    )
    counts = {}
    for result in results:
        status = (result or {}).get("status", "missing")
        counts[status] = counts.get(status, 0) + 1
    print(f"[DONE] {json.dumps(counts, ensure_ascii=True)}")
    print(f"[REPORT] {Path(args.out).resolve() / 'report.md'}")
    print(f"[DASHBOARD] {Path(args.out).resolve() / 'dashboard.html'}")
    return 0


def _notebook(args) -> int:
    if not NOTEBOOK_PATH.is_file():
        print(f"notebook not found: {NOTEBOOK_PATH}")
        return 1
    if not args.execute:
        print(NOTEBOOK_PATH)
        return 0
    try:
        import nbformat
        from nbclient import NotebookClient
    except ImportError:
        print('Jupyter execution requires: pip install -e ".[bench]"')
        return 1
    out_dir = Path(args.out).resolve()
    os.environ["SENTINEL_BENCHMARK_DIR"] = str(out_dir)
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=600,
        kernel_name="python3",
        resources={"metadata": {"path": str(NOTEBOOK_PATH.parent)}},
    )
    client.execute()
    executed = out_dir / "benchmark_v2_executed.ipynb"
    executed.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, executed)
    print(executed)
    return 0


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "list":
        return _list()
    if args.command == "check":
        return _check()
    if args.command == "export-models":
        return _export_models(args)
    if args.command == "run":
        return _run(args)
    if args.command == "_one":
        return run_one(args.spec)
    if args.command == "report":
        from .report import generate

        summary = generate(args.out)
        print(json.dumps(summary["counts"], ensure_ascii=True))
        print(Path(args.out).resolve() / "report.md")
        return 0
    if args.command == "recompute":
        from .recompute import recompute_all

        outcomes = recompute_all(args.out, args.gt_dir)
        print(json.dumps(outcomes, ensure_ascii=True, sort_keys=True))
        print(Path(args.out).resolve() / "report.md")
        return 0
    if args.command == "notebook":
        return _notebook(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
