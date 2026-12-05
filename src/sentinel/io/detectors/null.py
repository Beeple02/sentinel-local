"""Detector placeholder for the no-detection benchmark baseline."""

from sentinel.core.world import Detection


class NullDetector:
    """Return no detections while preserving the detector interface."""

    latency_ms = 0

    def detect(self, frame) -> list[Detection]:
        return []
