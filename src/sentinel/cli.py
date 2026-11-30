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
from .io.detectors.motion import MotionDetector
from .io.detectors.onnx_yolo import OnnxYoloDetector
from .io.recorder import EventClipBuffer, Recorder
from .io.sources import OpenCVSource, SyntheticSource
from .io.sources.remote import RemoteSource
from .io.transport.commands import CommandClient, CommandServer
from .io.transport.zmq_pub import Publisher
from .io.transport.zmq_sub import Subscriber
from .ui.hud import HUD, TrackView

log = logging.getLogger("sentinel")


def _detector(cfg):
    if cfg["detector"] == "onnx":
        try:
            return OnnxYoloDetector(
                cfg["model_path"],
                cfg["yolo_confidence"],
                cfg["yolo_nms_threshold"],
                cfg["yolo_input_size"],
                cfg["yolo_classes"],
            )
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            if not cfg.get("onnx_fallback_to_motion", False):
                raise SystemExit(
                    f"detector='onnx' requires a usable model: {exc}. "
                    "Fetch it with scripts/get_models.py (see docs/person-detection.md) or set "
                    "onnx_fallback_to_motion = true to use MOG2 motion detection instead."
                ) from exc
            log.warning("ONNX detector unavailable (%s); falling back to MOG2", exc)
    return MotionDetector(cfg["min_area"])


def _frame_source(cfg, source=None):
    src = source or cfg["source"]
    if src == "synthetic":
        return SyntheticSource(cfg["width"], cfg["height"], cfg["fps"])
    if src == "remote":
        return RemoteSource(cfg["endpoint"], cfg.get("_auth_key"))
    return OpenCVSource(int(src) if str(src).isdigit() else src, loop=True)


