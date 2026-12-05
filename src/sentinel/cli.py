import argparse
import copy
import json
import logging
import math
import signal
import sys
import time
from pathlib import Path

import cv2

from .config import load, save_camera_calibration, save_overlays, validate
from .core import World
from .core.control import PanTiltController, SweepController
from .core.events import Event
from .core.geo import calibrate_camera
from .core.rules import RuleEngine
from .health import HealthSnapshot, process_memory_mb
from .io.alerts import AlertDispatcher
from .io.arduino import ArduinoBridge
from .io.detectors import HybridDetector
from .io.detectors.motion import MotionDetector
from .io.detectors.null import NullDetector
from .io.detectors.onnx_yolo import OnnxYoloDetector, OpenVinoYoloDetector
from .io.detectors.yolov8_light import create_light_detector
from .io.recorder import EventClipBuffer, Recorder
from .io.sources import OpenCVSource, SyntheticSource
from .io.sources.remote import RemoteSource
from .io.transport.commands import CommandClient, CommandServer
from .io.transport.zmq_pub import Publisher
from .io.transport.zmq_sub import Subscriber
from .ui.hud import HUD, TrackView
from .ui.minimal_hud import MinimalHUD

log = logging.getLogger("sentinel")


def _detector(cfg):
    if cfg["detector"] == "null":
        return NullDetector()
    if cfg["detector"] == "light":
        try:
            return create_light_detector(cfg)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            if not cfg.get("onnx_fallback_to_motion", False):
                raise SystemExit(
                    f"detector='{cfg['detector']}' requires a usable model: {exc}. "
                    "Fetch it with scripts/get_models.py (see the README) or set "
                    "onnx_fallback_to_motion = true to use MOG2 motion detection instead."
                ) from exc
            log.warning("Light detector unavailable (%s); falling back to MOG2", exc)
    elif cfg["detector"] in ("onnx", "openvino"):
        try:
            settings = (
                cfg["model_path"],
                cfg["yolo_confidence"],
                cfg["yolo_nms_threshold"],
                cfg["yolo_input_size"],
                cfg["yolo_classes"],
            )
            if cfg["detector"] == "openvino":
                return OpenVinoYoloDetector(*settings, device=cfg["openvino_device"])
            return OnnxYoloDetector(*settings)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            if not cfg.get("onnx_fallback_to_motion", False):
                raise SystemExit(
                    f"detector='{cfg['detector']}' requires a usable model: {exc}. "
                    "Fetch it with scripts/get_models.py (see the README) or set "
                    "onnx_fallback_to_motion = true to use MOG2 motion detection instead."
                ) from exc
            log.warning("ONNX detector unavailable (%s); falling back to MOG2", exc)
    elif cfg["detector"] == "hybrid":
        # Hybrid detector: motion + YOLO verification
        yolo_check_interval = cfg.get("yolo_check_interval", 3)
        track_timeout = cfg.get("track_timeout", 10)
        hybrid_model = cfg.get("hybrid_model_path") or "yolov8n.pt"
        legacy_model = cfg.get("model_path", "")
        if hybrid_model == "yolov8n.pt" and legacy_model.endswith(".pt"):
            # Backward compatibility for hybrid profiles that used model_path.
            hybrid_model = legacy_model
        return HybridDetector(
            min_area=cfg.get("min_area", 300),
            yolo_confidence=cfg.get("yolo_confidence", 0.4),
            yolo_check_interval=yolo_check_interval,
            track_timeout=track_timeout,
            model_path=hybrid_model,
            input_size=cfg.get("yolo_input_size", 320),
            device=cfg.get("yolo_device", "cpu"),
            nms_threshold=cfg.get("yolo_nms_threshold", 0.45),
            classes=cfg.get("yolo_classes", [0]),
        )
    return MotionDetector(cfg["min_area"])


