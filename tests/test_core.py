import subprocess
import sys
from datetime import UTC

from sentinel.core import Detection, World
from sentinel.core.geo import (
    angles_to_pixel,
    calibrate_camera,
    estimate_distance,
    pixel_to_angles,
    relative_to_absolute,
)
from sentinel.core.rules import RuleEngine


def test_tracker_ids_survive_short_occlusion_and_crossing():
    w = World()
    a = Detection(100, 100, 20, 30, 0.9, "person")
    b = Detection(200, 100, 20, 30, 0.9, "person")
    w.update_detections([a, b])
    ids = {t.id for t in w.tracks}
    assert len(ids) == 2
    for x, y in [(120, 100), (140, 100), (150, 100), (160, 100), (180, 100)]:
        w.update_detections(
            [
                Detection(x, 100, 20, 30, 0.9, "person"),
                Detection(300 - x, 100, 20, 30, 0.9, "person"),
            ]
        )
    by_id = {track.id: track.kalman.x for track in w.tracks}
    assert by_id["TGT-001"] > by_id["TGT-002"]
    w.update_detections([])
    w.update_detections(
        [Detection(200, 100, 20, 30, 0.9, "person"), Detection(100, 100, 20, 30, 0.9, "person")]
    )
    assert {t.id for t in w.tracks} == ids


def test_hungarian_assignment_finds_global_minimum():
    from sentinel.core.tracker import linear_assignment

    assert set(linear_assignment([[1.0, 2.0], [1.1, 100.0]])) == {(0, 1), (1, 0)}


def test_geometry_roundtrip_and_distance():
    a = pixel_to_angles(200, 100, 640, 360)
    p = angles_to_pixel(*a, 640, 360)
    assert abs(p[0] - 200) < 1e-6 and abs(p[1] - 100) < 1e-6
    assert 5 < estimate_distance(100, 360) < 10


def test_camera_calibration_recovers_known_range_and_absolute_pose():
    focal, fov_h, fov_v = calibrate_camera(100, 10, 2, 640, 360)
    assert focal == 500
    assert 60 < fov_h < 70 and 35 < fov_v < 45
    assert abs(estimate_distance(100, 360, 2, fov_v) - 10) < 1e-6
    azimuth, elevation = relative_to_absolute(10, -3, 110, 95, 30, 2)
    assert azimuth == 60 and elevation == 4


