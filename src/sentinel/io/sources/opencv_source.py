"""OpenCV camera/file source with a latest-frame queue and reconnect backoff."""

import logging
import queue
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)


class OpenCVSource:
    def __init__(self, source=0, loop=False, max_backoff=8.0):
        self.source = source
        self.loop = loop
        self.max_backoff = max_backoff
        self.source_id = str(source)
        self.frames = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self.cap = None
        self._cap_lock = threading.Lock()
        self.connected = False
        self.reconnects = 0
        self._thread = threading.Thread(target=self._capture, name="sentinel-capture", daemon=True)
        self._thread.start()

    def _open(self):
        import cv2

        params = []
        for name, value in (
            ("CAP_PROP_OPEN_TIMEOUT_MSEC", 3000),
            ("CAP_PROP_READ_TIMEOUT_MSEC", 3000),
        ):
            prop = getattr(cv2, name, None)
            if prop is not None:
                params.extend((prop, value))
        try:
            cap = (
                cv2.VideoCapture(self.source, cv2.CAP_ANY, params)
                if params
                else cv2.VideoCapture(self.source)
            )
        except (TypeError, cv2.error):
            cap = cv2.VideoCapture(self.source)
        with self._cap_lock:
            self.cap = cap
        return cap

    def _is_file(self):
        if not isinstance(self.source, str) or self.source.isdigit():
            return False
        if self.source.lower().startswith(("rtsp://", "http://", "https://")):
            return False
        return Path(self.source).is_file()

    def _offer_latest(self, item):
        try:
            self.frames.put_nowait(item)
        except queue.Full:
            try:
                self.frames.get_nowait()
            except queue.Empty:
                pass
            try:
                self.frames.put_nowait(item)
            except queue.Full:
                pass

    def _capture(self):
        import cv2

        delay = 0.25
        is_file = self._is_file()
        while not self.stop_event.is_set():
            cap = self._open()
            if not cap.isOpened():
                self.connected = False
                cap.release()
                self.reconnects += 1
                self.stop_event.wait(delay)
                delay = min(self.max_backoff, delay * 2)
                continue
            self.connected = True
            delay = 0.25
            while not self.stop_event.is_set():
                ok, frame = cap.read()
                stamp = time.monotonic()
                if ok and frame is not None:
                    self._offer_latest((frame, stamp))
                    continue
                if self.loop and is_file:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                break
            self.connected = False
            with self._cap_lock:
                if self.cap is cap:
                    self.cap = None
            cap.release()
            if not self.stop_event.is_set():
                self.reconnects += 1
                log.warning("Video source %s lost; reconnecting", self.source_id)
                self.stop_event.wait(delay)
                delay = min(self.max_backoff, delay * 2)

    def read(self):
        try:
            return self.frames.get(timeout=0.25)
        except queue.Empty:
            return None, time.monotonic()

    def close(self):
        self.stop_event.set()
        with self._cap_lock:
            cap = self.cap
        if cap is not None:
            cap.release()
        self._thread.join(timeout=4.0)
