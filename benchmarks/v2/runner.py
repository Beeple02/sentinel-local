"""Campaign orchestration for Benchmark v2.

Each case runs in a child process so a hard memory ceiling or a model crash
cannot take down the campaign, and so a resumed run can safely skip completed
cases.  The parent records return codes, stdout/stderr tails and a ``timeout`` or
``failed`` status instead of hiding a dead child.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import platform
import subprocess
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path

from .case import CaseSpec
from .levels import (
    LEVELS,
    LEVELS_BY_NAME,
    MODEL_PT,
    REPO_ROOT,
    STRESS_STEMS,
    VIDEO_STEMS,
    video_paths,
)
from .resources import constraint_support

DEFAULT_OUT_DIR = "benchmark_results/v2"
MEMORY_LIMIT_MB = 1024
CPU_CORE = 0
log = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _read_json(path: Path):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _write_json_atomic(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=True, indent=2)
        handle.write("\n")
    temporary.replace(path)


def environment() -> dict:
    packages = {}
    for name in (
        "numpy",
        "opencv-python",
        "torch",
        "ultralytics",
        "onnxruntime",
        "openvino",
        "psutil",
        "matplotlib",
        "nbformat",
        "nbclient",
        "ipykernel",
    ):
        try:
            from importlib.metadata import version

            packages[name] = version(name)
        except Exception:  # noqa: BLE001 - missing optional package is informational
            packages[name] = None
    git = {}
    for key, command in (
        ("branch", ["git", "rev-parse", "--abbrev-ref", "HEAD"]),
        ("commit", ["git", "rev-parse", "HEAD"]),
    ):
        try:
            completed = subprocess.run(
                command,
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            git[key] = completed.stdout.strip() or None
        except Exception:  # noqa: BLE001 - git is optional
            git[key] = None
    memory = None
    cpu_count = None
    try:
        import psutil

        memory = round(psutil.virtual_memory().total / (1024 * 1024), 1)
        cpu_count = psutil.cpu_count(logical=True)
    except Exception as exc:  # noqa: BLE001 - psutil is optional metadata
        log.debug("could not read system metadata: %s", exc)
    return {
        "created_at": _now(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": cpu_count,
        "memory_total_mb": memory,
        "packages": packages,
        "git": git,
        "constraints": constraint_support(),
    }


def _selection(level, variants, videos, reps, frame_limit, sample_fps, realtime):
    chosen_variants = level.selected_variants(variants)
    if videos:
        paths = []
        for item in videos:
            path = Path(item)
            if not path.is_absolute():
                path = REPO_ROOT / path
            if path.is_dir():
                paths.extend(sorted(path.glob("*.mp4")))
            else:
                paths.append(path)
    else:
        paths = video_paths(level)
    if not paths:
        raise FileNotFoundError(
            f"no video found for level {level.name!r}; expected files under {REPO_ROOT / 'videos'}"
        )
    selected_reps = reps if reps is not None else level.reps
    selected_limit = level.frame_limit if frame_limit is None else frame_limit
    selected_fps = level.sample_fps if sample_fps is None else sample_fps
    selected_realtime = level.realtime if realtime is None else realtime
    cases = []
    for rep in range(1, selected_reps + 1):
        for variant in chosen_variants:
            for video in paths:
                cases.append(
                    CaseSpec(
                        level=level.name,
                        variant=variant.name,
                        video=str(video),
                        rep=rep,
                        frame_limit=selected_limit,
                        sample_fps=selected_fps,
                        realtime=selected_realtime,
                        memory_mb=MEMORY_LIMIT_MB if level.constraints else None,
                        cpu_core=CPU_CORE if level.constraints else None,
                        gt_dir=None,
                        out_dir=DEFAULT_OUT_DIR,
                    )
                )
    return cases


def _skip_reason(spec: CaseSpec) -> str | None:
    if not Path(spec.video).is_file():
        return f"video not found: {spec.video}"
    from .levels import VARIANTS_BY_NAME

    variant = VARIANTS_BY_NAME.get(spec.variant)
    if variant is None:
        return f"unknown variant: {spec.variant}"
    if variant.requires == "pt" and not MODEL_PT.is_file():
        return f"model not found: {MODEL_PT}"
    if variant.requires == "onnx":
        model = Path(variant.model_path)
        if not model.is_file():
            return f"model not found: {model}"
        if spec.variant.startswith("onnx") and importlib.util.find_spec("onnxruntime") is None:
            return "onnxruntime is not installed"
        if spec.variant.startswith("openvino") and importlib.util.find_spec("openvino") is None:
            return "openvino is not installed"
    return None


def _failure_result(spec: CaseSpec, message: str, returncode=None, stdout="", stderr=""):
    return {
        "schema": 2,
        "key": spec.key,
        "case": spec.to_dict(),
        "status": "failed",
        "error": message,
        "returncode": returncode,
        "returncode_hex": hex(returncode) if isinstance(returncode, int) else None,
        "stdout_tail": (stdout or "")[-4000:],
        "stderr_tail": (stderr or "")[-4000:],
        "finished_at": _now(),
    }


def _run_child(spec: CaseSpec, force: bool) -> dict:
    result_path = spec.result_path
    if result_path.exists():
        result_path.unlink()
    spec_path = Path(spec.out_dir) / "specs" / f"{spec.key}.json"
    _write_json_atomic(spec_path, spec.to_dict())
    command = [sys.executable, "-m", "benchmarks.v2", "_one", "--spec", str(spec_path)]
    child_env = os.environ.copy()
    child_env.update(
        {
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=spec.timeout_s,
            env=child_env,
            check=False,
        )
        returncode = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        returncode = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        timed_out = True
    elapsed = time.perf_counter() - started
    result = _read_json(result_path)
    if timed_out:
        result = _failure_result(
            spec,
            f"timed out after {spec.timeout_s}s",
            None,
            stdout,
            stderr,
        )
        _write_json_atomic(result_path, result)
    elif result is None:
        result = _failure_result(
            spec,
            f"child exited with code {returncode} and wrote no result",
            returncode,
            stdout,
            stderr,
        )
        _write_json_atomic(result_path, result)
    result.setdefault("child_wall_s", round(elapsed, 3))
    if result.get("status") == "failed":
        result["child_wall_s"] = round(elapsed, 3)
        _write_json_atomic(result_path, result)
    return result


def _append_log(out_dir: Path, payload: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "run_log.jsonl").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, ensure_ascii=True) + "\n")


def run_level(
    level_name: str,
    out_dir=DEFAULT_OUT_DIR,
    variants=None,
    videos=None,
    reps=None,
    frame_limit=None,
    sample_fps=None,
    realtime=None,
    force=False,
    in_process=False,
) -> list[dict]:
    level = LEVELS_BY_NAME.get(level_name)
    if level is None:
        raise ValueError(
            f"unknown level {level_name!r}; choose {', '.join(item.name for item in LEVELS)}"
        )
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_dir = out_dir.resolve()
    cases = _selection(level, variants, videos, reps, frame_limit, sample_fps, realtime)
    for spec in cases:
        spec.out_dir = str(out_dir)
    environment_path = out_dir / "environment.json"
    if not environment_path.exists():
        _write_json_atomic(environment_path, environment())
    manifest = {
        "schema": 2,
        "level": level.name,
        "description": level.description,
        "created_at": _now(),
        "out_dir": str(out_dir),
        "case_count": len(cases),
        "cases": [spec.to_dict() for spec in cases],
    }
    _write_json_atomic(out_dir / "manifest.json", manifest)
    print(f"[LEVEL] {level.name}: {len(cases)} case(s), out={out_dir}")
    completed = 0
    for index, spec in enumerate(cases, 1):
        result_path = spec.result_path
        previous = _read_json(result_path) if result_path.exists() else None
        if not force and previous and previous.get("status") in ("ok", "skipped"):
            print(f"[{index}/{len(cases)}] skip {spec.key} ({previous.get('status')})")
            completed += 1
            continue
        reason = _skip_reason(spec)
        if reason:
            result = {
                "schema": 2,
                "key": spec.key,
                "case": spec.to_dict(),
                "status": "skipped",
                "reason": reason,
                "finished_at": _now(),
            }
            _write_json_atomic(result_path, result)
            _append_log(out_dir, {"event": "skipped", "key": spec.key, "reason": reason})
            print(f"[{index}/{len(cases)}] skip {spec.key}: {reason}")
            completed += 1
            continue
        print(f"[{index}/{len(cases)}] run {spec.key}")
        started = time.perf_counter()
        if in_process:
            try:
                result = _run_case_safely(spec)
            except Exception as exc:  # noqa: BLE001 - report and continue the campaign
                result = _failure_result(spec, f"{type(exc).__name__}: {exc}")
        else:
            result = _run_child(spec, force)
        completed += 1
        _append_log(
            out_dir,
            {
                "event": "case",
                "key": spec.key,
                "status": result.get("status"),
                "seconds": round(time.perf_counter() - started, 3),
            },
        )
        print(f"[{index}/{len(cases)}] {result.get('status')} {spec.key}")
    try:
        from .report import generate

        generate(out_dir)
    except Exception as exc:  # noqa: BLE001 - a report failure must not hide the runs
        print(f"[WARN] report generation failed: {type(exc).__name__}: {exc}")
    return [_read_json(spec.result_path) for spec in cases]


def _run_case_safely(spec: CaseSpec) -> dict:
    from .harness import run_case

    try:
        return run_case(spec)
    except MemoryError as exc:
        result = _failure_result(spec, f"MemoryError: {exc}")
        _write_json_atomic(spec.result_path, result)
        return result
    except Exception as exc:  # noqa: BLE001 - child must always leave a result
        result = _failure_result(spec, f"{type(exc).__name__}: {exc}")
        result["traceback_tail"] = traceback.format_exc()[-4000:]
        _write_json_atomic(spec.result_path, result)
        return result


def run_one(spec_path) -> int:
    spec = CaseSpec.from_dict(_read_json(Path(spec_path)))
    result = _run_case_safely(spec)
    return 0 if result.get("status") == "ok" else 1


def all_video_names() -> list[str]:
    return list(VIDEO_STEMS)


def stress_video_names() -> list[str]:
    return list(STRESS_STEMS)