def _frame_source(cfg, source=None):
    src = source or cfg["source"]
    if src == "synthetic":
        return SyntheticSource(cfg["width"], cfg["height"], cfg["fps"])
    if src == "remote":
        return RemoteSource(cfg["endpoint"], cfg.get("_auth_key"))
    return OpenCVSource(
        int(src) if str(src).isdigit() else src,
        loop=True,
        width=cfg["width"],
        height=cfg["height"],
        fps=cfg["fps"],
    )


HUD_MODES = ("DAY", "NIGHT", "THERMAL", "EDGES")
OVERLAY_ACTIONS = ("add_zone", "add_line", "add_poi", "move_overlay", "delete_overlay")


class NodeRuntime:
    """Owns every component of a `run` session and advances it one frame at a time.

    The old `run()` kept all of this in one 450-line function with closures. Splitting it into
    methods keeps the same behaviour while making each concern (commands, overlay edits, health,
    pan/tilt control, rules, rendering, publishing, cleanup) readable and testable on its own.
    """

    def __init__(self, args, cfg):
        self.args = args
        self.cfg = cfg
        self.stop = False
        self.locked_target = None

        self.source = _frame_source(cfg, args.source)
        self.world = World()
        self.detector = _detector(cfg)
        self.recorder = Recorder(
            cfg["data_dir"],
            not args.no_record and cfg["recording"],
            cfg["fps"],
            cfg["max_storage_mb"],
            cfg["max_log_mb"],
            cfg["log_backups"],
        )
        self.alert_dispatcher = AlertDispatcher(
            cfg.get("alert_webhook_url"),
            cfg.get("alert_command"),
            cfg.get("alert_levels"),
            cfg.get("alert_event_types"),
        )
        self.arduino = ArduinoBridge(args.arduino)
        self.pan_tilt = PanTiltController(
            limits=tuple(cfg["pan_tilt_limits"]),
            max_rate=cfg["pan_tilt_max_rate"],
            kp=cfg["pan_tilt_kp"],
            ki=cfg["pan_tilt_ki"],
            kd=cfg["pan_tilt_kd"],
            fov_h=cfg["camera_fov_h"],
            fov_v=cfg["camera_fov_v"],
        )
        self.sweep_controller = SweepController(tuple(cfg["pan_tilt_limits"]), cfg["sweep_rate"])
        self.sweep_active = cfg["sweep_enabled"]

        self.pending_ui_commands = []
        headless = args.headless or cfg["headless"]

        # Utiliser HUD minimal si spécifié dans la config, sinon HUD normal
        use_minimal = cfg.get("minimal_hud", False)
        if headless:
            self.hud = None
            self.overlay = MinimalHUD() if use_minimal else HUD()
        else:
            if use_minimal:
                self.hud = MinimalHUD(on_command=self.pending_ui_commands.append)
            else:
                self.hud = HUD(on_command=self.pending_ui_commands.append)
            self.overlay = self.hud

        self.overlay.sweep_enabled = self.sweep_active

        auth_key = cfg.get("_auth_key")
        is_node = args.role == "node"
        self.publisher = (
            Publisher(cfg["endpoint"], auth_key)
            if args.role == "all" and getattr(args, "publish", False)
            else None
        )
        self.node_publisher = Publisher(cfg["console_endpoint"], auth_key) if is_node else None
        self.command_server = CommandServer(cfg["command_endpoint"], auth_key) if is_node else None

        self.zones = self._initial_zones()
        self.lines = cfg.get("lines", [])
        self.pois = cfg.get("pois", [])
        self.rules = self._build_rules()

        preroll = cfg["preroll_seconds"] if args.preroll is None else args.preroll
        postroll = cfg["postroll_seconds"] if args.postroll is None else args.postroll
        self.clip_buffer = EventClipBuffer(int(preroll * cfg["fps"]), int(postroll * cfg["fps"]))

        # Loop timers and counters, (re)initialised by `_start_clock`.
        self.frame_count = 0
        self.latency_total = 0.0
        self._start_clock()

    # ------------------------------------------------------------------ setup helpers

    def _start_clock(self):
        now = time.monotonic()
        self.started_at = now
        self.last_frame = now
        self.last_heartbeat = now
        self.last_health = now
        self.last_control = now
        self.last_sweep_step = now
        self.last_sweep_command = now

    def _initial_zones(self):
        zones = self.cfg.get("zones", [])
        if zones or (self.args.source or self.cfg["source"]) != "synthetic":
            return zones
        width, height = self.cfg["width"], self.cfg["height"]
        return [
            {
                "name": "demo-perimeter",
                "polygon": [[0, 0], [width, 0], [width, height], [0, height]],
            }
        ]

    def _build_rules(self):
        return RuleEngine(
            self.zones,
            self.cfg["dwell_seconds"],
            self.cfg["cooldown_seconds"],
            self.lines,
            self.cfg.get("class_thresholds"),
        )

    def install_signal_handlers(self):
        def halt(*_):
            self.stop = True

        signal.signal(signal.SIGINT, halt)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, halt)

    # ------------------------------------------------------------------ commands

    def handle_command(self, command, tracks):
        if not isinstance(command, dict):
            return
        kind = command.get("type")
        if kind == "lock_target":
            if any(track.id == command.get("target_id") for track in tracks):
                self.locked_target = command["target_id"]
                log.info("Target lock set: %s", self.locked_target)
        elif kind in ("unlock_target", "emergency_stop"):
            if self.locked_target:
                log.info("Target lock cleared: %s", self.locked_target)
            self.locked_target = None
            if kind == "emergency_stop":
                self.sweep_active = False
                self.overlay.sweep_enabled = False
            self.arduino.command("STOP")
            if kind == "emergency_stop":
                log.warning("Emergency stop received")
        elif kind == "set_mode" and command.get("mode") in HUD_MODES:
            self.overlay.mode = command["mode"]
        elif kind == "set_sweep" and isinstance(command.get("enabled"), bool):
            self.sweep_active = command["enabled"]
            self.overlay.sweep_enabled = self.sweep_active
            if not self.sweep_active:
                self.arduino.command("STOP")
        elif kind in OVERLAY_ACTIONS:
            self._edit_overlays(command)

    def _poll_commands(self, tracks, drain=False):
        """Handle remote commands: one per frame normally, all of them while the source is down."""
        if not self.command_server:
            return
        command = self.command_server.receive()
        while command:
            self.handle_command(command, tracks)
            if not drain:
                return
            command = self.command_server.receive()

    def _drain_ui_commands(self, tracks):
        while self.pending_ui_commands:
            self.handle_command(self.pending_ui_commands.pop(0), tracks)

    def _sync_hud_lock(self):
        """In `all` mode the HUD owns the lock; release the servos when it is cleared."""
        if self.args.role == "all" and self.hud:
            was_locked = self.locked_target
            self.locked_target = self.hud.locked
            if was_locked and not self.locked_target:
                self.arduino.command("STOP")
        if self.command_server:
            self.overlay.locked = self.locked_target

    # ------------------------------------------------------------------ overlay edits

    def _edit_overlays(self, command):
        action = command["type"]
        new_zones, new_lines, new_pois = copy.deepcopy((self.zones, self.lines, self.pois))
        if action.startswith("add_"):
            self._add_overlay(action, command, new_zones, new_lines, new_pois)
        elif not self._modify_overlay(action, command, new_zones, new_lines, new_pois):
            return
        try:
            validate(
                {**self.cfg, "zones": new_zones, "lines": new_lines, "pois": new_pois},
            )
            save_overlays(self.args.config, new_zones, new_lines, new_pois)
        except (OSError, ValueError) as exc:
            log.warning("Rejected HUD edit: %s", exc)
            return
        self.zones, self.lines, self.pois = new_zones, new_lines, new_pois
        self.rules = self._build_rules()
        log.info("Saved HUD edit %s", action)

    @staticmethod
    def _add_overlay(action, command, zones, lines, pois):
        if action == "add_zone":
            zones.append(
                {"name": f"drawn-zone-{len(zones) + 1}", "polygon": command.get("polygon")}
            )
        elif action == "add_line":
            lines.append(
                {
                    "name": f"drawn-line-{len(lines) + 1}",
                    "start": command.get("start"),
                    "end": command.get("end"),
                }
            )
        else:  # add_poi
            pois.append(
                {
                    "name": f"poi-{len(pois) + 1}",
                    "kind": command.get("kind", "unknown"),
                    "position": command.get("position"),
                }
            )

    def _modify_overlay(self, action, command, zones, lines, pois):
        """Delete or move an existing overlay. Returns False if the request was rejected."""
        collections = {"zone": zones, "line": lines, "poi": pois}
        kind = command.get("kind")
        index = command.get("index")
        if (
            kind not in collections
            or not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < len(collections[kind])
        ):
            log.warning("Rejected HUD overlay edit with invalid selection")
            return False
        if action == "delete_overlay":
            collections[kind].pop(index)
            return True
        dx, dy = command.get("dx"), command.get("dy")
        if not self._valid_offset(dx, dy):
            log.warning("Rejected HUD overlay move with invalid offset")
            return False
        self._shift_overlay(kind, collections[kind][index], dx, dy)
        return True

    def _valid_offset(self, dx, dy):
        for value, limit in ((dx, self.cfg["width"]), (dy, self.cfg["height"])):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or abs(value) > limit
            ):
                return False
        return True

    @staticmethod
    def _shift_overlay(kind, item, dx, dy):
        if kind == "zone":
            item["polygon"] = [[x + dx, y + dy] for x, y in item["polygon"]]
        elif kind == "line":
            for endpoint in ("start", "end"):
                x, y = item[endpoint]
                item[endpoint] = [x + dx, y + dy]
        else:
            x, y = item["position"]
            item["position"] = [x + dx, y + dy]

    # ------------------------------------------------------------------ health

    def _publish_health(self, now, fps, track_count, source_ok):
        if not self.node_publisher or now - self.last_health < 1.0:
            return
        telemetry = self.arduino.telemetry or {}
        snapshot = HealthSnapshot(
            timestamp=now,
            fps=fps,
            inference_ms=self.detector.latency_ms,
            track_count=track_count,
            source_ok=source_ok,
            arduino_status=self.arduino.status,
            process_memory_mb=process_memory_mb(),
            arduino_sensor_status=self.arduino.sensor_status,
            arduino_pan_deg=telemetry.get("pan_deg"),
            arduino_tilt_deg=telemetry.get("tilt_deg"),
            compass_heading_deg=telemetry.get("heading_deg"),
        )
        self.node_publisher.send("health", snapshot.as_message())
        self.last_health = now

    # ------------------------------------------------------------------ pan/tilt control

    def _update_control(self, tracks, frame, now):
        if self.locked_target:
            target = next(
                (t for t in tracks if t.id == self.locked_target and not t.missed),
                None,
            )
            if target:
                angles = self.pan_tilt.update(
                    target.kalman.x,
                    target.kalman.y,
                    frame.shape[1],
                    frame.shape[0],
                    now - self.last_control,
                )
                if angles:
                    self.arduino.command(f"PAN,{angles[0]},TILT,{angles[1]}")
                self.last_control = now
            else:
                self.locked_target = None
                self.arduino.command("STOP")
        elif self.sweep_active:
            angles = self.sweep_controller.update(now - self.last_sweep_step)
            self.last_sweep_step = now
            interval = self.cfg["sweep_command_interval"]
            if angles and now - self.last_sweep_command >= interval:
                self.arduino.command(f"PAN,{angles[0]},TILT,{angles[1]}")
                self.last_sweep_command = now
        else:
            self.last_sweep_step = now

    # ------------------------------------------------------------------ rules and events

    def _emit(self, event):
        self.world.publish(event)
        self.recorder.event(event)
        self.alert_dispatcher.emit(event)

    def _evaluate_rules(self, tracks, now):
        for tid, name in self.rules.evaluate(tracks, now):
            event = Event(
                "zone_intrusion",
                "ALERTE",
                f"{tid} entered {name}",
                track_id=tid,
                details={"zone": name},
            )
            self._emit(event)
            self.clip_buffer.trigger(tid)
            log.warning(event.message)
            self.arduino.command("BUZZER,1")
        for tid, line_name, direction, crossing_time in self.rules.new_crossings:
            self._emit(
                Event(
                    "line_crossing",
                    "INFO",
                    f"{tid} crossed {line_name} ({direction})",
                    track_id=tid,
                    details={"line": line_name, "direction": direction, "time": crossing_time},
                )
            )

    # ------------------------------------------------------------------ rendering / output

    def _camera_pose(self):
        telemetry = self.arduino.telemetry or {}
        heading = telemetry.get("heading_deg")
        pan = telemetry.get("pan_deg", self.pan_tilt.pan)
        tilt = telemetry.get("tilt_deg", self.pan_tilt.tilt)
        offset = self.cfg["camera_heading_offset_deg"]
        if heading is not None:
            offset = (heading - pan + 90.0 + offset) % 360.0
        return {
            "pan_deg": pan,
            "tilt_deg": tilt,
            "heading_offset_deg": offset,
            "elevation_offset_deg": self.cfg["camera_elevation_offset_deg"],
            "compass_heading_deg": heading,
            "sensor_status": self.arduino.sensor_status,
        }

    def _render(self, frame, tracks, fps, pose):
        return self.overlay.render(
            frame,
            tracks,
            [e.message for e in self.world.events[-3:]],
            fps,
            self.detector.latency_ms,
            self.zones,
            self.lines,
            pois=self.pois,
            status={
                "node_ok": True,
                "source_ok": True,
                "arduino_status": self.arduino.status,
                "arduino_sensor_status": self.arduino.sensor_status,
                "process_memory_mb": process_memory_mb(),
                "sweep": self.sweep_active,
                "compass_heading_deg": pose["compass_heading_deg"],
            },
            camera_fov=(self.cfg["camera_fov_h"], self.cfg["camera_fov_v"]),
            camera_pose=pose,
        )

    def _record_clips(self, frame, rendered):
        annotated = self.cfg.get("recording_annotated", False)
        completed = self.clip_buffer.push(rendered if annotated else frame)
        if completed:
            ident, clip_frames = completed
            self.recorder.clip(clip_frames, ident)

    def _publish_frame(self, frame, stamp, tracks, pose):
        if not (self.publisher or self.node_publisher):
            return
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            return
        payload = {
            "ts": stamp,
            "source_id": getattr(self.source, "source_id", "unknown"),
            "jpeg": encoded.tobytes(),
        }
        if self.publisher:
            self.publisher.send("frame", payload)
        if self.node_publisher:
            payload.update(
                {
                    "tracks": [
                        {
                            "id": t.id,
                            "label": t.label,
                            "confidence": t.confidence,
                            "box": t.box,
                            "history": t.history,
                        }
                        for t in tracks
                    ],
                    "events": [
                        {"type": e.type, "level": e.level, "message": e.message}
                        for e in self.world.events[-5:]
                    ],
                    "locked": self.locked_target,
                    "mode": self.overlay.mode,
                    "zones": self.zones,
                    "lines": self.lines,
                    "pois": self.pois,
                    "sweep_enabled": self.sweep_active,
                    "camera_fov": [self.cfg["camera_fov_h"], self.cfg["camera_fov_v"]],
                    "camera_pose": pose,
                }
            )
            self.node_publisher.send("frame", payload)

    # ------------------------------------------------------------------ main loop

    def _handle_missing_frame(self):
        """Source returned nothing: keep the Arduino link, commands and health alive."""
        now = time.monotonic()
        self.arduino.poll()
        self._poll_commands(self.world.tracks, drain=True)
        self._publish_health(now, 0.0, len(self.world.tracks), source_ok=False)

    def _detect(self, frame):
        use_ground_truth = getattr(self.args, "synthetic_ground_truth", False)
        if use_ground_truth and isinstance(self.source, SyntheticSource):
            return self.source.detections()
        return self.detector.detect(frame)

    def _process_frame(self, frame, stamp):
        """Run one frame through the pipeline. Returns (rendered_frame, timestamp)."""
        tracks = self.world.update_detections(self._detect(frame))
        for track in tracks:
            if track.missed == 0:
                self.recorder.detection(track, time.time())

        now = time.monotonic()
        if now - self.last_heartbeat >= 1.0:
            self.arduino.heartbeat()
            self.last_heartbeat = now
        self.arduino.poll()
        fps = 1 / max(0.0001, now - self.last_frame)
        self.last_frame = now
        self._publish_health(now, fps, len(tracks), source_ok=True)

        self._poll_commands(tracks)
        self._drain_ui_commands(tracks)
        self._sync_hud_lock()
        self._update_control(tracks, frame, now)
        self._evaluate_rules(tracks, now)

        pose = self._camera_pose()
        rendered = self._render(frame, tracks, fps, pose)
        self._record_clips(frame, rendered)
        self.latency_total += self.detector.latency_ms
        self._publish_frame(frame, stamp, tracks, pose)
        self.frame_count += 1
        return rendered, now

    def loop(self):
        args = self.args
        self._start_clock()
        while not self.stop and (args.frames <= 0 or self.frame_count < args.frames):
            frame, stamp = self.source.read()
            if frame is None:
                self._handle_missing_frame()
                continue
            rendered, now = self._process_frame(frame, stamp)
            if self.hud and self.hud.show(rendered) == ord("q"):
                break
            if args.realtime:
                time.sleep(max(0, 1 / self.cfg["fps"] - (time.monotonic() - now)))
        elapsed = time.monotonic() - self.started_at
        log.info("run stopped: frames=%d elapsed=%.1fs", self.frame_count, elapsed)
        if getattr(args, "benchmark", False):
            elapsed = max(0.001, elapsed)
            print(
                f"frames={self.frame_count} fps={self.frame_count / elapsed:.2f} "
                f"mean_inference_ms={self.latency_total / max(1, self.frame_count):.3f}"
            )

    def close(self):
        partial_clip = self.clip_buffer.finish()
        if partial_clip:
            ident, clip_frames = partial_clip
            self.recorder.clip(clip_frames, ident)
        self.source.close()
        self.alert_dispatcher.close()
        self.arduino.close()
        for component in (self.publisher, self.node_publisher, self.command_server):
            if component:
                component.close()
        if self.hud:
            cv2.destroyAllWindows()


