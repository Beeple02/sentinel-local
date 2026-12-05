import gzip
import json
import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from benchmarks.v2.case import CaseSpec
from benchmarks.v2.groundtruth import GroundTruth, load_ground_truth, normalize_label
from benchmarks.v2.harness import run_case
from benchmarks.v2.levels import LEVELS, VARIANTS_BY_NAME
from benchmarks.v2.metrics import (
    average_precision,
    evaluate_detections,
    evaluate_tracking,
    iou,
    percentile,
)
from benchmarks.v2.report import generate
from benchmarks.v2.resources import JobObject


def _write_gt(tmp_path, payload, name="gt.json"):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _gt_v2():
    return {
        "video_info": {"resolution": "1280x720", "total_frames": 3, "fps": 60},
        "frames": {
            "frame_000000": [{"bbox": [100, 50, 200, 100]}],
            "frame_000001": [],
            "frame_000002": [],
        },
    }


def test_gt_v2_scales_boxes_and_distinguishes_empty_frames(tmp_path):
    gt = load_ground_truth(_write_gt(tmp_path, _gt_v2()))

    assert gt.width == 1280
    assert gt.height == 720
    assert gt.total_frames == 3
    assert not gt.has_classes
    assert not gt.has_track_ids
    assert gt.box_count == 1
    assert gt.boxes_for(0, 640, 360)[0].box == pytest.approx((50, 25, 100, 50))
    assert gt.boxes_for(1, 640, 360) == []
    assert gt.boxes_for(99, 640, 360) is None


def test_gt_v3_parses_classes_and_track_ids(tmp_path):
    payload = {
        "video_info": {"resolution": "640x360", "total_frames": 2},
        "frames": {
            "frame_000000": [
                {"bbox": [0, 0, 10, 10], "class": "person", "track_id": "p1"},
                {"bbox": [20, 20, 10, 10], "class": 2, "track_id": "car-7"},
            ],
            "frame_000001": [],
        },
    }
    gt = load_ground_truth(_write_gt(tmp_path, payload, name="gt_v3.json"))

    assert gt.has_classes
    assert gt.has_track_ids
    assert gt.schema == "v3"  # schema is informational; filename decides
    assert normalize_label(2) == "car"
    assert gt.frames[0][0].track_id == "p1"
    assert gt.frames[0][1].label == "car"


def test_gt_v3_tracks_dictionary_layout(tmp_path):
    payload = {
        "video_info": {"resolution": "640x360"},
        "tracks": {
            "p1": {
                "class": "person",
                "frames": {
                    "frame_000000": {"bbox": [1, 2, 3, 4]},
                    "frame_000001": {"bbox": [5, 6, 7, 8]},
                },
            }
        },
    }
    gt = load_ground_truth(_write_gt(tmp_path, payload))

    assert gt.has_track_ids
    assert gt.has_classes
    assert [box.track_id for box in gt.frames[0]] == ["p1"]
    assert gt.frames[1][0].box == pytest.approx((5, 6, 7, 8))


def test_iou_and_percentile():
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == pytest.approx(1.0)
    assert iou((0, 0, 10, 10), (20, 20, 10, 10)) == pytest.approx(0.0)
    assert iou((0, 0, 10, 10), (5, 0, 10, 10)) == pytest.approx(1 / 3)
    assert percentile([1, 2, 3, 4], 0.5) == pytest.approx(2.5)
    assert percentile([], 0.5) is None


def test_portrait_ground_truth_scales_each_axis_independently():
    from benchmarks.v2.groundtruth import GtBox

    gt = GroundTruth(
        path=Path("portrait.json"),
        width=720,
        height=1280,
        fps=30,
        total_frames=1,
        frames={0: [GtBox(0, 0, 720, 1280)]},
        has_track_ids=False,
        has_classes=False,
        schema="v2",
    )

    scaled = gt.boxes_for(0, 640, 360)

    assert scaled[0].box == pytest.approx((0, 0, 640, 360))


def test_frame_indices_restrict_metrics_to_sampled_frames():
    from benchmarks.v2.groundtruth import GtBox

    gt = _gt_from_frames({0: [GtBox(0, 0, 10, 10)], 1: [GtBox(0, 0, 10, 10)], 2: []})
    predictions = {
        0: [{"x": 0, "y": 0, "width": 10, "height": 10, "confidence": 0.9}],
    }

    sampled = evaluate_detections(gt, predictions, frame_indices=[0, 2])

    assert sampled["frames_evaluated"] == 2
    assert sampled["gt_count"] == 1
    assert sampled["tp"] == 1
    assert sampled["fp"] == 0
    assert sampled["fn"] == 0

    skipped = evaluate_detections(gt, predictions, frame_indices=[1])
    assert skipped["gt_count"] == 1
    assert skipped["tp"] == 0
    assert skipped["fn"] == 1


