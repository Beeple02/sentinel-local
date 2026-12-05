"""Single-case Benchmark v2 harness.

The harness deliberately does not use the HUD, ZMQ, recording, or the real-time
capture thread.  It reads an MP4, resizes every selected frame to 640x360, runs
the Sentinel detector plus the authoritative ``World`` tracker and rule engine,
and writes both a summary and the per-frame predictions needed to recompute
tracking metrics later.
"""

from __future__ import annotations

import gzip
import json
import logging
import math
import os
import platform
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

from sentinel.core import World
from sentinel.core.events import Event
from sentinel.core.rules import RuleEngine
from sentinel.io.detectors import NullDetector
from sentinel.io.detectors.hybrid import HybridDetector
from sentinel.io.detectors.motion import MotionDetector
from sentinel.io.detectors.onnx_yolo import OnnxYoloDetector, OpenVinoYoloDetector
from sentinel.io.detectors.yolov8_light import YOLOv8LightDetector

from .case import CaseSpec
from .groundtruth import find_ground_truth, load_ground_truth
from .levels import REPO_ROOT, VARIANTS_BY_NAME
from .metrics import evaluate_detections, evaluate_tracking, summarize_events, summarize_values
from .resources import ResourceGuard

OUT_WIDTH = 640
OUT_HEIGHT = 360
log = logging.getLogger(__name__)


def _detector_for(variant):
    config = variant.config(OUT_WIDTH, OUT_HEIGHT, 15)
    if variant.detector == "null":
        return NullDetector()
    if variant.detector == "motion":
        return MotionDetector(config["min_area"])
    if variant.detector == "light":
        return YOLOv8LightDetector(
            model_path=config["model_path"],
            confidence=config["yolo_confidence"],
            nms_threshold=config["yolo_nms_threshold"],
            input_size=config["yolo_input_size"],
            device=config["yolo_device"],
            classes=config["yolo_classes"],
        )
    if variant.detector == "hybrid":
        return HybridDetector(
            min_area=config["min_area"],
            yolo_confidence=config["yolo_confidence"],
            yolo_check_interval=config["yolo_check_interval"],
            track_timeout=config["track_timeout"],
            model_path=config["hybrid_model_path"],
            input_size=config["yolo_input_size"],
            device=config["yolo_device"],
            nms_threshold=config["yolo_nms_threshold"],
            classes=config["yolo_classes"],
        )
    if variant.detector == "onnx":
        return OnnxYoloDetector(
            config["model_path"],
            config["yolo_confidence"],
            config["yolo_nms_threshold"],
            config["yolo_input_size"],
            config["yolo_classes"],
        )
    if variant.detector == "openvino":
        return OpenVinoYoloDetector(
            config["model_path"],
            config["yolo_confidence"],
            config["yolo_nms_threshold"],
            config["yolo_input_size"],
            config["yolo_classes"],
            device=config["openvino_device"],
        )
    raise ValueError(f"unsupported detector {variant.detector!r}")


def _limit_threads():
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
    try:
        import cv2

        cv2.setNumThreads(1)
    except Exception as exc:  # noqa: BLE001 - optional runtime detail
        log.debug("could not restrict OpenCV threads: %s", exc)
    try:
        import torch

        torch.set_num_threads(1)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass
    except Exception as exc:  # noqa: BLE001 - torch is optional for motion/null
        log.debug("could not restrict torch threads: %s", exc)


def _prediction(detection) -> dict:
    return {
        "x": float(detection.x - detection.width / 2),
        "y": float(detection.y - detection.height / 2),
        "width": float(detection.width),
        "height": float(detection.height),
        "confidence": float(detection.confidence),
        "label": str(detection.label),
    }


def _track_prediction(track) -> dict:
    x, y, width, height = (float(value) for value in track.box)
    return {
        "id": str(track.id),
        "x": x - width / 2,
        "y": y - height / 2,
        "width": width,
        "height": height,
        "confidence": float(track.confidence),
        "label": str(track.label),
        "missed": int(track.missed),
    }


