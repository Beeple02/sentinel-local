"""Level and detector-variant definitions for Benchmark v2."""

from __future__ import annotations

import copy
from dataclasses import dataclass, replace
from pathlib import Path

from sentinel.config import DEFAULT

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_PT = REPO_ROOT / "yolov8n.pt"
MODEL_ONNX = REPO_ROOT / "models" / "yolov8n.onnx"
MODEL_ONNX_320 = MODEL_ONNX
MODEL_ONNX_640 = REPO_ROOT / "models" / "yolov8n-640.onnx"


@dataclass(frozen=True)
class Variant:
    """One detector configuration measured by the benchmark."""

    name: str
    family: str
    detector: str
    input_size: int = 320
    min_area: int = 500
    yolo_check_interval: int = 30
    track_timeout: int = 20
    requires: str | None = None

    @property
    def model_path(self) -> str | None:
        if self.requires == "pt":
            return str(MODEL_PT)
        if self.requires == "onnx":
            # The ONNX graph has a fixed input size, so the 320 and 640
            # variants need two separately exported files.
            return str(MODEL_ONNX_640 if self.input_size >= 640 else MODEL_ONNX_320)
        return None

    def config(self, width=640, height=360, fps=15):
        """Return a full Sentinel config for this variant."""
        config = copy.deepcopy(DEFAULT)
        config.update(
            {
                "source": "video",
                "width": width,
                "height": height,
                "fps": fps,
                "recording": False,
                "recording_annotated": False,
                "headless": True,
                "detector": self.detector,
                "min_area": self.min_area,
                "yolo_confidence": 0.4,
                "yolo_nms_threshold": 0.45,
                "yolo_input_size": self.input_size,
                "yolo_classes": [0],
                "yolo_device": "cpu",
                "onnx_fallback_to_motion": False,
                "yolo_check_interval": self.yolo_check_interval,
                "track_timeout": self.track_timeout,
            }
        )
        if self.family == "hybrid":
            config["hybrid_model_path"] = str(MODEL_PT)
        elif self.requires == "pt":
            config["model_path"] = str(MODEL_PT)
        elif self.requires == "onnx":
            config["model_path"] = self.model_path
        return config


VARIANTS: tuple[Variant, ...] = (
    Variant("null", "null", "null"),
    Variant("motion", "motion", "motion", min_area=500),
    Variant("motion-sensitive", "motion", "motion", min_area=200),
    Variant("yolo-320", "yolo", "light", input_size=320, requires="pt"),
    Variant("yolo-640", "yolo", "light", input_size=640, requires="pt"),
    Variant(
        "hybrid-30",
        "hybrid",
        "hybrid",
        input_size=320,
        yolo_check_interval=30,
        requires="pt",
    ),
    Variant(
        "hybrid-10",
        "hybrid",
        "hybrid",
        input_size=320,
        yolo_check_interval=10,
        requires="pt",
    ),
    Variant("onnx-320", "onnx", "onnx", input_size=320, requires="onnx"),
    Variant("onnx-640", "onnx", "onnx", input_size=640, requires="onnx"),
    Variant("openvino-320", "openvino", "openvino", input_size=320, requires="onnx"),
    Variant("openvino-640", "openvino", "openvino", input_size=640, requires="onnx"),
)

VARIANTS_BY_NAME = {variant.name: variant for variant in VARIANTS}
ALL_VARIANTS = tuple(variant.name for variant in VARIANTS)


@dataclass(frozen=True)
class Level:
    """A benchmark campaign size with its own coverage and constraints."""

    name: str
    description: str
    videos: str
    frame_limit: int
    variants: tuple[str, ...]
    reps: int = 1
    constraints: bool = False
    realtime: bool = False
    sample_fps: float = 15.0

    def selected_variants(self, names=None):
        chosen = tuple(names) if names else self.variants
        unknown = [name for name in chosen if name not in VARIANTS_BY_NAME]
        if unknown:
            raise ValueError(f"unknown variant(s): {', '.join(unknown)}")
        return tuple(VARIANTS_BY_NAME[name] for name in chosen)


LEVELS: tuple[Level, ...] = (
    Level(
        "smoke",
        "60-frame sanity run with the null and motion baselines",
        "BDCdroneE1",
        frame_limit=60,
        variants=("null", "motion"),
    ),
    Level(
        "fast-simple",
        "120-frame calibration on CRSbdcE1, including ONNX and OpenVINO",
        "CRSbdcE1",
        frame_limit=120,
        variants=("null", "motion", "onnx-320", "openvino-320"),
    ),
    Level(
        "fast-full",
        "120 frames on every video for every variant",
        "all",
        frame_limit=120,
        variants=ALL_VARIANTS,
    ),
    Level(
        "medium",
        "Every sampled frame of every video, one repetition",
        "all",
        frame_limit=0,
        variants=ALL_VARIANTS,
    ),
    Level(
        "long",
        "Every sampled frame of every video, three repetitions",
        "all",
        frame_limit=0,
        variants=ALL_VARIANTS,
        reps=3,
    ),
    Level(
        "stress",
        "1 CPU core and a 1 GB memory ceiling at 15 fps pacing",
        "stress",
        frame_limit=300,
        variants=(
            "null",
            "motion",
            "hybrid-30",
            "yolo-320",
            "onnx-320",
            "openvino-320",
        ),
        constraints=True,
        realtime=True,
    ),
    Level(
        "full",
        "Complete constrained campaign: every video, every variant, three repetitions",
        "all",
        frame_limit=0,
        variants=ALL_VARIANTS,
        reps=3,
        constraints=True,
        realtime=True,
    ),
)

LEVELS_BY_NAME = {level.name: level for level in LEVELS}
VIDEO_STEMS = (
    "BDCdroneE1",
    "BDCdroneE2",
    "BDCdroneE3",
    "BDCdroneE4",
    "BDCdroneE5",
    "BDCdroneE6",
    "BDCdroneE7",
    "CRSbdcE1",
    "CRSbdcE2",
)
STRESS_STEMS = ("BDCdroneE1", "CRSbdcE1")


def video_paths(level: Level, videos_dir=None) -> list[Path]:
    """Resolve the level's videos, preserving the canonical order."""
    root = Path(videos_dir) if videos_dir else REPO_ROOT / "videos"
    if level.videos == "all":
        stems = VIDEO_STEMS
    elif level.videos == "stress":
        stems = STRESS_STEMS
    else:
        stems = (level.videos,)
    paths = [root / f"{stem}.mp4" for stem in stems]
    return [path for path in paths if path.is_file()]


def variant_with_overrides(variant: Variant, **changes) -> Variant:
    return replace(variant, **changes)
