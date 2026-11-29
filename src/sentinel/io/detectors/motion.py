import time

from sentinel.core.world import Detection


class MotionDetector:
    def __init__(self, min_area=500):
        self.min_area = min_area
        self.bg = None
        self.latency_ms = 0
        self.frames_seen = 0
        self.warmup_frames = 3

    def detect(self, frame):
        import cv2

        start = time.perf_counter()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.bg is None:
            self.bg = cv2.createBackgroundSubtractorMOG2(
                history=120, varThreshold=28, detectShadows=False
            )
        mask = self.bg.apply(gray)
        self.frames_seen += 1
        if self.frames_seen <= self.warmup_frames:
            self.latency_ms = (time.perf_counter() - start) * 1000
            return []
        mask = cv2.medianBlur(mask, 5)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        result = []
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if w * h >= self.min_area:
                result.append(Detection(x + w / 2, y + h / 2, w, h, 0.65, "motion"))
        self.latency_ms = (time.perf_counter() - start) * 1000
        return result
