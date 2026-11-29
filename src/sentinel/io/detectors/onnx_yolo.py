"""Optional ONNX YOLO adapter; expects a YOLOv8-style [1,84,8400] output."""

import time
from typing import ClassVar

from sentinel.core.world import Detection


class OnnxYoloDetector:
    COCO: ClassVar[dict[int, str]] = {
        0: "person",
        2: "car",
        3: "motorcycle",
        5: "bus",
        7: "truck",
        14: "bird",
        15: "cat",
        16: "dog",
    }

    def __init__(self, path, confidence=0.35, nms_threshold=0.45, input_size=640, classes=None):
        import onnxruntime as ort

        self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.confidence = confidence
        self.nms_threshold = nms_threshold
        self.input_size = input_size
        self.classes = set(classes) if classes else None
        self.input = self.session.get_inputs()[0].name
        self.latency_ms = 0

    def detect(self, frame):
        import cv2
        import numpy as np

        t = time.perf_counter()
        h, w = frame.shape[:2]
        size = self.input_size
        image = cv2.resize(frame, (size, size))[:, :, ::-1].astype("float32") / 255
        out = self.session.run(None, {self.input: np.transpose(image, (2, 0, 1))[None]})[0][0].T
        candidates = {}
        for row in out:
            class_id = int(row[4:].argmax())
            score = float(row[4 + class_id])
            if self.classes is not None and class_id not in self.classes:
                continue
            if score < self.confidence:
                continue
            cx, cy, bw, bh = row[:4]
            box = [
                int((cx - bw / 2) * w / size),
                int((cy - bh / 2) * h / size),
                int(bw * w / size),
                int(bh * h / size),
            ]
            candidates.setdefault(class_id, []).append((box, score))
        result = []
        for class_id, rows in candidates.items():
            indices = cv2.dnn.NMSBoxes(
                [box for box, _ in rows],
                [score for _, score in rows],
                self.confidence,
                self.nms_threshold,
            )
            for index in np.asarray(indices).reshape(-1):
                box, score = rows[int(index)]
                x, y, bw, bh = box
                label = self.COCO.get(class_id, str(class_id))
                result.append(Detection(x + bw / 2, y + bh / 2, bw, bh, score, label))
        self.latency_ms = (time.perf_counter() - t) * 1000
        return result
