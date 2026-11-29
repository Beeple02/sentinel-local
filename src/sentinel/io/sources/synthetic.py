import math
import time

import numpy as np


class SyntheticSource:
    """Repeatable crossing-target scene. Uses OpenCV only in the image renderer."""

    def __init__(self, width=640, height=360, fps=15):
        self.width = width
        self.height = height
        self.fps = fps
        self.index = 0
        self.source_id = "synthetic"

    def read(self):
        import cv2

        frame = np.zeros((self.height, self.width, 3), np.uint8)
        frame[:] = (12, 18, 20)
        cv2.putText(
            frame, "SENTINEL SYNTHETIC", (18, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (60, 90, 90), 1
        )
        for n, (label, color) in enumerate(
            (("person", (220, 180, 70)), ("vehicle", (70, 180, 220)))
        ):
            x = int(self.width * (0.12 + 0.76 * ((self.index / (self.fps * 12) + n * 0.5) % 1)))
            y = int(self.height * (0.50 + 0.18 * math.sin(self.index / 15 + n * math.pi)))
            w, h = (30, 72) if n == 0 else (70, 38)
            cv2.rectangle(frame, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), color, -1)
        self.index += 1
        return frame, time.monotonic()

    def detections(self):
        """Deterministic scene annotations, useful for repeatable pipeline checks."""
        from sentinel.core.world import Detection

        result = []
        for n, label in enumerate(("person", "vehicle")):
            x = self.width * (
                0.12 + 0.76 * ((max(0, self.index - 1) / (self.fps * 12) + n * 0.5) % 1)
            )
            y = self.height * (0.50 + 0.18 * math.sin(max(0, self.index - 1) / 15 + n * math.pi))
            w, h = (30, 72) if n == 0 else (70, 38)
            result.append(Detection(x, y, w, h, 0.99, label))
        return result

    def close(self):
        pass
