"""Serializable description of one Benchmark v2 run."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class CaseSpec:
    level: str
    variant: str
    video: str
    rep: int = 1
    frame_limit: int = 0
    sample_fps: float = 15.0
    realtime: bool = False
    memory_mb: int | None = None
    cpu_core: int | None = None
    gt_dir: str | None = None
    out_dir: str = "benchmark_results/v2"
    timeout_s: int = 1800

    @property
    def video_path(self) -> Path:
        return Path(self.video)

    @property
    def key(self) -> str:
        stem = self.video_path.stem
        return f"{self.level}__{self.variant}__{stem}__r{self.rep}"

    @property
    def result_path(self) -> Path:
        return Path(self.out_dir) / "results" / f"{self.key}.json"

    @property
    def prediction_path(self) -> Path:
        return Path(self.out_dir) / "predictions" / f"{self.key}.json.gz"

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=True)

    @classmethod
    def from_dict(cls, data: dict):
        return cls(**data)

    @classmethod
    def from_json(cls, text: str):
        return cls.from_dict(json.loads(text))
