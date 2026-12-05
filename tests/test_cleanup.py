"""Regression tests for the audit cleanup batches B3-B6."""

import copy
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import slow_benchmark
from benchmarks.fast_benchmark import BenchmarkConfig, FastBenchmark
from sentinel.cli import _detector
from sentinel.config import DEFAULT, load
from sentinel.core.rules import RuleEngine
from sentinel.core.tracker import Tracker
from sentinel.core.world import Detection
from sentinel.io.detectors.hybrid import HybridDetector
from sentinel.io.detectors.null import NullDetector
from sentinel.ui.minimal_hud import MinimalHUD


def test_hybrid_detector_forwards_configured_model_settings():
    config = copy.deepcopy(DEFAULT)
    config.update(
        {
            "detector": "hybrid",
            "min_area": 123,
            "model_path": "custom.pt",
            "yolo_input_size": 160,
            "yolo_device": "cuda",
            "yolo_nms_threshold": 0.6,
            "yolo_classes": [0, 2],
            "yolo_confidence": 0.5,
            "yolo_check_interval": 7,
            "track_timeout": 4,
        }
    )

    detector = _detector(config)

    assert isinstance(detector, HybridDetector)
    assert detector.min_area == 123
    assert detector.model_path == "custom.pt"
    assert detector.input_size == 160
    assert detector.device == "cuda"
    assert detector.nms_threshold == 0.6
    assert detector.classes == [0, 2]
    assert detector.yolo_confidence == 0.5
    assert detector.yolo_check_interval == 7
    assert detector.track_timeout == 4


def test_hybrid_detector_defaults_to_pt_model_not_onnx():
    config = copy.deepcopy(DEFAULT)
    config["detector"] = "hybrid"

    detector = _detector(config)

    assert detector.model_path == "yolov8n.pt"


def test_hybrid_detector_prefers_explicit_hybrid_model_path():
    config = copy.deepcopy(DEFAULT)
    config.update(
        {
            "detector": "hybrid",
            "hybrid_model_path": "custom.pt",
            "model_path": "models/yolo.onnx",
        }
    )

    detector = _detector(config)

    assert detector.model_path == "custom.pt"


def test_hybrid_lazy_yolo_uses_configured_values(monkeypatch):
    captured = {}

    class FakeYOLO:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    import sentinel.io.detectors.yolov8_light as module

    monkeypatch.setattr(module, "YOLOv8LightDetector", FakeYOLO)
    detector = HybridDetector(
        model_path="custom.pt",
        input_size=160,
        device="cuda",
        nms_threshold=0.6,
        classes=[0, 2],
        yolo_confidence=0.5,
    )

    detector._init_yolo()

    assert captured["model_path"] == "custom.pt"
    assert captured["input_size"] == 160
    assert captured["device"] == "cuda"
    assert captured["nms_threshold"] == 0.6
    assert captured["classes"] == [0, 2]
    assert captured["confidence"] == 0.5
    assert detector.yolo_available is True


def test_hybrid_cache_and_core_tracker_keep_one_identity_for_nearby_boxes():
    hybrid = HybridDetector(track_timeout=5)
    first = Detection(100, 100, 20, 20, 0.9, "person")
    hybrid.frame_count = 1
    hybrid._update_tracks([first])

    hybrid.frame_count = 2
    active = hybrid._update_tracks([Detection(115, 100, 20, 20, 0.9, "person")])
    assert len(hybrid.tracks) == 1
    assert len(active) == 1

    tracker = Tracker()
    tracker.update([first])
    tracked = tracker.update([Detection(115, 100, 20, 20, 0.9, "person")])
    assert len(tracked) == 1
    assert tracked[0].id == "TGT-001"


def test_minimal_hud_renders_overlays_status_and_pose():
    hud = MinimalHUD()
    frame = np.zeros((180, 320, 3), dtype=np.uint8)
    tracks = [
        SimpleNamespace(
            id="TGT-001",
            confidence=0.9,
            box=(100, 90, 20, 30),
            history=[(90, 90), (100, 90)],
        )
    ]

    rendered = hud.render(
        frame,
        tracks,
        events=[{"level": "ALERTE", "message": "intrusion"}],
        fps=15.0,
        latency=12.0,
        zones=[{"name": "yard", "polygon": [[1, 1], [50, 1], [50, 50]]}],
        lines=[{"name": "gate", "start": [5, 0], "end": [5, 80]}],
        pois=[{"name": "door", "kind": "entry", "position": [20, 20]}],
        status={
            "node_ok": True,
            "source_ok": True,
            "arduino_status": "CONNECTED",
            "process_memory_mb": 42.0,
            "sweep": False,
            "compass_heading_deg": 120.0,
        },
        camera_fov=(70.0, 43.0),
        camera_pose={
            "pan_deg": 90.0,
            "tilt_deg": 80.0,
            "compass_heading_deg": 120.0,
        },
    )

    assert rendered.shape == frame.shape
    assert rendered.any()


def test_rule_engine_does_not_keep_an_unbounded_crossing_history():
    rules = RuleEngine(lines=[{"name": "gate", "start": (5, 0), "end": (5, 10)}])

    class TrackStub:
        id = "TGT-001"
        kalman = SimpleNamespace(x=2, y=5)

    track = TrackStub()
    rules.evaluate([track], 0)
    track.kalman.x = 8
    rules.evaluate([track], 1)

    assert rules.crossing_counts["gate"] == {"positive": 0, "negative": 1}
    assert rules.new_crossings == [("TGT-001", "gate", "negative", 1)]
    assert not hasattr(rules, "crossings")


def test_slow_benchmark_discovers_videos_and_ground_truth(tmp_path, monkeypatch):
    videos = tmp_path / "videos"
    videos.mkdir()
    (videos / "clip.mp4").write_bytes(b"")
    gt_dir = tmp_path / "datasets" / "ground_truth_v2"
    gt_dir.mkdir(parents=True)
    gt_path = gt_dir / "ostrich_v2_gt_clip.json"
    gt_path.write_text('{"frames": {}}', encoding="utf-8")

    monkeypatch.setattr(slow_benchmark, "PROJECT_ROOT", tmp_path)
    scenarios = slow_benchmark.create_default_scenarios(str(videos))

    assert [scenario.name for scenario in scenarios] == ["clip"]
    assert scenarios[0].ground_truth_path == str(gt_path)


def test_fast_benchmark_resolves_ground_truth_from_repo_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = BenchmarkConfig(
        video_path=str(tmp_path / "BDCdroneE1.mp4"),
        duration_seconds=1,
        models=["motion"],
        output_dir=str(tmp_path / "results"),
    )

    benchmark = FastBenchmark(config)

    assert benchmark.ground_truth is not None


def test_yolov8_downloader_pins_a_valid_sha256():
    from scripts.download_yolo import DEFAULT_SHA256

    assert re.fullmatch(r"[0-9a-f]{64}", DEFAULT_SHA256)


def test_all_shipped_config_profiles_load():
    profiles = sorted((Path(__file__).resolve().parents[1] / "configs").glob("*.toml"))

    assert profiles
    for profile in profiles:
        loaded = load(str(profile))
        assert set(DEFAULT).issubset(loaded), profile.name


def test_null_detector_yields_no_detections():
    config = copy.deepcopy(DEFAULT)
    config["detector"] = "null"

    detector = _detector(config)

    assert isinstance(detector, NullDetector)
    assert detector.detect(np.zeros((8, 8, 3), dtype=np.uint8)) == []
    assert detector.latency_ms == 0