def _gt_from_frames(frames, has_track_ids=False):
    return GroundTruth(
        path=Path("gt.json"),
        width=640,
        height=360,
        fps=15,
        total_frames=len(frames),
        frames=frames,
        has_track_ids=has_track_ids,
        has_classes=False,
        schema="v3" if has_track_ids else "v2",
    )


def test_detection_metrics_known_values():
    from benchmarks.v2.groundtruth import GtBox

    gt = _gt_from_frames({0: [GtBox(0, 0, 10, 10)], 1: []})
    predictions = {
        0: [
            {"x": 0, "y": 0, "width": 10, "height": 10, "confidence": 0.9, "label": "person"},
            {"x": 50, "y": 50, "width": 5, "height": 5, "confidence": 0.8, "label": "person"},
        ],
        1: [{"x": 1, "y": 1, "width": 5, "height": 5, "confidence": 0.7, "label": "person"}],
    }
    result = evaluate_detections(gt, predictions)

    assert result["tp"] == 1
    assert result["fp"] == 2
    assert result["fn"] == 0
    assert result["gt_count"] == 1
    assert result["precision"] == pytest.approx(1 / 3)
    assert result["recall"] == pytest.approx(1.0)
    assert result["f1"] == pytest.approx(0.5)
    # All-point AP: the highest-confidence prediction is a TP, so the curve
    # already reaches recall 1.0 at precision 1.0 even though FPs follow.
    assert result["ap50"] == pytest.approx(1.0)
    assert result["annotated_empty_frames"] == 1


def test_average_precision_known_values():
    assert average_precision([(0.9, 1), (0.8, 1), (0.7, 0)], 2) == pytest.approx(1.0)
    assert average_precision([], 2) == 0.0
    assert average_precision([(0.9, 1)], 0) is None


def test_class_aware_matching_rejects_wrong_labels():
    from benchmarks.v2.groundtruth import GtBox

    frames = {
        0: [
            GtBox(0, 0, 10, 10, label="person"),
            GtBox(50, 50, 10, 10, label="car"),
        ]
    }
    gt = GroundTruth(
        path=Path("gt_v3.json"),
        width=640,
        height=360,
        fps=15,
        total_frames=1,
        frames=frames,
        has_track_ids=False,
        has_classes=True,
        schema="v3",
    )
    predictions = {
        0: [
            {"x": 0, "y": 0, "width": 10, "height": 10, "confidence": 0.9, "label": "car"},
            {"x": 50, "y": 50, "width": 10, "height": 10, "confidence": 0.8, "label": "person"},
        ]
    }

    class_agnostic = evaluate_detections(gt, predictions, class_aware=False)
    class_aware = evaluate_detections(gt, predictions, class_aware=True)

    assert class_agnostic["tp"] == 2
    assert class_aware["tp"] == 0
    assert class_aware["fp"] == 2
    assert class_aware["fn"] == 2


def test_tracking_metrics_count_id_switch():
    from benchmarks.v2.groundtruth import GtBox

    frames = {
        0: [GtBox(0, 0, 10, 10, track_id="p1")],
        1: [GtBox(1, 0, 10, 10, track_id="p1")],
        2: [GtBox(2, 0, 10, 10, track_id="p1")],
    }
    gt = _gt_from_frames(frames, has_track_ids=True)
    predictions = {
        0: [{"id": "A", "x": 0, "y": 0, "width": 10, "height": 10, "confidence": 0.9}],
        1: [{"id": "A", "x": 1, "y": 0, "width": 10, "height": 10, "confidence": 0.9}],
        2: [{"id": "B", "x": 2, "y": 0, "width": 10, "height": 10, "confidence": 0.9}],
    }
    result = evaluate_tracking(gt, predictions)

    assert result["status"] == "ok"
    assert result["idsw"] == 1
    assert result["frag"] == 0
    assert result["mota"] == pytest.approx(1 - 1 / 3)


def test_tracking_is_na_without_gt_track_ids():
    from benchmarks.v2.groundtruth import GtBox

    gt = _gt_from_frames({0: [GtBox(0, 0, 10, 10)]})
    result = evaluate_tracking(gt, {0: []})

    assert result["status"] == "N/A - GT v3 required"