def _json_safe(value):
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _write_json_atomic(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(_json_safe(payload), handle, ensure_ascii=True, separators=(",", ":"))
        handle.write("\n")
    temporary.replace(path)


def _write_predictions(path: Path, frames: list[dict], spec: CaseSpec) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(temporary, "wt", encoding="utf-8", newline="\n") as handle:
        json.dump(
            {"schema": 2, "case": spec.key, "frames": frames},
            handle,
            ensure_ascii=True,
            separators=(",", ":"),
        )
        handle.write("\n")
    temporary.replace(path)


def _default_gt_dirs() -> list[Path]:
    return [
        REPO_ROOT / "datasets" / "ground_truth_v3",
        REPO_ROOT / "datasets" / "ground_truth_v2",
    ]


def _resolve_video(spec: CaseSpec):
    path = spec.video_path
    if not path.is_file():
        raise FileNotFoundError(f"video not found: {path}")
    return path


def _open_capture(path: Path):
    import cv2

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise RuntimeError(f"OpenCV could not open {path}")
    return capture


def _video_metadata(capture) -> dict:
    import cv2

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    return {
        "native_fps": fps if fps > 0 else None,
        "native_frame_count": frame_count or None,
        "native_width": width or None,
        "native_height": height or None,
        "native_duration_s": (frame_count / fps) if fps > 0 and frame_count else None,
    }


def _stride_for(native_fps: float, sample_fps: float) -> int:
    if not native_fps or not sample_fps or sample_fps <= 0:
        return 1
    return max(1, round(native_fps / sample_fps))


def _rules():
    zone = {
        "name": "benchmark-full-frame",
        "polygon": [[0, 0], [OUT_WIDTH, 0], [OUT_WIDTH, OUT_HEIGHT], [0, OUT_HEIGHT]],
        "dwell_seconds": 0.3,
        "cooldown_seconds": 3.0,
    }
    line = {
        "name": "benchmark-midline",
        "start": [0, OUT_HEIGHT // 2],
        "end": [OUT_WIDTH, OUT_HEIGHT // 2],
    }
    return RuleEngine([zone], dwell_seconds=0.3, cooldown=3.0, lines=[line])


def _emit_events(world, rules, tracks, video_time):
    for track_id, zone_name in rules.evaluate(tracks, video_time):
        world.publish(
            Event(
                "zone_intrusion",
                "ALERTE",
                f"{track_id} entered {zone_name}",
                track_id=track_id,
                details={"zone": zone_name},
            )
        )
    for track_id, line_name, direction, crossing_time in rules.new_crossings:
        world.publish(
            Event(
                "line_crossing",
                "INFO",
                f"{track_id} crossed {line_name} ({direction})",
                track_id=track_id,
                details={"line": line_name, "direction": direction, "time": crossing_time},
            )
        )


def _load_gt(spec: CaseSpec):
    directories = [Path(spec.gt_dir)] if spec.gt_dir else _default_gt_dirs()
    path = find_ground_truth(spec.video_path, directories)
    if path is None:
        return None
    return load_ground_truth(path)


def run_case(spec: CaseSpec) -> dict:
    """Execute one case and write its result and predictions files."""
    variant = VARIANTS_BY_NAME.get(spec.variant)
    if variant is None:
        raise ValueError(f"unknown variant {spec.variant!r}")
    video = _resolve_video(spec)
    _limit_threads()
    started_at = datetime.now(UTC).isoformat()
    ground_truth = _load_gt(spec)
    capture = _open_capture(video)
    metadata = _video_metadata(capture)
    native_fps = metadata["native_fps"] or 15.0
    stride = _stride_for(native_fps, spec.sample_fps)
    pacing_fps = spec.sample_fps or native_fps

    world = World()
    rules = _rules()
    guard = ResourceGuard(memory_mb=spec.memory_mb, cpu_core=spec.cpu_core)
    detector_load_s = None
    processing_ms = []
    detector_ms = []
    pacing_lag_ms = []
    frames = []
    processed = 0
    loop_start = None
    busy_s = 0.0
    next_scheduled = None
    deadline_misses = 0
    last_frame_index = -1

    with ExitStack() as stack:
        stack.enter_context(guard)
        stack.callback(capture.release)
        detector_start = time.perf_counter()
        detector = _detector_for(variant)
        detector_load_s = time.perf_counter() - detector_start
        loop_start = time.perf_counter()
        next_scheduled = loop_start
        frame_index = 0
        while True:
            if spec.frame_limit and processed >= spec.frame_limit:
                break
            grabbed = capture.grab()
            if not grabbed:
                break
            if frame_index % stride:
                frame_index += 1
                continue
            retrieved, frame = capture.retrieve()
            if not retrieved or frame is None:
                frame_index += 1
                continue
            if spec.realtime:
                scheduled = next_scheduled
                now = time.perf_counter()
                if now < scheduled:
                    time.sleep(scheduled - now)
                actual = time.perf_counter()
                lag_ms = max(0.0, (actual - scheduled) * 1000.0)
                pacing_lag_ms.append(lag_ms)
                if lag_ms > (1000.0 / pacing_fps):
                    deadline_misses += 1
                next_scheduled = scheduled + 1.0 / pacing_fps
            start = time.perf_counter()
            if frame.shape[1] != OUT_WIDTH or frame.shape[0] != OUT_HEIGHT:
                import cv2

                frame = cv2.resize(frame, (OUT_WIDTH, OUT_HEIGHT), interpolation=cv2.INTER_AREA)
            detections = detector.detect(frame)
            tracks = world.update_detections(detections)
            video_time = frame_index / native_fps
            _emit_events(world, rules, tracks, video_time)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            busy_s += elapsed_ms / 1000.0
            processing_ms.append(elapsed_ms)
            detector_ms.append(float(getattr(detector, "latency_ms", 0.0)))
            frames.append(
                {
                    "frame": frame_index,
                    "detections": [_prediction(detection) for detection in detections],
                    "tracks": [_track_prediction(track) for track in tracks],
                }
            )
            last_frame_index = frame_index
            processed += 1
            frame_index += 1
    loop_wall_s = max(1e-9, time.perf_counter() - loop_start) if loop_start else 0.0
    constraints = guard.data()

    if processed == 0:
        raise RuntimeError("no frames were processed")

    frame_indices = [item["frame"] for item in frames]
    detection_metrics = {
        "status": "N/A - no ground truth",
        "reason": "no matching GT JSON in datasets/ground_truth_v3 or v2",
    }
    tracking_metrics = {
        "status": "N/A - no ground truth",
        "reason": "no matching GT JSON in datasets/ground_truth_v3 or v2",
    }
    gt_info = None
    if ground_truth is not None:
        gt_info = {
            "path": str(ground_truth.path),
            "schema": ground_truth.schema,
            "width": ground_truth.width,
            "height": ground_truth.height,
            "total_frames": ground_truth.total_frames,
            "box_count": ground_truth.box_count,
            "has_track_ids": ground_truth.has_track_ids,
            "has_classes": ground_truth.has_classes,
        }
        class_aware = ground_truth.has_classes and variant.family not in ("motion", "null")
        detection_by_frame = {item["frame"]: item["detections"] for item in frames}
        tracks_by_frame = {item["frame"]: item["tracks"] for item in frames}
        detection_metrics = evaluate_detections(
            ground_truth,
            detection_by_frame,
            OUT_WIDTH,
            OUT_HEIGHT,
            class_aware=class_aware,
            frame_indices=frame_indices,
        )
        tracking_metrics = evaluate_tracking(
            ground_truth,
            tracks_by_frame,
            OUT_WIDTH,
            OUT_HEIGHT,
            class_aware=class_aware,
            frame_indices=frame_indices,
        )
        tracking_metrics["gt_schema"] = ground_truth.schema

    timeline_s = processed / pacing_fps if pacing_fps else 0.0
    event_metrics = summarize_events(world.events, timeline_s)
    notes = []
    if ground_truth is not None and not ground_truth.has_track_ids:
        notes.append("GT v2 has no track_id; tracking metrics are N/A until GT v3 is supplied.")
    if spec.memory_mb and not constraints.get("job", {}).get("assigned"):
        notes.append(
            "Memory ceiling fell back to the RSS watchdog; the hard limit was not verified."
        )
    if not spec.realtime:
        notes.append("Free-run throughput; no artificial sleep was added to the frame loop.")
    else:
        notes.append(f"Paced at {pacing_fps:.3f} fps; processing capacity is reported separately.")

    result = {
        "schema": 2,
        "case": spec.to_dict(),
        "key": spec.key,
        "status": "ok",
        "started_at": started_at,
        "finished_at": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "video": {
            **metadata,
            "processed_frames": processed,
            "stride": stride,
            "first_frame": frame_indices[0] if frame_indices else None,
            "last_frame": last_frame_index,
            "sampled_duration_s": timeline_s,
        },
        "detector": {
            "variant": variant.name,
            "family": variant.family,
            "detector": variant.detector,
            "input_size": variant.input_size,
            "model_path": variant.model_path,
            "load_s": detector_load_s,
            "class_name": type(detector).__name__,
        },
        "gt": gt_info,
        "timing": {
            "loop_wall_s": loop_wall_s,
            "busy_s": busy_s,
            "wall_fps": processed / loop_wall_s if loop_wall_s else None,
            "compute_fps": processed / busy_s if busy_s else None,
            "processing_ms": summarize_values(processing_ms),
            "detector_ms": summarize_values(detector_ms),
            "pacing": {
                "target_fps": pacing_fps if spec.realtime else None,
                "realtime": spec.realtime,
                "deadline_misses": deadline_misses,
                "lag_ms": summarize_values(pacing_lag_ms),
            },
        },
        "resources": constraints.get("resources", {}),
        "constraints": {
            "memory_mb": spec.memory_mb,
            "cpu_core": spec.cpu_core,
            "affinity_applied": constraints.get("affinity_applied"),
            "affinity_error": constraints.get("affinity_error"),
            "job": constraints.get("job", {}),
            "fallback_rss_watchdog": constraints.get("fallback_rss_watchdog"),
            "logical_cores": constraints.get("logical_cores"),
        },
        "detection": detection_metrics,
        "tracking": tracking_metrics,
        "events": event_metrics,
        "predictions_file": str(spec.prediction_path.relative_to(Path(spec.out_dir))),
        "notes": notes,
    }
    _write_predictions(spec.prediction_path, frames, spec)
    _write_json_atomic(spec.result_path, result)
    print(
        f"[OK] {spec.key} frames={processed} wall_fps={result['timing']['wall_fps']:.2f} "
        f"compute_fps={result['timing']['compute_fps']:.2f} "
        f"p95_ms={result['timing']['processing_ms']['p95']:.1f}"
    )
    return result
