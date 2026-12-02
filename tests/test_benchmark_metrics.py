"""Tests for Ostrich v2 ground-truth parsing and IoU metrics."""

import json

import pytest

from benchmarks.fast_benchmark import BenchmarkConfig, FastBenchmark
from sentinel.core.world import Detection


def make_benchmark(tmp_path, ground_truth=None):
    config = BenchmarkConfig(
        video_path=str(tmp_path / "video.mp4"),
        duration_seconds=1,
        models=["motion"],
        output_dir=str(tmp_path / "results"),
    )
    benchmark = FastBenchmark(config)
    benchmark.ground_truth = ground_truth
    return benchmark


def test_extract_ostrich_v2_dict_frames(tmp_path):
    benchmark = make_benchmark(
        tmp_path,
        {
            "frames": {
                "frame_000000": [],
                "frame_000001": [{"bbox": [10, 20, 30, 40]}],
            }
        },
    )

    assert benchmark._extract_ground_truth_for_frame(0) == []
    assert benchmark._extract_ground_truth_for_frame(1) == [{"bbox": [10, 20, 30, 40]}]


def test_extract_list_frames(tmp_path):
    benchmark = make_benchmark(
        tmp_path,
        {"frames": [[], {"detections": [{"bbox": [1, 2, 3, 4]}]}]},
    )

    assert benchmark._extract_ground_truth_for_frame(0) == []
    assert benchmark._extract_ground_truth_for_frame(1) == [{"bbox": [1, 2, 3, 4]}]


def test_extract_unannotated_frame_returns_none(tmp_path):
    benchmark = make_benchmark(tmp_path, {"frames": {"frame_000000": []}})

    assert benchmark._extract_ground_truth_for_frame(99) is None


def test_extract_legacy_top_level_frame_keys(tmp_path):
    benchmark = make_benchmark(tmp_path, {"0": [], "1": [{"bbox": [1, 2, 3, 4]}]})

    assert benchmark._extract_ground_truth_for_frame(0) == []
    assert benchmark._extract_ground_truth_for_frame(1) == [{"bbox": [1, 2, 3, 4]}]


def test_iou_uses_center_based_detection_coordinates(tmp_path):
    benchmark = make_benchmark(tmp_path)

    # Detection x/y are the box center, while the GT bbox is top-left based.
    detection = Detection(x=20, y=40, width=20, height=20)
    assert benchmark._calculate_iou(detection, {"bbox": [10, 30, 20, 20]}) == pytest.approx(1.0)


def test_iou_supports_legacy_xywh_keys(tmp_path):
    benchmark = make_benchmark(tmp_path)

    detection = Detection(x=20, y=40, width=20, height=20)
    gt = {"x": 10, "y": 30, "w": 20, "h": 20}
    assert benchmark._calculate_iou(detection, gt) == pytest.approx(1.0)


def test_iou_ignores_invalid_ground_truth(tmp_path):
    benchmark = make_benchmark(tmp_path)

    detection = Detection(x=20, y=40, width=20, height=20)
    assert benchmark._calculate_iou(detection, {"bbox": [0, 0, 0, 0]}) == 0.0
    assert benchmark._calculate_iou(detection, {"bbox": "invalid"}) == 0.0


def test_load_ground_truth_explicit_path(tmp_path):
    gt_path = tmp_path / "gt.json"
    gt_path.write_text(
        json.dumps({"frames": {"frame_000000": [{"bbox": [1, 2, 3, 4]}]}}),
        encoding="utf-8",
    )
    config = BenchmarkConfig(
        video_path=str(tmp_path / "video.mp4"),
        duration_seconds=1,
        models=["motion"],
        output_dir=str(tmp_path / "results"),
        ground_truth_path=str(gt_path),
    )

    benchmark = FastBenchmark(config)

    assert benchmark.ground_truth is not None
    assert benchmark._extract_ground_truth_for_frame(0) == [{"bbox": [1, 2, 3, 4]}]