def run(args):
    cfg = load(args.config)
    if getattr(args, "endpoint", None):
        cfg["endpoint"] = args.endpoint
        validate(cfg)
    runtime = NodeRuntime(args, cfg)
    runtime.install_signal_handlers()
    try:
        runtime.loop()
    finally:
        runtime.close()
    return 0


def camera(args):
    cfg = load(args.config)
    if args.endpoint:
        cfg["endpoint"] = args.endpoint
        validate(cfg)
    source = _frame_source(cfg, args.source)
    pub = Publisher(cfg["endpoint"], cfg.get("_auth_key"))
    try:
        count = 0
        while args.frames <= 0 or count < args.frames:
            now = time.monotonic()
            frame, ts = source.read()
            if frame is None:
                continue
            ok, jpeg = cv2.imencode(".jpg", frame)
            if ok:
                pub.send(
                    "frame",
                    {
                        "ts": ts,
                        "source_id": getattr(source, "source_id", "unknown"),
                        "jpeg": jpeg.tobytes(),
                    },
                )
            count += 1
            if args.realtime:
                time.sleep(max(0, 1 / cfg["fps"] - (time.monotonic() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        source.close()
        pub.close()


def console(args):
    cfg = load(args.config)
    endpoint = args.endpoint or cfg["console_endpoint"]
    if args.endpoint:
        cfg["console_endpoint"] = endpoint
        validate(cfg)
    sub = Subscriber(endpoint, ("frame", "health"), cfg.get("_auth_key"))
    command_client = CommandClient(cfg["command_endpoint"], cfg.get("_auth_key"))
    hud = HUD(on_command=command_client.send)
    count = 0
    health = None
    try:
        while args.frames <= 0 or count < args.frames:
            topic, msg = sub.recv()
            if topic == "health" and msg:
                health = msg
                log.info(
                    "Node health fps=%.1f infer=%.1fms tracks=%s RSS=%.1fMiB source=%s Arduino=%s sensor=%s heading=%s",
                    health.get("fps", 0),
                    health.get("inference_ms", 0),
                    health.get("track_count", "?"),
                    health.get("process_memory_mb", 0),
                    "online" if health.get("source_ok") else "lost",
                    health.get("arduino_status", "unknown"),
                    health.get("arduino_sensor_status", "unknown"),
                    health.get("compass_heading_deg", "n/a"),
                )
                continue
            if msg and msg.get("jpeg"):
                import numpy as np

                frame = cv2.imdecode(np.frombuffer(msg["jpeg"], np.uint8), cv2.IMREAD_COLOR)
                tracks = [TrackView(**item) for item in msg.get("tracks", [])]
                events = msg.get("events", [])
                hud.locked = msg.get("locked")
                hud.sweep_enabled = bool(msg.get("sweep_enabled", False))
                if msg.get("mode") in ("DAY", "NIGHT", "THERMAL", "EDGES"):
                    hud.mode = msg["mode"]
                annotated = hud.render(
                    frame,
                    tracks,
                    events,
                    fps=health.get("fps", 0) if health else 0,
                    latency=health.get("inference_ms", 0) if health else 0,
                    zones=msg.get("zones", []),
                    lines=msg.get("lines", []),
                    pois=msg.get("pois", []),
                    status=(
                        {
                            "node_ok": True,
                            "source_ok": health.get("source_ok", False),
                            "arduino_status": health.get("arduino_status", "UNKNOWN"),
                            "arduino_sensor_status": health.get("arduino_sensor_status", "UNKNOWN"),
                            "process_memory_mb": health.get("process_memory_mb", 0),
                            "compass_heading_deg": health.get("compass_heading_deg"),
                            "sweep": hud.sweep_enabled,
                        }
                        if health
                        else {"node_ok": True, "source_ok": None}
                    ),
                    camera_fov=tuple(msg.get("camera_fov", (70.0, 43.0))),
                    camera_pose=msg.get("camera_pose", {}),
                )
                if not args.headless and hud.show(annotated) == ord("q"):
                    break
                count += 1
    except KeyboardInterrupt:
        pass
    finally:
        sub.close()
        command_client.close()
        if not args.headless:
            cv2.destroyAllWindows()


def main():
    from .console import configure_stdio

    configure_stdio()
    p = argparse.ArgumentParser(prog="sentinel")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--role", choices=("all", "node", "camera", "console"), default="all")
    r.add_argument("--source")
    r.add_argument("--config")
    r.add_argument("--headless", action="store_true")
    r.add_argument("--frames", type=int, default=0)
    r.add_argument("--realtime", action="store_true")
    r.add_argument("--no-record", action="store_true")
    r.add_argument("--synthetic-ground-truth", action="store_true")
    r.add_argument("--publish", action="store_true")
    r.add_argument("--endpoint")
    r.add_argument("--arduino")
    r.add_argument("--preroll", type=float)
    r.add_argument("--postroll", type=float)
    rp = sub.add_parser("replay")
    rp.add_argument("file")
    rp.add_argument("--headless", action="store_true")
    rp.add_argument("--frames", type=int, default=0)
    rp.add_argument("--config")
    rp.add_argument("--no-record", action="store_true")
    rp.add_argument("--preroll", type=float)
    rp.add_argument("--postroll", type=float)
    rp.add_argument("--arduino")
    b = sub.add_parser("bench")
    b.add_argument("--frames", type=int, default=300)
    b.add_argument("--config")
    rep = sub.add_parser("report")
    rep.add_argument("--file", default="data/events.jsonl")
    rep.add_argument("--csv")
    cal = sub.add_parser("calibrate", help="calibrate camera FOV from a known-size object")
    cal.add_argument("--pixel-height", type=float, required=True)
    cal.add_argument("--distance-m", type=float, required=True)
    cal.add_argument("--object-height-m", type=float, required=True)
    cal.add_argument("--config")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.cmd == "calibrate":
        try:
            cfg = load(args.config)
            focal_px, fov_h, fov_v = calibrate_camera(
                args.pixel_height,
                args.distance_m,
                args.object_height_m,
                cfg["width"],
                cfg["height"],
            )
            calibration = {
                "camera_fov_h": fov_h,
                "camera_fov_v": fov_v,
                "calibration_focal_px": focal_px,
                "calibration_distance_m": args.distance_m,
                "calibration_object_height_m": args.object_height_m,
                "calibration_pixel_height": args.pixel_height,
            }
            saved = save_camera_calibration(args.config, calibration)
        except (OSError, ValueError) as exc:
            p.error(str(exc))
        print(
            f"Focal length: {focal_px:.1f}px; FOV: {fov_h:.2f}° horizontal, {fov_v:.2f}° vertical"
        )
        print(f"Calibration saved to {saved}")
        return 0
    if args.cmd == "run":
        if args.role == "camera":
            return camera(args)
        if args.role == "console":
            return console(args)
        return run(args)
    if args.cmd == "replay":
        args.source = args.file
        args.role = "all"
        args.realtime = True
        return run(args)
    if args.cmd == "bench":
        args.source = "synthetic"
        args.role = "all"
        args.headless = True
        args.realtime = False
        args.no_record = True
        args.preroll = 0
        args.postroll = 0
        args.benchmark = True
        args.arduino = None
        args.endpoint = None
        args.publish = False
        return run(args)
    path = Path(args.file)
    event_paths = sorted(path.parent.glob(path.name + "*"), reverse=True)
    rows = [
        json.loads(line)
        for event_path in event_paths
        for line in event_path.read_text(encoding="utf8").splitlines()
        if line.strip()
    ]
    from collections import Counter

    counts = Counter((row.get("type", "unknown"), row.get("level", "unknown")) for row in rows)
    classes = Counter(
        row.get("details", {}).get("class", "unknown")
        for row in rows
        if row.get("type") == "detection"
    )
    hours = Counter(
        row.get("timestamp", "")[:13]
        for row in rows
        if row.get("type") == "detection" and row.get("timestamp")
    )
    intrusions = sum(row.get("type") == "zone_intrusion" for row in rows)
    print(f"Events: {len(rows)}")
    for (event_type, level), count in sorted(counts.items()):
        print(f"{event_type} [{level}]: {count}")
    print(f"Intrusions: {intrusions}")
    for label, count in sorted(classes.items()):
        print(f"Detections {label}: {count}")
    if hours:
        peak, count = hours.most_common(1)[0]
        print(f"Peak detection hour UTC: {peak}:00 ({count} detections)")
    import csv

    csv_path = Path(args.csv) if args.csv else path.with_name("report.csv")
    with csv_path.open("w", newline="", encoding="utf8") as output:
        writer = csv.DictWriter(output, fieldnames=("metric", "value"))
        writer.writeheader()
        metrics = [
            (f"events.{kind}.{level}", count) for (kind, level), count in sorted(counts.items())
        ]
        metrics.extend((f"detections.{label}", count) for label, count in sorted(classes.items()))
        metrics.append(("intrusions", intrusions))
        if hours:
            peak, count = hours.most_common(1)[0]
            metrics.append(("peak_hour_utc", f"{peak}:00 ({count})"))
        writer.writerows({"metric": key, "value": value} for key, value in metrics)
    print(f"CSV: {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
