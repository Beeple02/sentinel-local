"""Detection, tracking, event and latency metrics for Benchmark v2.

All boxes passed to these helpers use the top-left ``(x, y, width, height)``
convention.  Sentinel's ``Detection`` objects use a center point, so the harness
converts them before calling this module.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

from .groundtruth import GroundTruth, normalize_label


def iou(box_a, box_b) -> float:
    """IoU for two top-left boxes ``(x, y, width, height)``."""
    ax, ay, aw, ah = (float(value) for value in box_a[:4])
    bx, by, bw, bh = (float(value) for value in box_b[:4])
    if aw <= 0 or ah <= 0 or bw <= 0 or bh <= 0:
        return 0.0
    left = max(ax, bx)
    top = max(ay, by)
    right = min(ax + aw, bx + bw)
    bottom = min(ay + ah, by + bh)
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    union = aw * ah + bw * bh - intersection
    return intersection / union if union > 0 else 0.0


def percentile(values, fraction: float) -> float | None:
    """Linear-interpolated percentile; returns None for an empty sample."""
    clean = sorted(float(value) for value in values if value is not None and math.isfinite(value))
    if not clean:
        return None
    if len(clean) == 1:
        return clean[0]
    position = max(0.0, min(1.0, float(fraction))) * (len(clean) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return clean[lower]
    weight = position - lower
    return clean[lower] * (1 - weight) + clean[upper] * weight


def summarize_values(values) -> dict:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {
            "count": 0,
            "mean": None,
            "p50": None,
            "p95": None,
            "p99": None,
            "min": None,
            "max": None,
            "stdev": None,
        }
    mean = sum(clean) / len(clean)
    variance = sum((value - mean) ** 2 for value in clean) / len(clean)
    return {
        "count": len(clean),
        "mean": mean,
        "p50": percentile(clean, 0.50),
        "p95": percentile(clean, 0.95),
        "p99": percentile(clean, 0.99),
        "min": min(clean),
        "max": max(clean),
        "stdev": math.sqrt(variance),
    }


@dataclass
class _EvalCounts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    gt_count: int = 0
    matched_ious: list = None
    scored: list = None

    def __post_init__(self):
        if self.matched_ious is None:
            self.matched_ious = []
        if self.scored is None:
            self.scored = []


def _prediction_box(prediction):
    return (
        float(prediction["x"]),
        float(prediction["y"]),
        float(prediction["width"]),
        float(prediction["height"]),
    )


def _labels_match(gt_box, prediction, class_aware: bool) -> bool:
    if not class_aware:
        return True
    gt_label = normalize_label(gt_box.label)
    pred_label = normalize_label(prediction.get("label"))
    if gt_label is None or pred_label is None:
        return True
    return gt_label == pred_label


def _match_frame(gt_boxes, predictions, threshold, class_aware):
    """Greedy confidence-ordered matching; returns (tp, fp, fn, matched_ious, scored)."""
    candidates = []
    for prediction in predictions:
        for gt_index, gt_box in enumerate(gt_boxes):
            if not _labels_match(gt_box, prediction, class_aware):
                continue
            overlap = iou(gt_box.box, _prediction_box(prediction))
            if overlap >= threshold:
                candidates.append((overlap, gt_index, prediction))
    candidates.sort(key=lambda item: item[0], reverse=True)
    used_gt = set()
    used_prediction = set()
    matched_ious = []
    for overlap, gt_index, prediction in candidates:
        if gt_index in used_gt or id(prediction) in used_prediction:
            continue
        used_gt.add(gt_index)
        used_prediction.add(id(prediction))
        matched_ious.append(overlap)
    scored = []
    for prediction in predictions:
        matched = id(prediction) in used_prediction
        scored.append((float(prediction.get("confidence", 1.0)), 1 if matched else 0))
    return (
        len(used_gt),
        len(predictions) - len(used_prediction),
        len(gt_boxes) - len(used_gt),
        matched_ious,
        scored,
    )


def average_precision(scored, gt_count: int) -> float | None:
    """All-point AP from ``(confidence, is_true_positive)`` pairs."""
    if gt_count <= 0:
        return None
    if not scored:
        return 0.0
    ordered = sorted(scored, key=lambda item: item[0], reverse=True)
    true_positives = 0
    false_positives = 0
    points = []
    for _confidence, is_true_positive in ordered:
        if is_true_positive:
            true_positives += 1
        else:
            false_positives += 1
        precision = true_positives / max(1, true_positives + false_positives)
        recall = true_positives / gt_count
        points.append((recall, precision))
    # Make precision monotonically decreasing from the right.
    best = 0.0
    monotonic = []
    for recall, precision in reversed(points):
        best = max(best, precision)
        monotonic.append((recall, best))
    monotonic.reverse()
    area = 0.0
    previous_recall = 0.0
    for recall, precision in monotonic:
        area += (recall - previous_recall) * precision
        previous_recall = recall
    return max(0.0, min(1.0, area))


def _detection_result(counts: _EvalCounts, frames_evaluated: int, empty_frames: int) -> dict:
    precision = counts.tp / (counts.tp + counts.fp) if counts.tp + counts.fp else None
    recall = counts.tp / counts.gt_count if counts.gt_count else None
    if precision is None or recall is None or precision + recall == 0:
        f1 = 0.0 if counts.gt_count or counts.tp + counts.fp else None
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        "status": "ok",
        "frames_evaluated": frames_evaluated,
        "annotated_empty_frames": empty_frames,
        "gt_count": counts.gt_count,
        "tp": counts.tp,
        "fp": counts.fp,
        "fn": counts.fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "ap50": average_precision(counts.scored, counts.gt_count),
        "mean_iou_tp": (
            sum(counts.matched_ious) / len(counts.matched_ious) if counts.matched_ious else None
        ),
    }


def _evaluated_indices(ground_truth: GroundTruth, frame_indices) -> list[int]:
    if frame_indices is None:
        return sorted(ground_truth.frames)
    return sorted(int(index) for index in set(frame_indices) if int(index) in ground_truth.frames)


def evaluate_detections(
    ground_truth: GroundTruth,
    predictions: dict[int, list[dict]],
    out_width: int = 640,
    out_height: int = 360,
    iou_threshold: float = 0.5,
    class_aware: bool = False,
    frame_indices=None,
) -> dict:
    """Compare raw detections with the annotated frames of the ground truth."""
    counts = _EvalCounts()
    frames_evaluated = 0
    empty_frames = 0
    per_class = defaultdict(_EvalCounts)
    for frame_index in _evaluated_indices(ground_truth, frame_indices):
        gt_boxes = ground_truth.boxes_for(frame_index, out_width, out_height)
        if gt_boxes is None:
            continue
        frames_evaluated += 1
        if not gt_boxes:
            empty_frames += 1
        frame_predictions = predictions.get(frame_index, [])
        tp, fp, fn, matched_ious, scored = _match_frame(
            gt_boxes, frame_predictions, iou_threshold, class_aware
        )
        counts.tp += tp
        counts.fp += fp
        counts.fn += fn
        counts.gt_count += len(gt_boxes)
        counts.matched_ious.extend(matched_ious)
        counts.scored.extend(scored)
        if class_aware and ground_truth.has_classes:
            for label in {normalize_label(box.label) for box in gt_boxes if box.label}:
                class_gt = [box for box in gt_boxes if normalize_label(box.label) == label]
                class_predictions = [
                    prediction
                    for prediction in frame_predictions
                    if normalize_label(prediction.get("label")) == label
                ]
                c_tp, c_fp, c_fn, c_ious, c_scored = _match_frame(
                    class_gt, class_predictions, iou_threshold, True
                )
                bucket = per_class[label]
                bucket.tp += c_tp
                bucket.fp += c_fp
                bucket.fn += c_fn
                bucket.gt_count += len(class_gt)
                bucket.matched_ious.extend(c_ious)
                bucket.scored.extend(c_scored)
    result = _detection_result(counts, frames_evaluated, empty_frames)
    if per_class:
        result["per_class"] = {
            label: _detection_result(bucket, frames_evaluated, empty_frames)
            for label, bucket in sorted(per_class.items())
        }
    return result


def _track_matches(gt_boxes, predictions, threshold, class_aware):
    candidates = []
    for prediction in predictions:
        for gt_index, gt_box in enumerate(gt_boxes):
            if not _labels_match(gt_box, prediction, class_aware):
                continue
            overlap = iou(gt_box.box, _prediction_box(prediction))
            if overlap >= threshold:
                candidates.append((overlap, gt_index, prediction))
    candidates.sort(key=lambda item: item[0], reverse=True)
    used_gt = set()
    used_prediction = set()
    pairs = []
    for overlap, gt_index, prediction in candidates:
        if gt_index in used_gt or id(prediction) in used_prediction:
            continue
        used_gt.add(gt_index)
        used_prediction.add(id(prediction))
        pairs.append((gt_index, prediction, overlap))
    return pairs


def evaluate_tracking(
    ground_truth: GroundTruth,
    track_predictions: dict[int, list[dict]],
    out_width: int = 640,
    out_height: int = 360,
    iou_threshold: float = 0.5,
    class_aware: bool = False,
    frame_indices=None,
) -> dict:
    """MOTA/IDSW/Frag against GT v3 track ids.

    Without a ``track_id`` on every GT box the result is explicitly N/A: the
    benchmark must not invent identities for the v2 annotations.
    """
    if not ground_truth.has_track_ids:
        return {
            "status": "N/A - GT v3 required",
            "reason": "ground truth boxes have no track_id",
        }
    gt_count = 0
    fp = 0
    fn = 0
    idsw = 0
    frag = 0
    last_prediction = {}
    in_gap = set()
    cooccurrence = Counter()
    total_prediction_tracks = 0
    for frame_index in _evaluated_indices(ground_truth, frame_indices):
        gt_boxes = ground_truth.boxes_for(frame_index, out_width, out_height)
        if gt_boxes is None:
            continue
        frame_predictions = track_predictions.get(frame_index, [])
        total_prediction_tracks += len(frame_predictions)
        pairs = _track_matches(gt_boxes, frame_predictions, iou_threshold, class_aware)
        matched_gt = set()
        matched_prediction = set()
        for gt_index, prediction, _overlap in pairs:
            gt_box = gt_boxes[gt_index]
            gt_id = str(gt_box.track_id)
            prediction_id = str(prediction.get("id"))
            matched_gt.add(gt_index)
            matched_prediction.add(id(prediction))
            cooccurrence[(gt_id, prediction_id)] += 1
            if gt_id in last_prediction and last_prediction[gt_id] != prediction_id:
                idsw += 1
            if gt_id in in_gap:
                frag += 1
                in_gap.discard(gt_id)
            last_prediction[gt_id] = prediction_id
        for gt_index, _gt_box in enumerate(gt_boxes):
            gt_count += 1
            if gt_index not in matched_gt:
                fn += 1
                in_gap.add(str(_gt_box.track_id))
        fp += len(frame_predictions) - len(matched_prediction)
    mapping = {}
    used_predictions = set()
    for (gt_id, prediction_id), count in cooccurrence.most_common():
        if gt_id in mapping or prediction_id in used_predictions:
            continue
        mapping[gt_id] = prediction_id
        used_predictions.add(prediction_id)
    idtp = sum(cooccurrence[(gt_id, prediction_id)] for gt_id, prediction_id in mapping.items())
    idfp = max(0, total_prediction_tracks - idtp)
    idfn = max(0, gt_count - idtp)
    idf1 = 2 * idtp / (2 * idtp + idfp + idfn) if (2 * idtp + idfp + idfn) > 0 else None
    mota = 1 - (fn + fp + idsw) / gt_count if gt_count else None
    return {
        "status": "ok",
        "gt_count": gt_count,
        "fp": fp,
        "fn": fn,
        "idsw": idsw,
        "frag": frag,
        "mota": mota,
        "idf1_approx": idf1,
        "idtp": idtp,
        "idfp": idfp,
        "idfn": idfn,
    }


def summarize_events(events, duration_seconds: float) -> dict:
    """Count emitted rules events; event accuracy needs an event-level GT."""
    counts = Counter()
    levels = Counter()
    tracks = set()
    for event in events:
        event_type = getattr(event, "type", None) or event.get("type", "unknown")
        level = getattr(event, "level", None) or event.get("level", "unknown")
        track_id = getattr(event, "track_id", None) or event.get("track_id")
        counts[event_type] += 1
        levels[level] += 1
        if track_id:
            tracks.add(str(track_id))
    minutes = duration_seconds / 60.0 if duration_seconds else 0.0
    return {
        "status": "counts only - no event-level ground truth",
        "total": sum(counts.values()),
        "by_type": dict(sorted(counts.items())),
        "by_level": dict(sorted(levels.items())),
        "unique_tracks": len(tracks),
        "per_minute": (sum(counts.values()) / minutes) if minutes else None,
    }
