"""Optional YOLO adapters (ONNX Runtime and OpenVINO); expect a YOLOv8-style [1,84,N] output."""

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
        from pathlib import Path

        if not Path(path).is_file():
            raise FileNotFoundError(
                f"ONNX model not found at '{path}'. "
                "Download it first (see the README); the runtime never auto-downloads."
            )
        self.confidence = confidence
        self.nms_threshold = nms_threshold
        self.input_size = input_size
        self.classes = set(classes) if classes else None
        self.latency_ms = 0
        self._load(path)

    def _load(self, path):
        import onnxruntime as ort

        try:
            self.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise RuntimeError(f"Invalid or unreadable ONNX model at '{path}': {exc}") from exc
        self.input = self.session.get_inputs()[0].name

    def _infer(self, tensor):
        return self.session.run(None, {self.input: tensor})[0]

    @staticmethod
    def _letterbox(frame, size):
        import cv2
        import numpy as np

        h, w = frame.shape[:2]
        scale = min(size / w, size / h)
        new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
        canvas = np.full((size, size, 3), 114, dtype=np.uint8)
        canvas[:new_h, :new_w] = cv2.resize(frame, (new_w, new_h))
        return canvas, scale

    def detect(self, frame):
        import cv2
        import numpy as np

        t = time.perf_counter()
        h, w = frame.shape[:2]
        size = self.input_size
        padded, scale = self._letterbox(frame, size)
        image = padded[:, :, ::-1].astype("float32") / 255
        raw = self._infer(np.transpose(image, (2, 0, 1))[None])
        if raw.ndim == 3 and raw.shape[2] != 4 + len(self.COCO):
            # YOLOv8-style [1, 4+nc, anchors]: transpose to [anchors, 4+nc].
            raw = raw[0].T
        else:
            # Anchor-free grid layout [1, anchors, 4+nc] with cx, cy, w, h, obj, cls...
            raw = raw[0]
            scores = raw[:, 4:5] * raw[:, 5:]
            best = scores.argmax(axis=1)
            flat = np.column_stack([raw[:, :4], scores[np.arange(len(best)), best], best])
            raw = flat[flat[:, 4] >= self.confidence]
        candidates = {}
        for row in raw:
            class_id = int(row[5]) if row.size == 6 else int(row[4:].argmax())
            score = float(row[4])
            if self.classes is not None and class_id not in self.classes:
                continue
            if score < self.confidence:
                continue
            cx, cy, bw, bh = row[:4]
            # Map letterbox coordinates back to frame pixels and clip to bounds.
            x0 = max(0, min(w, int(cx / scale - bw / (2 * scale))))
            y0 = max(0, min(h, int(cy / scale - bh / (2 * scale))))
            x1 = max(0, min(w, int(cx / scale + bw / (2 * scale))))
            y1 = max(0, min(h, int(cy / scale + bh / (2 * scale))))
            box = [x0, y0, max(0, x1 - x0), max(0, y1 - y0)]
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


class OpenVinoYoloDetector(OnnxYoloDetector):
    """Same pre/post-processing, but inference runs through OpenVINO (Intel CPU / iGPU).

    `device` is an OpenVINO device string: "AUTO", "CPU" or "GPU" (the Intel integrated GPU).
    OpenVINO reads the .onnx file directly, so no separate export step is needed.
    """

    def __init__(
        self,
        path,
        confidence=0.35,
        nms_threshold=0.45,
        input_size=640,
        classes=None,
        device="AUTO",
    ):
        self.device = device
        super().__init__(path, confidence, nms_threshold, input_size, classes)

    def _load(self, path):
        import logging

        import openvino as ov

        try:
            core = ov.Core()
            model = core.read_model(str(path))
            self.compiled = core.compile_model(model, self.device, {"PERFORMANCE_HINT": "LATENCY"})
        except Exception as exc:
            raise RuntimeError(
                f"OpenVINO could not load '{path}' on device '{self.device}': {exc}"
            ) from exc
        self._output = self.compiled.output(0)
        try:
            used = self.compiled.get_property("EXECUTION_DEVICES")
        except RuntimeError:
            used = self.device
        logging.getLogger("sentinel").info("OpenVINO detector running on: %s", used)

    def _infer(self, tensor):
        return self.compiled(tensor)[self._output]