def run(args):
    cfg = load(args.config)
    if getattr(args, "endpoint", None):
        cfg["endpoint"] = args.endpoint
        validate(cfg)
    source = _frame_source(cfg, args.source)
    world = World()
    detector = _detector(cfg)
    recorder = Recorder(
        cfg["data_dir"],
        not args.no_record and cfg["recording"],
        cfg["fps"],
        cfg["max_storage_mb"],
        cfg["max_log_mb"],
        cfg["log_backups"],
    )
    alert_dispatcher = AlertDispatcher(
        cfg.get("alert_webhook_url"),
        cfg.get("alert_command"),
        cfg.get("alert_levels"),
        cfg.get("alert_event_types"),
    )
    arduino = ArduinoBridge(args.arduino)
    pan_tilt = PanTiltController(
        limits=tuple(cfg["pan_tilt_limits"]),
        max_rate=cfg["pan_tilt_max_rate"],
        kp=cfg["pan_tilt_kp"],
        ki=cfg["pan_tilt_ki"],
        kd=cfg["pan_tilt_kd"],
        fov_h=cfg["camera_fov_h"],
        fov_v=cfg["camera_fov_v"],
    )
    sweep_controller = SweepController(tuple(cfg["pan_tilt_limits"]), cfg["sweep_rate"])
    sweep_active = cfg["sweep_enabled"]
    pending_ui_commands = []
    hud = None if args.headless or cfg["headless"] else HUD(on_command=pending_ui_commands.append)
    overlay = hud or HUD()
    overlay.sweep_enabled = sweep_active
    publisher = (
        Publisher(cfg["endpoint"], cfg.get("_auth_key"))
        if args.role == "all" and getattr(args, "publish", False)
        else None
    )
    node_publisher = (
        Publisher(cfg["console_endpoint"], cfg.get("_auth_key")) if args.role == "node" else None
    )
    command_server = (
        CommandServer(cfg["command_endpoint"], cfg.get("_auth_key"))
        if args.role == "node"
        else None
    )
    locked_target = None
    zones = cfg.get("zones", [])
    if not zones and (args.source or cfg["source"]) == "synthetic":
        zones = [
            {
                "name": "demo-perimeter",
                "polygon": [
                    [0, 0],
                    [cfg["width"], 0],
                    [cfg["width"], cfg["height"]],
                    [0, cfg["height"]],
                ],
            }
        ]
    lines = cfg.get("lines", [])
    pois = cfg.get("pois", [])
    rules = RuleEngine(
        zones,
        cfg["dwell_seconds"],
        cfg["cooldown_seconds"],
        lines,
        cfg.get("class_thresholds"),
    )

    def handle_command(command, tracks):
        nonlocal locked_target, zones, lines, pois, rules, sweep_active
        if not isinstance(command, dict):
            return
        if command.get("type") == "lock_target" and any(
            track.id == command.get("target_id") for track in tracks
        ):
            locked_target = command["target_id"]
            log.info("Target lock set: %s", locked_target)
        elif command.get("type") == "unlock_target" or command.get("type") == "emergency_stop":
            if locked_target:
                log.info("Target lock cleared: %s", locked_target)
            locked_target = None
            if command.get("type") == "emergency_stop":
                sweep_active = False
                overlay.sweep_enabled = False
            arduino.command("STOP")
            if command.get("type") == "emergency_stop":
                log.warning("Emergency stop received")
        elif command.get("type") == "set_mode" and command.get("mode") in (
            "DAY",
            "NIGHT",
            "THERMAL",
            "EDGES",
        ):
            overlay.mode = command["mode"]
        elif command.get("type") == "set_sweep" and isinstance(command.get("enabled"), bool):
            sweep_active = command["enabled"]
            overlay.sweep_enabled = sweep_active
            if not sweep_active:
                arduino.command("STOP")
        elif command.get("type") in (
            "add_zone",
            "add_line",
            "add_poi",
            "move_overlay",
            "delete_overlay",
        ):
            new_zones, new_lines, new_pois = copy.deepcopy((zones, lines, pois))
            action = command["type"]
            if action == "add_zone":
                new_zones.append(
                    {"name": f"drawn-zone-{len(new_zones) + 1}", "polygon": command.get("polygon")}
                )
            elif action == "add_line":
                new_lines.append(
                    {
                        "name": f"drawn-line-{len(new_lines) + 1}",
                        "start": command.get("start"),
                        "end": command.get("end"),
                    }
                )
            elif action == "add_poi":
                new_pois.append(
                    {
                        "name": f"poi-{len(new_pois) + 1}",
                        "kind": command.get("kind", "unknown"),
                        "position": command.get("position"),
                    }
                )
            else:
                kind = command.get("kind")
                collections = {"zone": new_zones, "line": new_lines, "poi": new_pois}
                index = command.get("index")
                if (
                    kind not in collections
                    or not isinstance(index, int)
                    or isinstance(index, bool)
                    or not 0 <= index < len(collections[kind])
                ):
                    log.warning("Rejected HUD overlay edit with invalid selection")
                    return
                if action == "delete_overlay":
                    collections[kind].pop(index)
                else:
                    dx, dy = command.get("dx"), command.get("dy")
                    if (
                        isinstance(dx, bool)
                        or isinstance(dy, bool)
                        or not isinstance(dx, (int, float))
                        or not isinstance(dy, (int, float))
                        or not math.isfinite(dx)
                        or not math.isfinite(dy)
                        or abs(dx) > cfg["width"]
                        or abs(dy) > cfg["height"]
                    ):
                        log.warning("Rejected HUD overlay move with invalid offset")
                        return
                    item = collections[kind][index]
                    if kind == "zone":
                        item["polygon"] = [[x + dx, y + dy] for x, y in item["polygon"]]
                    elif kind == "line":
                        for endpoint in ("start", "end"):
                            x, y = item[endpoint]
                            item[endpoint] = [x + dx, y + dy]
                    else:
                        x, y = item["position"]
                        item["position"] = [x + dx, y + dy]
            try:
                validate({**cfg, "zones": new_zones, "lines": new_lines, "pois": new_pois})
                save_overlays(args.config, new_zones, new_lines, new_pois)
            except (OSError, ValueError) as exc:
                log.warning("Rejected HUD edit: %s", exc)
                return
            zones, lines, pois = new_zones, new_lines, new_pois
            rules = RuleEngine(
                zones,
                cfg["dwell_seconds"],
                cfg["cooldown_seconds"],
                lines,
                cfg.get("class_thresholds"),
            )
            log.info("Saved HUD edit %s", action)

    preroll = cfg["preroll_seconds"] if args.preroll is None else args.preroll
    postroll = cfg["postroll_seconds"] if args.postroll is None else args.postroll
    clip_buffer = EventClipBuffer(int(preroll * cfg["fps"]), int(postroll * cfg["fps"]))
    stop = False

    def halt(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, halt)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, halt)
    try:
        start = time.monotonic()
        count = 0
        last = start
        last_heartbeat = start
        last_health = start
        last_control = start
        last_sweep_step = start
        last_sweep_command = start
        latency_total = 0.0
        while not stop and (args.frames <= 0 or count < args.frames):
            frame, stamp = source.read()
            if frame is None:
                now = time.monotonic()
                arduino.poll()
                if command_server:
                    command = command_server.receive()
                    while command:
                        handle_command(command, world.tracks)
                        command = command_server.receive()
                if node_publisher and now - last_health >= 1.0:
                    node_publisher.send(
                        "health",
                        HealthSnapshot(
                            timestamp=now,
                            fps=0.0,
                            inference_ms=detector.latency_ms,
                            track_count=len(world.tracks),
                            source_ok=False,
                            arduino_status=arduino.status,
                            process_memory_mb=process_memory_mb(),
                            arduino_sensor_status=arduino.sensor_status,
                            arduino_pan_deg=(arduino.telemetry or {}).get("pan_deg"),
                            arduino_tilt_deg=(arduino.telemetry or {}).get("tilt_deg"),
                            compass_heading_deg=(arduino.telemetry or {}).get("heading_deg"),
                        ).as_message(),
                    )
                    last_health = now
                continue
            use_ground_truth = getattr(args, "synthetic_ground_truth", False)
            detections = (
                source.detections()
                if isinstance(source, SyntheticSource) and use_ground_truth
                else detector.detect(frame)
            )
            tracks = world.update_detections(detections)
            for track in tracks:
                if track.missed == 0:
                    recorder.detection(track, time.time())
            now = time.monotonic()
            if now - last_heartbeat >= 1.0:
                arduino.heartbeat()
                last_heartbeat = now
            arduino.poll()
            fps = 1 / max(0.0001, now - last)
            last = now
            if node_publisher and now - last_health >= 1.0:
                health = HealthSnapshot(
                    timestamp=now,
                    fps=fps,
                    inference_ms=detector.latency_ms,
                    track_count=len(tracks),
                    source_ok=True,
                    arduino_status=arduino.status,
                    process_memory_mb=process_memory_mb(),
                    arduino_sensor_status=arduino.sensor_status,
                    arduino_pan_deg=(arduino.telemetry or {}).get("pan_deg"),
                    arduino_tilt_deg=(arduino.telemetry or {}).get("tilt_deg"),
                    compass_heading_deg=(arduino.telemetry or {}).get("heading_deg"),
                )
                node_publisher.send("health", health.as_message())
                last_health = now
            if command_server:
                command = command_server.receive()
                if command:
                    handle_command(command, tracks)
            while pending_ui_commands:
                handle_command(pending_ui_commands.pop(0), tracks)
            if args.role == "all" and hud:
                was_locked = locked_target
                locked_target = hud.locked
                if was_locked and not locked_target:
                    arduino.command("STOP")
            if command_server:
                overlay.locked = locked_target
            if locked_target:
                target = next(
                    (track for track in tracks if track.id == locked_target and not track.missed),
                    None,
                )
                if target:
                    angles = pan_tilt.update(
                        target.kalman.x,
                        target.kalman.y,
                        frame.shape[1],
                        frame.shape[0],
                        now - last_control,
                    )
                    if angles:
                        arduino.command(f"PAN,{angles[0]},TILT,{angles[1]}")
                    last_control = now
                else:
                    locked_target = None
                    arduino.command("STOP")
            elif sweep_active:
                angles = sweep_controller.update(now - last_sweep_step)
                last_sweep_step = now
                if angles and now - last_sweep_command >= cfg["sweep_command_interval"]:
                    arduino.command(f"PAN,{angles[0]},TILT,{angles[1]}")
                    last_sweep_command = now
            else:
                last_sweep_step = now
            for tid, name in rules.evaluate(tracks, now):
                event = Event(
                    "zone_intrusion",
                    "ALERTE",
                    f"{tid} entered {name}",
                    track_id=tid,
                    details={"zone": name},
                )
                world.publish(event)
                recorder.event(event)
                alert_dispatcher.emit(event)
                clip_buffer.trigger(tid)
                log.warning(event.message)
                arduino.command("BUZZER,1")
            for tid, line_name, direction, crossing_time in rules.new_crossings:
                event = Event(
                    "line_crossing",
                    "INFO",
                    f"{tid} crossed {line_name} ({direction})",
                    track_id=tid,
                    details={"line": line_name, "direction": direction, "time": crossing_time},
                )
                world.publish(event)
                recorder.event(event)
                alert_dispatcher.emit(event)
            telemetry = arduino.telemetry or {}
            heading = telemetry.get("heading_deg")
            camera_pan = telemetry.get("pan_deg", pan_tilt.pan)
            camera_tilt = telemetry.get("tilt_deg", pan_tilt.tilt)
            heading_offset = (
                cfg["camera_heading_offset_deg"]
                if heading is None
                else (heading - camera_pan + 90.0 + cfg["camera_heading_offset_deg"]) % 360.0
            )
            pose = {
                "pan_deg": camera_pan,
                "tilt_deg": camera_tilt,
                "heading_offset_deg": heading_offset,
                "elevation_offset_deg": cfg["camera_elevation_offset_deg"],
                "compass_heading_deg": heading,
                "sensor_status": arduino.sensor_status,
            }
            rendered = overlay.render(
                frame,
                tracks,
                [e.message for e in world.events[-3:]],
                fps,
                detector.latency_ms,
                zones,
                lines,
                pois=pois,
                status={
                    "node_ok": True,
                    "source_ok": True,
                    "arduino_status": arduino.status,
                    "arduino_sensor_status": arduino.sensor_status,
                    "process_memory_mb": process_memory_mb(),
                    "sweep": sweep_active,
                    "compass_heading_deg": heading,
                },
                camera_fov=(cfg["camera_fov_h"], cfg["camera_fov_v"]),
                camera_pose=pose,
            )
            clip_frame = rendered if cfg.get("recording_annotated", False) else frame
            completed_clip = clip_buffer.push(clip_frame)
            if completed_clip:
                ident, clip_frames = completed_clip
                recorder.clip(clip_frames, ident)
            latency_total += detector.latency_ms
            if publisher or node_publisher:
                ok, encoded = cv2.imencode(".jpg", frame)
                if ok:
                    payload = {
                        "ts": stamp,
                        "source_id": getattr(source, "source_id", "unknown"),
                        "jpeg": encoded.tobytes(),
                    }
                    if publisher:
                        publisher.send("frame", payload)
                    if node_publisher:
                        payload["tracks"] = [
                            {
                                "id": track.id,
                                "label": track.label,
                                "confidence": track.confidence,
                                "box": track.box,
                                "history": track.history,
                            }
                            for track in tracks
                        ]
                        payload["events"] = [
                            {"type": event.type, "level": event.level, "message": event.message}
                            for event in world.events[-5:]
                        ]
                        payload["locked"] = locked_target
                        payload["source_id"] = getattr(source, "source_id", "unknown")
                        payload["mode"] = overlay.mode
                        payload["zones"] = zones
                        payload["lines"] = lines
                        payload["pois"] = pois
                        payload["sweep_enabled"] = sweep_active
                        payload["camera_fov"] = [cfg["camera_fov_h"], cfg["camera_fov_v"]]
                        payload["camera_pose"] = pose
                        node_publisher.send("frame", payload)
            count += 1
            if hud:
                key = hud.show(rendered)
                if key in (ord("q"),):
                    break
            if args.realtime:
                time.sleep(max(0, 1 / cfg["fps"] - (time.monotonic() - now)))
        log.info("run stopped: frames=%d elapsed=%.1fs", count, time.monotonic() - start)
        if getattr(args, "benchmark", False):
            elapsed = max(0.001, time.monotonic() - start)
            print(
                f"frames={count} fps={count / elapsed:.2f} "
                f"mean_inference_ms={latency_total / max(1, count):.3f}"
            )
    finally:
        partial_clip = clip_buffer.finish()
        if partial_clip:
            ident, clip_frames = partial_clip
            recorder.clip(clip_frames, ident)
        source.close()
        alert_dispatcher.close()
        arduino.close()
        if publisher:
            publisher.close()
        if node_publisher:
            node_publisher.close()
        if command_server:
            command_server.close()
        if hud:
            cv2.destroyAllWindows()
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