def test_event_summary_counts_types_and_tracks():
    from benchmarks.v2.metrics import summarize_events

    class FakeEvent:
        def __init__(self, type, level, track_id):
            self.type = type
            self.level = level
            self.track_id = track_id

    events = [
        FakeEvent("zone_intrusion", "ALERTE", "TGT-001"),
        FakeEvent("zone_intrusion", "ALERTE", "TGT-001"),
        FakeEvent("line_crossing", "INFO", "TGT-002"),
    ]
    result = summarize_events(events, 120.0)

    assert result["total"] == 3
    assert result["by_type"] == {"line_crossing": 1, "zone_intrusion": 2}
    assert result["unique_tracks"] == 2
    assert result["per_minute"] == pytest.approx(1.5)
    assert result["status"] == "counts only - no event-level ground truth"


def test_full_level_selection_has_297_cases():
    from benchmarks.v2.levels import LEVELS_BY_NAME
    from benchmarks.v2.runner import _selection

    cases = _selection(
        LEVELS_BY_NAME["full"],
        None,
        ["videos/BDCdroneE1.mp4"],
        None,
        None,
        None,
        None,
    )

    assert len(cases) == 11 * 3
    assert {case.rep for case in cases} == {1, 2, 3}
    assert all(case.memory_mb == 1024 for case in cases)
    assert all(case.cpu_core == 0 for case in cases)
    assert all(case.realtime for case in cases)


def test_seven_levels_and_null_variant():
    from benchmarks.v2.harness import _detector_for
    from sentinel.io.detectors.null import NullDetector

    assert len(LEVELS) == 7
    assert [level.name for level in LEVELS] == [
        "smoke",
        "fast-simple",
        "fast-full",
        "medium",
        "long",
        "stress",
        "full",
    ]
    assert len(LEVELS[-1].variants) == 11
    assert LEVELS[-1].reps == 3
    assert isinstance(_detector_for(VARIANTS_BY_NAME["null"]), NullDetector)
    assert VARIANTS_BY_NAME["onnx-320"].model_path.endswith("yolov8n.onnx")
    assert VARIANTS_BY_NAME["onnx-640"].model_path.endswith("yolov8n-640.onnx")
    assert VARIANTS_BY_NAME["openvino-640"].model_path.endswith("yolov8n-640.onnx")


def _fake_result(tmp_path, key, variant, f1=0.5, notes=None):
    result = {
        "schema": 2,
        "key": key,
        "status": "ok",
        "case": {
            "level": "smoke",
            "variant": variant,
            "video": str(tmp_path / "clip.mp4"),
            "rep": 1,
        },
        "video": {
            "processed_frames": 10,
            "native_duration_s": 1.0,
            "native_fps": 15,
        },
        "detector": {"load_s": 0.1},
        "timing": {
            "wall_fps": 10.0,
            "compute_fps": 12.0,
            "processing_ms": {"mean": 90.0, "p95": 120.0, "p99": 130.0},
            "detector_ms": {"mean": 70.0, "p95": 100.0},
        },
        "resources": {"peak_rss_mb": 200.0, "mean_cpu_percent": 50.0, "peak_cpu_percent": 80.0},
        "constraints": {"memory_mb": None, "job": {}, "fallback_rss_watchdog": False},
        "detection": {
            "status": "ok",
            "precision": 0.5,
            "recall": 0.5,
            "f1": f1,
            "ap50": 0.4,
            "tp": 1,
            "fp": 1,
            "fn": 1,
            "gt_count": 2,
        },
        "tracking": {"status": "N/A - GT v3 required"},
        "events": {"total": 2, "by_type": {"zone_intrusion": 1, "line_crossing": 1}},
        "notes": notes or [],
    }
    path = tmp_path / "results" / f"{key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result), encoding="utf-8")
    return result


def test_report_generates_outputs_and_escapes_html(tmp_path):
    _fake_result(tmp_path, "a", "motion", f1=0.5, notes=["<script>alert(1)</script>"])
    _fake_result(tmp_path, "b", "null", f1=0.0)

    summary = generate(tmp_path)

    assert (tmp_path / "report.md").is_file()
    assert (tmp_path / "dashboard.html").is_file()
    assert (tmp_path / "cases.csv").is_file()
    assert (tmp_path / "summary.json").is_file()
    assert summary["counts"]["ok"] == 2
    assert "GT v3 required" in (tmp_path / "report.md").read_text(encoding="utf-8")
    dashboard = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in dashboard
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in dashboard