def test_calibrate_command_persists_camera_fov(tmp_path):
    config_path = tmp_path / "camera.toml"
    config_path.write_text("width = 640\nheight = 360\n", encoding="utf8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "sentinel.cli",
            "calibrate",
            "--pixel-height",
            "100",
            "--distance-m",
            "10",
            "--object-height-m",
            "2",
            "--config",
            str(config_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    from sentinel.config import load

    config = load(config_path)
    assert abs(config["camera_fov_v"] - 39.5977527) < 1e-5
    assert (tmp_path / "camera.camera.toml").exists()


def test_zone_dwell_and_cooldown():
    rules = RuleEngine([{"name": "yard", "polygon": [(0, 0), (10, 0), (10, 10), (0, 10)]}], 2, 5)

    class T:
        id = "TGT-001"
        kalman = type("K", (), {"x": 5, "y": 5})()

    assert rules.evaluate([T()], 0) == []
    assert rules.evaluate([T()], 2) == [("TGT-001", "yard")]
    assert rules.evaluate([T()], 4) == []
    assert rules.evaluate([T()], 7) == [("TGT-001", "yard")]


def test_line_crossing_counts_both_directions():
    rules = RuleEngine(lines=[{"name": "gate", "start": (5, 0), "end": (5, 10)}])

    class TrackStub:
        id = "TGT-001"
        kalman = type("K", (), {"x": 2, "y": 5})()

    t = TrackStub()
    rules.evaluate([t], 0)
    t.kalman.x = 8
    rules.evaluate([t], 1)
    t.kalman.x = 2
    rules.evaluate([t], 2)
    assert rules.crossing_counts["gate"] == {"positive": 1, "negative": 1}


def test_line_crossing_ignores_crossings_outside_the_segment():
    rules = RuleEngine(lines=[{"name": "gate", "start": (5, 0), "end": (5, 10)}])

    class TrackStub:
        id = "TGT-001"
        kalman = type("K", (), {"x": 2, "y": -5})()

    track = TrackStub()
    rules.evaluate([track], 0)
    track.kalman.x = 8
    rules.evaluate([track], 1)
    assert rules.crossing_counts["gate"] == {"positive": 0, "negative": 0}


def test_kalman_converges_on_noisy_linear_path():
    from sentinel.core.kalman import Kalman

    filt = Kalman(0, 0)
    for i in range(1, 80):
        filt.predict()
        filt.update(i + (i % 3 - 1) * 0.2, 2 * i + (i % 2) * 0.2)
    assert abs(filt.x - 79) < 2
    assert abs(filt.y - 158) < 2


def test_core_import_does_not_load_opencv_or_zmq():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, sentinel.core; assert 'cv2' not in sys.modules and 'zmq' not in sys.modules",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_hmac_transport_authenticates_message_and_detects_tampering():
    import msgpack
    import pytest

    from sentinel.io.transport.protocol import pack, unpack

    key = b"k" * 32
    packet = pack({"topic": "frame", "body": b"jpeg"}, key)
    assert unpack(packet, key) == {"topic": "frame", "body": b"jpeg"}
    with pytest.raises(ValueError):
        unpack(packet, b"x" * 32)
    envelope = msgpack.unpackb(packet, raw=False)
    envelope["payload"] = b"changed"
    with pytest.raises(ValueError):
        unpack(msgpack.packb(envelope, use_bin_type=True), key)


def test_recorder_rotates_event_log_and_prunes_old_clips(tmp_path):
    from sentinel.io.recorder import Recorder

    recorder = Recorder(
        tmp_path,
        max_storage_mb=0.000008,
        max_log_mb=0.000001,
        log_backups=1,
    )
    recorder.event({"event": "first"})
    recorder.event({"event": "second"})
    assert (tmp_path / "events.jsonl.1").exists()
    assert (tmp_path / "events.jsonl").exists()
    older = tmp_path / "event-old.avi"
    newer = tmp_path / "event-new.avi"
    older.write_bytes(b"123456")
    newer.write_bytes(b"123456")
    import os

    os.utime(older, (1, 1))
    recorder._prune_clips()
    assert not older.exists() and newer.exists()


def test_event_clip_buffer_has_exact_pre_and_post_roll():
    from sentinel.io.recorder import EventClipBuffer

    buffer = EventClipBuffer(pre_frames=3, post_frames=2)
    for index in range(4):
        buffer.push(bytearray([index]))
    buffer.trigger("TGT-007")
    assert buffer.push(bytearray([4])) is None
    ident, frames = buffer.push(bytearray([5]))
    assert ident == "TGT-007"
    assert [frame[0] for frame in frames] == [1, 2, 3, 4, 5]


def test_config_requires_key_for_non_loopback_transport(tmp_path):
    import pytest

    from sentinel.config import DEFAULT, validate

    config = DEFAULT.copy()
    config["endpoint"] = "tcp://192.168.1.20:5556"
    with pytest.raises(ValueError, match="auth_key_file"):
        validate(config)
    key_path = tmp_path / "sentinel.key"
    key_path.write_bytes(b"s" * 32)
    config["auth_key_file"] = str(key_path)
    assert validate(config)["_auth_key"] == b"s" * 32


def test_hud_overlays_persist_and_reload_from_toml_sidecar(tmp_path):
    from sentinel.config import load, save_overlays

    config_path = tmp_path / "laptop.toml"
    config_path.write_text('data_dir = "data"\n', encoding="utf8")
    zones = [{"name": "yard", "polygon": [[1, 2], [20, 2], [20, 30]]}]
    lines = [{"name": "gate", "start": [2, 4], "end": [30, 40]}]
    pois = [{"name": "poi-1", "kind": "unknown", "position": [12, 14]}]
    saved = save_overlays(config_path, zones, lines, pois)
    loaded = load(config_path)
    assert saved.name == "laptop.overlays.toml"
    assert loaded["zones"] == zones
    assert loaded["lines"] == lines
    assert loaded["pois"] == pois


def test_webhook_config_rejects_nonlocal_destinations():
    import pytest

    from sentinel.config import DEFAULT, validate

    config = DEFAULT.copy()
    config["alert_webhook_url"] = "https://example.com/hook"
    with pytest.raises(ValueError, match="private/local host"):
        validate(config)
    config["alert_webhook_url"] = "http://localhost:8080/hook"
    assert validate(config)["alert_webhook_url"] == "http://localhost:8080/hook"


def test_zone_class_threshold_and_schedule():
    from datetime import datetime

    zone = {
        "name": "yard",
        "polygon": [(0, 0), (10, 0), (10, 10), (0, 10)],
        "classes": ["person"],
        "active_hours": ["09:00", "17:00"],
        "active_days": [0],
    }
    rules = RuleEngine([zone], dwell_seconds=1, class_thresholds={"person": 0.6})

    class T:
        id = "TGT-007"
        label = "person"
        confidence = 0.8
        kalman = type("K", (), {"x": 5, "y": 5})()

    monday = datetime(2026, 1, 5, 10, tzinfo=UTC)
    assert rules.evaluate([T()], 0, monday) == []
    assert rules.evaluate([T()], 2, monday) == [("TGT-007", "yard")]
    weekend = datetime(2026, 1, 10, 10, tzinfo=UTC)
    assert rules.evaluate([T()], 3, weekend) == []


def test_console_command_channel_delivers_authenticated_commands():
    import time
    import uuid

    from sentinel.io.transport.commands import CommandClient, CommandServer

    endpoint = f"inproc://sentinel-{uuid.uuid4()}"
    key = b"q" * 32
    server = CommandServer(endpoint, key)
    client = CommandClient(endpoint, key)
    try:
        time.sleep(0.02)
        assert client.send({"type": "lock_target", "target_id": "TGT-007"})
        command = None
        for _ in range(50):
            command = server.receive()
            if command:
                break
            time.sleep(0.01)
        assert command == {"type": "lock_target", "target_id": "TGT-007"}
    finally:
        client.close()
        server.close()


def test_pan_tilt_controller_is_bounded_and_recenters():
    from sentinel.core.control import PanTiltController

    controller = PanTiltController(max_rate=20, kp=2, ki=0, kd=0)
    first = controller.update(640, 180, 640, 360, 0.1)
    assert first == (92, 90)
    for _ in range(100):
        controller.update(640, 180, 640, 360, 0.25)
    assert 10 <= controller.pan <= 170 and 10 <= controller.tilt <= 170
    assert controller.pan <= 170


def test_sweep_controller_reverses_at_soft_limits():
    from sentinel.core.control import SweepController

    sweep = SweepController((10, 14), rate=4, pan=12, tilt=90)
    commands = [sweep.update(0.25) for _ in range(6)]
    assert commands[1] == (14, 14)
    assert commands[2] == (13, 14)
    assert all(10 <= pan <= 14 and tilt == 14 for pan, tilt in commands if pan is not None)


def test_arduino_bridge_checks_ack_and_reconnects(monkeypatch):
    import sys
    import types
    import zlib

    from sentinel.io.arduino import ArduinoBridge, encode

    instances = []

    class FakeSerial:
        def __init__(self, _port, _baud, timeout):
            assert timeout == 0.1
            self.lines = []
            self.writes = []
            self.fail_write = len(instances) == 0
            instances.append(self)

        @property
        def in_waiting(self):
            return len(self.lines)

        def write(self, data):
            if self.fail_write:
                raise OSError("simulated disconnect")
            self.writes.append(data)

        def readline(self):
            return self.lines.pop(0)

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(Serial=FakeSerial))
    bridge = ArduinoBridge("fake-port")
    assert bridge.status == "CONNECTED"
    bridge.command("HB")
    assert bridge.ser is None
    assert bridge.status == "RECONNECTING"

    bridge._next_connect = 0
    bridge.command("STOP")
    assert bridge.ser is instances[1]
    assert bridge.status == "CONNECTED"
    assert instances[1].writes == [encode(2, "STOP").encode()]

    body = "1,2,OK"
    checksum = zlib.crc32(body.encode()) & 0xFFFFFFFF
    instances[1].lines.extend(
        [
            b"!1,2,OK,00000000\n",
            f"!{body},{checksum:08X}\n".encode(),
        ]
    )
    assert bridge.poll() == [{"version": "1", "sequence": 2, "status": "OK"}]
    assert bridge.ack_count == 1
    telemetry_body = "1,3,STATUS,100,85,127.5,OK"
    telemetry_checksum = zlib.crc32(telemetry_body.encode()) & 0xFFFFFFFF
    instances[1].lines.append(f"!{telemetry_body},{telemetry_checksum:08X}\n".encode())
    assert bridge.poll() == [
        {
            "version": "1",
            "sequence": 3,
            "status": "STATUS",
            "pan_deg": 100,
            "tilt_deg": 85,
            "heading_deg": 127.5,
            "sensor_status": "OK",
        }
    ]
    assert bridge.telemetry["heading_deg"] == 127.5
    assert bridge.telemetry["sensor_status"] == "OK"
    no_compass_body = "1,4,STATUS,100,85,NA,NO_COMPASS"
    no_compass_checksum = zlib.crc32(no_compass_body.encode()) & 0xFFFFFFFF
    instances[1].lines.append(f"!{no_compass_body},{no_compass_checksum:08X}\n".encode())
    assert bridge.poll()[0]["sensor_status"] == "NO_COMPASS"
    assert bridge.telemetry["heading_deg"] is None
    bridge.close()
