from sentinel.io.sources.opencv_source import OpenCVSource


def test_missing_video_source_returns_none_and_closes_cleanly(tmp_path):
    source = OpenCVSource(str(tmp_path / "missing.mp4"), loop=True)
    try:
        frame, timestamp = source.read()
        assert frame is None
        assert timestamp > 0
    finally:
        source.close()
    assert not source._thread.is_alive()


def test_subscriber_recovers_after_publisher_restart():
    import socket
    import time

    from sentinel.io.transport.zmq_pub import Publisher
    from sentinel.io.transport.zmq_sub import Subscriber

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    endpoint = f"tcp://127.0.0.1:{port}"
    subscriber = Subscriber(endpoint, ("frame",))
    publisher = Publisher(endpoint)
    try:
        time.sleep(0.3)
        deadline = time.monotonic() + 2
        message = None
        while time.monotonic() < deadline:
            publisher.send("frame", {"generation": 1})
            _topic, message = subscriber.recv()
            if message:
                break
        assert message == {"generation": 1}

        publisher.close()
        time.sleep(0.2)
        publisher = Publisher(endpoint)
        deadline = time.monotonic() + 4
        message = None
        while time.monotonic() < deadline:
            publisher.send("frame", {"generation": 2})
            _topic, message = subscriber.recv()
            if message:
                break
        assert message == {"generation": 2}
    finally:
        publisher.close()
        subscriber.close()


def test_opencv_source_recovers_after_open_and_read_failures(monkeypatch):
    import time

    import cv2
    import numpy as np

    attempts = 0

    class FakeCapture:
        def __init__(self, *_args):
            nonlocal attempts
            attempts += 1
            self.opened = attempts > 1
            self.returned_frame = False

        def isOpened(self):
            return self.opened

        def read(self):
            if not self.returned_frame:
                self.returned_frame = True
                return True, np.full((8, 8, 3), attempts, dtype=np.uint8)
            return False, None

        def release(self):
            pass

    monkeypatch.setattr(cv2, "VideoCapture", FakeCapture)
    source = OpenCVSource(0, max_backoff=0.25)
    try:
        deadline = time.monotonic() + 3
        recovered_frame = None
        while time.monotonic() < deadline and attempts < 3:
            recovered_frame, _stamp = source.read()
        if recovered_frame is None:
            recovered_frame, _stamp = source.read()
        assert attempts >= 3
        assert recovered_frame is not None
        assert recovered_frame.shape == (8, 8, 3)
    finally:
        source.close()


def test_windows_camera_prefers_dshow_and_files_use_default():
    import cv2

    from sentinel.io.sources.opencv_source import _backend_candidates

    assert _backend_candidates(0, "nt")[0] == cv2.CAP_DSHOW
    assert _backend_candidates("0", "nt")[0] == cv2.CAP_DSHOW
    assert _backend_candidates("clip.mp4", "nt") == [cv2.CAP_ANY]
    assert _backend_candidates(0, "posix") == [cv2.CAP_ANY]


def test_opencv_source_resizes_frames_to_configured_size(monkeypatch):
    import cv2
    import numpy as np

    class FakeCapture:
        def __init__(self, *_args):
            self.returned = False

        def isOpened(self):
            return True

        def read(self):
            if self.returned:
                return False, None
            self.returned = True
            return True, np.zeros((8, 8, 3), dtype=np.uint8)

        def set(self, *_args):
            return True

        def release(self):
            pass

    monkeypatch.setattr(cv2, "VideoCapture", FakeCapture)
    source = OpenCVSource(0, width=4, height=6, max_backoff=0.1)
    try:
        frame, _stamp = source.read()
        assert frame is not None
        assert frame.shape == (6, 4, 3)
    finally:
        source.close()


def test_remote_source_preserves_camera_id_and_monotonic_stamp(monkeypatch):
    import cv2
    import numpy as np

    from sentinel.io.sources import remote

    ok, jpeg = cv2.imencode(".jpg", np.zeros((8, 8, 3), dtype=np.uint8))
    assert ok

    class FakeSubscriber:
        def __init__(self, *_args):
            pass

        def recv(self):
            return "frame", {"jpeg": jpeg.tobytes(), "ts": 123.5, "source_id": "camera-7"}

        def close(self):
            pass

    monkeypatch.setattr(remote, "Subscriber", FakeSubscriber)
    source = remote.RemoteSource("tcp://127.0.0.1:5556")
    frame, stamp = source.read()
    assert frame.shape == (8, 8, 3)
    assert stamp == 123.5
    assert source.source_id == "camera-7"
    source.close()


def test_remote_source_drops_malformed_frames_without_crashing(monkeypatch):
    from sentinel.io.sources import remote

    class FakeSubscriber:
        def __init__(self, *_args):
            self.messages = iter(
                [
                    ("frame", ["not", "a", "mapping"]),
                    ("frame", {"jpeg": b"invalid-jpeg", "ts": float("nan")}),
                ]
            )

        def recv(self):
            return next(self.messages)

        def close(self):
            pass

    monkeypatch.setattr(remote, "Subscriber", FakeSubscriber)
    source = remote.RemoteSource("tcp://127.0.0.1:5556")
    first, first_stamp = source.read()
    second, second_stamp = source.read()
    assert first is None and second is None
    assert first_stamp > 0 and second_stamp > 0
    assert source.source_id == "tcp://127.0.0.1:5556"
    source.close()
