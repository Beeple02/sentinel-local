import math
import time

import cv2
import numpy as np

from sentinel.io.transport.zmq_sub import Subscriber


class RemoteSource:
    def __init__(self, endpoint="tcp://127.0.0.1:5556", auth_key=None):
        self.sub = Subscriber(endpoint, ("frame",), auth_key)
        self.source_id = endpoint

    def read(self):
        _, msg = self.sub.recv()
        if not isinstance(msg, dict) or not isinstance(msg.get("jpeg"), bytes):
            return None, time.monotonic()
        source_id = msg.get("source_id")
        if isinstance(source_id, str) and source_id:
            self.source_id = source_id
        try:
            frame = cv2.imdecode(np.frombuffer(msg["jpeg"], np.uint8), cv2.IMREAD_COLOR)
        except cv2.error:
            return None, time.monotonic()
        if frame is None:
            return None, time.monotonic()
        stamp = msg.get("ts")
        if not isinstance(stamp, (int, float)) or not math.isfinite(stamp):
            stamp = time.monotonic()
        return frame, stamp

    def close(self):
        self.sub.close()
