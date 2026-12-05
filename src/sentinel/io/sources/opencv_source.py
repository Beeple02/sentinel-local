"""OpenCV camera/file source with a latest-frame queue and reconnect backoff."""

import logging
import queue
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)


def _is_camera_source(source):
    """Return True for a local camera index, False for files and URLs."""
    return isinstance(source, int) or (isinstance(source, str) and source.isdigit())


def _backend_candidates(source, platform_name=None):
    """Return preferred OpenCV backends for the source.

    DirectShow is tried first for local cameras on Windows because MSMF rejects
    the open/read timeout properties used for network streams. ``CAP_ANY`` is
    always kept as a fallback so a machine without DirectShow can still open
    its camera.
    """
    import os

    import cv2

    if (platform_name or os.name) == "nt" and _is_camera_source(source):
        return [cv2.CAP_DSHOW, cv2.CAP_ANY]
    return [cv2.CAP_ANY]


class OpenCVSource:
    def __init__(
        self,
        source=0,
        loop=False,
        max_backoff=8.0,
        width=None,
        height=None,
        fps=None,
        prefer_dshow=True,
    ):
        self.source = source
        self.loop = loop
        self.max_backoff = max_backoff
        self.source_id = str(source)
        self.width = width
        self.height = height
        self.fps = fps
        self.prefer_dshow = prefer_dshow
        self.frames = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self.cap = None
        self._cap_lock = threading.Lock()
        self.connected = False
        self.reconnects = 0
        self._thread = threading.Thread(target=self._capture, name="sentinel-capture", daemon=True)
        self._thread.start()

    def _is_network_source(self):
        return isinstance(self.source, str) and self.source.lower().startswith(
            ("rtsp://", "http://", "https://")
        )

    def _resize(self, frame):
        if not self.width or not self.height:
            return frame
        import cv2

        height, width = frame.shape[:2]
        if (width, height) == (self.width, self.height):
            return frame
        return cv2.resize(frame, (self.width, self.height))

    def _apply_capture_properties(self, cap, is_camera):
        """Apply configured camera properties; frame resizing remains the fallback."""
        import cv2

        if not is_camera:
            return
        properties = (
            (cv2.CAP_PROP_FRAME_WIDTH, self.width),
            (cv2.CAP_PROP_FRAME_HEIGHT, self.height),
            (cv2.CAP_PROP_FPS, self.fps),
        )
        setter = getattr(cap, "set", None)
        if setter is None:
            return
        for prop, value in properties:
            if value:
                try:
                    setter(prop, float(value))
                except (AttributeError, TypeError, ValueError, cv2.error) as exc:
                    log.debug("Capture property %s could not be set: %s", prop, exc)

    def _open(self):
        import cv2

        is_camera = _is_camera_source(self.source)
        candidates = _backend_candidates(self.source)
        if not self.prefer_dshow and is_camera:
            candidates = [cv2.CAP_ANY]
        params = []
        if self._is_network_source():
            for name, value in (
                ("CAP_PROP_OPEN_TIMEOUT_MSEC", 3000),
                ("CAP_PROP_READ_TIMEOUT_MSEC", 3000),
            ):
                prop = getattr(cv2, name, None)
                if prop is not None:
                    params.extend((prop, value))
        for backend in candidates:
            try:
                cap = (
                    cv2.VideoCapture(self.source, backend, params)
                    if params
                    else cv2.VideoCapture(self.source, backend)
                )
            except (TypeError, cv2.error):
                try:
                    cap = cv2.VideoCapture(self.source)
                except (TypeError, cv2.error):
                    continue
            if cap.isOpened():
                self._apply_capture_properties(cap, is_camera)
                with self._cap_lock:
                    self.cap = cap
                return cap
            cap.release()
        return None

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
            if cap is None or not cap.isOpened():
                self.connected = False
                if cap is not None:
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
                    self._offer_latest((self._resize(frame), stamp))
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
