"""Recompute metrics from stored per-frame predictions.

The harness stores raw detections and tracks for every sampled frame.  When GT
v3 (with ``track_id``) arrives, this module can refresh the metrics, reports and
notebook data without loading a model or decoding a video again.
"""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime
from pathlib import Path

from .case import CaseSpec
from .groundtruth import find_ground_truth, load_ground_truth
from .levels import REPO_ROOT, VARIANTS_BY_NAME
from .metrics import evaluate_detections, evaluate_tracking
from .runner import _write_json_atomic


def _read_json(path: Path):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _prediction_frames(path: Path):
    if not path.is_file():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    frames = payload.get("frames") if isinstance(payload, dict) else None
    return frames if isinstance(frames, list) else None


def _gt_dirs(spec: CaseSpec, gt_dir) -> list[Path]:
    if gt_dir:
        return [Path(gt_dir)]
    if spec.gt_dir:
        return [Path(spec.gt_dir)]
    return [
        REPO_ROOT / "datasets" / "ground_truth_v3",
        REPO_ROOT / "datasets" / "ground_truth_v2",
    ]


def _gt_info(ground_truth) -> dict:
    return {
        "path": str(ground_truth.path),
        "schema": ground_truth.schema,
        "width": ground_truth.width,
        "height": ground_truth.height,
        "total_frames": ground_truth.total_frames,
        "box_count": ground_truth.box_count,
        "has_track_ids": ground_truth.has_track_ids,
        "has_classes": ground_truth.has_classes,
    }


def recompute_case(result_path, gt_dir=None) -> str:
    """Update one result file; returns an outcome label for the CLI summary."""
    result_path = Path(result_path)
    result = _read_json(result_path)
    if not isinstance(result, dict) or result.get("status") != "ok":
        return "skipped"
    case = result.get("case")
    if not isinstance(case, dict):
        return "invalid-case"
    try:
        spec = CaseSpec.from_dict(case)
    except TypeError:
        return "invalid-case"
    predictions_file = result.get("predictions_file")
    prediction_path = (
        Path(spec.out_dir) / predictions_file
        if isinstance(predictions_file, str) and predictions_file
        else spec.prediction_path
    )
    frames = _prediction_frames(prediction_path)
    if frames is None:
        return "no-predictions"
    gt_path = find_ground_truth(spec.video_path, _gt_dirs(spec, gt_dir))
    if gt_path is None:
        return "no-ground-truth"
    ground_truth = load_ground_truth(gt_path)
    detection_by_frame = {
        int(item["frame"]): item.get("detections", [])
        for item in frames
        if isinstance(item, dict) and "frame" in item
    }
    tracks_by_frame = {
        int(item["frame"]): item.get("tracks", [])
        for item in frames
        if isinstance(item, dict) and "frame" in item
    }
    frame_indices = sorted(detection_by_frame)
    variant = VARIANTS_BY_NAME.get(spec.variant)
    class_aware = bool(
        ground_truth.has_classes
        and variant is not None
        and variant.family not in ("motion", "null")
    )
    result["gt"] = _gt_info(ground_truth)
    result["detection"] = evaluate_detections(
        ground_truth,
        detection_by_frame,
        class_aware=class_aware,
        frame_indices=frame_indices,
    )
    tracking = evaluate_tracking(
        ground_truth,
        tracks_by_frame,
        class_aware=class_aware,
        frame_indices=frame_indices,
    )
    tracking["gt_schema"] = ground_truth.schema
    result["tracking"] = tracking
    notes = [
        note
        for note in (result.get("notes") or [])
        if "track_id" not in str(note) and "tracking metrics are N/A" not in str(note)
    ]
    if not ground_truth.has_track_ids:
        notes.append("GT v2 has no track_id; tracking metrics are N/A until GT v3 is supplied.")
    else:
        notes.append("Metrics recomputed from stored predictions; inference was not rerun.")
    result["notes"] = notes
    result["recomputed_at"] = datetime.now(UTC).isoformat()
    _write_json_atomic(result_path, result)
    return "updated"


def recompute_all(out_dir="benchmark_results/v2", gt_dir=None) -> dict:
    out_dir = Path(out_dir).resolve()
    outcomes = {}
    for result_path in sorted((out_dir / "results").glob("*.json")):
        outcome = recompute_case(result_path, gt_dir)
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    from .report import generate

    generate(out_dir)
    return outcomes