def test_report_surfaces_a_failed_child_reason(tmp_path):
    from benchmarks.v2.runner import _failure_result

    spec = CaseSpec(
        level="stress",
        variant="yolo-320",
        video=str(tmp_path / "clip.mp4"),
        out_dir=str(tmp_path),
    )
    result = _failure_result(spec, "child died: 0xC0000409")
    path = tmp_path / "results" / f"{spec.key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result), encoding="utf-8")

    summary = generate(tmp_path)

    assert summary["counts"]["failed"] == 1
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "child died: 0xC0000409" in report
    assert "child died: 0xC0000409" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")


def test_recompute_uses_stored_predictions_and_gt_v3(tmp_path):
    from benchmarks.v2.recompute import recompute_all

    gt_dir = tmp_path / "gt"
    gt_dir.mkdir()
    (gt_dir / "ostrich_v3_gt_clip.json").write_text(
        json.dumps(
            {
                "video_info": {"resolution": "640x360", "total_frames": 1},
                "frames": {
                    "frame_000000": [{"bbox": [0, 0, 10, 10], "class": "person", "track_id": "p1"}]
                },
            }
        ),
        encoding="utf-8",
    )
    spec = CaseSpec(
        level="smoke",
        variant="motion",
        video=str(tmp_path / "clip.mp4"),
        out_dir=str(tmp_path),
    )
    result = {
        "schema": 2,
        "key": spec.key,
        "status": "ok",
        "case": spec.to_dict(),
        "predictions_file": f"predictions/{spec.key}.json.gz",
        "detection": {"status": "N/A - no ground truth"},
        "tracking": {"status": "N/A - no ground truth"},
        "notes": ["GT v2 has no track_id; tracking metrics are N/A until GT v3 is supplied."],
    }
    results_dir = tmp_path / "results"
    results_dir.mkdir()
    (results_dir / f"{spec.key}.json").write_text(json.dumps(result), encoding="utf-8")
    predictions = {
        "schema": 2,
        "case": spec.key,
        "frames": [
            {
                "frame": 0,
                "detections": [],
                "tracks": [
                    {
                        "id": "A",
                        "x": 0,
                        "y": 0,
                        "width": 10,
                        "height": 10,
                        "confidence": 0.9,
                        "label": "person",
                    }
                ],
            }
        ],
    }
    prediction_path = tmp_path / "predictions" / f"{spec.key}.json.gz"
    prediction_path.parent.mkdir()
    with gzip.open(prediction_path, "wt", encoding="utf-8") as handle:
        json.dump(predictions, handle)

    outcomes = recompute_all(tmp_path, gt_dir)

    assert outcomes == {"updated": 1}
    updated = json.loads((results_dir / f"{spec.key}.json").read_text(encoding="utf-8"))
    assert updated["gt"]["has_track_ids"] is True
    assert updated["tracking"]["status"] == "ok"
    assert updated["tracking"]["mota"] == pytest.approx(1.0)
    assert updated["tracking"]["idsw"] == 0
    assert updated["detection"]["fn"] == 1
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["variants"][0]["tracking_status"] == "ok"


def _write_tiny_video(path, frames=8, width=64, height=48):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 15, (width, height))
    assert writer.isOpened()
    for index in range(frames):
        frame = np.full((height, width, 3), index * 20, dtype=np.uint8)
        writer.write(frame)
    writer.release()


def test_harness_null_detector_end_to_end(tmp_path):
    video = tmp_path / "clip.avi"
    _write_tiny_video(video)
    spec = CaseSpec(
        level="smoke",
        variant="null",
        video=str(video),
        frame_limit=4,
        sample_fps=15,
        out_dir=str(tmp_path / "out"),
    )

    result = run_case(spec)

    assert result["status"] == "ok"
    assert result["video"]["processed_frames"] == 4
    assert result["detection"]["status"] == "N/A - no ground truth"
    assert result["tracking"]["status"] == "N/A - no ground truth"
    assert spec.prediction_path.is_file()
    with gzip.open(spec.prediction_path, "rt", encoding="utf-8") as handle:
        predictions = json.load(handle)
    assert len(predictions["frames"]) == 4


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Objects only")
def test_job_object_can_be_verified():
    job = JobObject(4096).open()
    try:
        assert job.info.assigned or job.info.error
        if job.info.assigned:
            assert job.info.verified_mb == pytest.approx(4096, abs=0.01)
    finally:
        job.close()
