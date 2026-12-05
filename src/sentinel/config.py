import copy
import ipaddress
import json
import math
import tomllib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

DEFAULT = {
    "source": "synthetic",
    "width": 640,
    "height": 360,
    "fps": 15,
    "recording": True,
    "recording_annotated": False,
    "pois": [],
    "alert_webhook_url": "",
    "alert_command": [],
    "alert_levels": ["ATTENTION", "ALERTE"],
    "alert_event_types": [],
    "data_dir": "data",
    "headless": False,
    "endpoint": "tcp://127.0.0.1:5556",
    "console_endpoint": "tcp://127.0.0.1:5557",
    "command_endpoint": "tcp://127.0.0.1:5558",
    "min_area": 500,
    "detector": "motion",
    "model_path": "models/yolo.onnx",
    "hybrid_model_path": "yolov8n.pt",
    "openvino_device": "AUTO",
    "yolo_device": "cpu",
    "yolo_confidence": 0.35,
    "yolo_nms_threshold": 0.45,
    "yolo_input_size": 640,
    "yolo_classes": [0, 2, 3, 5, 7, 14, 15, 16],
    "onnx_fallback_to_motion": False,
    "dwell_seconds": 0.5,
    "cooldown_seconds": 5,
    "max_storage_mb": 1024,
    "max_log_mb": 10,
    "log_backups": 3,
    "preroll_seconds": 3,
    "postroll_seconds": 2,
    "pan_tilt_limits": [10, 170],
    "pan_tilt_max_rate": 35,
    "pan_tilt_kp": 0.35,
    "pan_tilt_ki": 0.015,
    "pan_tilt_kd": 0.02,
    "sweep_enabled": False,
    "sweep_rate": 5.0,
    "sweep_command_interval": 0.5,
    "camera_fov_h": 70.0,
    "camera_fov_v": 43.0,
    "camera_heading_offset_deg": 0.0,
    "camera_elevation_offset_deg": 0.0,
}


def _is_loopback(endpoint):
    try:
        host = urlsplit(endpoint).hostname
    except (TypeError, ValueError):
        return False
    return host in ("127.0.0.1", "::1", "localhost") or (
        host is not None and host.startswith("127.")
    )


def _is_local_webhook(url):
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        if (
            parsed.scheme not in ("http", "https")
            or not host
            or parsed.username is not None
            or parsed.password is not None
        ):
            return False
        try:
            address = ipaddress.ip_address(host)
            return address.is_private or address.is_loopback or address.is_link_local
        except ValueError:
            return host.lower() == "localhost" or host.lower().endswith((".local", ".lan"))
    except (TypeError, ValueError):
        return False


def validate(config):
    if config["width"] < 64 or config["height"] < 64 or config["fps"] <= 0:
        raise ValueError("width/height must be >=64 and fps must be positive")
    if (
        config["min_area"] <= 0
        or config["dwell_seconds"] < 0
        or config["cooldown_seconds"] < 0
        or config["max_storage_mb"] <= 0
        or config["max_log_mb"] <= 0
        or config["log_backups"] < 0
        or config["preroll_seconds"] < 0
        or config["postroll_seconds"] < 0
    ):
        raise ValueError(
            "area/storage/log limits must be positive; dwell/cooldown/backups cannot be negative"
        )
    if config["detector"] not in ("motion", "onnx", "openvino", "light", "hybrid", "null"):
        raise ValueError(
            "detector must be 'motion', 'onnx', 'openvino', 'light', 'hybrid' or 'null'"
        )
    if not isinstance(config.get("openvino_device"), str) or not config["openvino_device"]:
        raise ValueError("openvino_device must be a non-empty string")
    if not isinstance(config.get("yolo_device"), str) or not config["yolo_device"]:
        raise ValueError("yolo_device must be a non-empty string")
    if not isinstance(config.get("hybrid_model_path"), str) or not config["hybrid_model_path"]:
        raise ValueError("hybrid_model_path must be a non-empty string")
    if not isinstance(config.get("onnx_fallback_to_motion", False), bool):
        # Configuration errors are intentionally reported as ValueError.
        raise ValueError("onnx_fallback_to_motion must be a boolean")  # noqa: TRY004
    for key in (
        "camera_fov_h",
        "camera_fov_v",
        "camera_heading_offset_deg",
        "camera_elevation_offset_deg",
    ):
        if not isinstance(config[key], (int, float)) or not math.isfinite(config[key]):
            raise ValueError(f"{key} must be a finite number")
    if not 1 < config["camera_fov_h"] < 179 or not 1 < config["camera_fov_v"] < 179:
        raise ValueError("camera FOV values must be between 1 and 179 degrees")
    webhook = config.get("alert_webhook_url", "")
    if webhook and not _is_local_webhook(webhook):
        raise ValueError("alert_webhook_url must use HTTP(S) and target a private/local host")
    if not isinstance(config.get("alert_command"), list) or any(
        not isinstance(arg, str) or not arg for arg in config.get("alert_command", [])
    ):
        raise ValueError("alert_command must be a list of non-empty argument strings")
    alert_levels = config.get("alert_levels", [])
    if not isinstance(alert_levels, list) or any(
        level not in ("INFO", "ATTENTION", "ALERTE") for level in alert_levels
    ):
        raise ValueError("alert_levels may contain INFO, ATTENTION, or ALERTE")
    alert_event_types = config.get("alert_event_types", [])
    if not isinstance(alert_event_types, list) or any(
        not isinstance(kind, str) or not kind for kind in alert_event_types
    ):
        raise ValueError("alert_event_types must contain non-empty strings")
    if (
        not 0 < config["yolo_confidence"] < 1
        or not 0 < config["yolo_nms_threshold"] < 1
        or config["yolo_input_size"] < 64
        or any(not isinstance(item, int) or item < 0 for item in config["yolo_classes"])
    ):
        raise ValueError(
            "YOLO thresholds must be in (0,1), input size >=64, and class IDs nonnegative"
        )
    if (
        len(config["pan_tilt_limits"]) != 2
        or config["pan_tilt_limits"][0] < 0
        or config["pan_tilt_limits"][1] > 180
        or config["pan_tilt_limits"][0] >= config["pan_tilt_limits"][1]
        or config["pan_tilt_max_rate"] <= 0
    ):
        raise ValueError(
            "pan/tilt limits must be ordered within 0..180 and max rate must be positive"
        )
    if (
        not isinstance(config["sweep_enabled"], bool)
        or not isinstance(config["sweep_rate"], (int, float))
        or not math.isfinite(config["sweep_rate"])
        or not isinstance(config["sweep_command_interval"], (int, float))
        or not math.isfinite(config["sweep_command_interval"])
        or config["sweep_rate"] <= 0
        or config["sweep_command_interval"] <= 0
    ):
        raise ValueError("sweep_enabled must be boolean and sweep rate/interval must be positive")
    for label, threshold in config.get("class_thresholds", {}).items():
        if not isinstance(label, str) or not 0 <= threshold <= 1:
            raise ValueError("class_thresholds must map class names to values between 0 and 1")
    for index, zone in enumerate(config.get("zones", [])):
        if (
            not zone.get("name")
            or not isinstance(zone.get("polygon"), list)
            or len(zone["polygon"]) < 3
        ):
            raise ValueError(
                f"zones[{index}] requires a name and polygon with at least three points"
            )
        if any(
            not isinstance(point, list)
            or len(point) != 2
            or any(
                not isinstance(value, (int, float)) or not math.isfinite(value) for value in point
            )
            for point in zone["polygon"]
        ):
            raise ValueError(f"zones[{index}].polygon points must be finite [x, y] pairs")
        if not 0 <= zone.get("min_confidence", 0) <= 1:
            raise ValueError(f"zones[{index}].min_confidence must be between 0 and 1")
        if zone.get("dwell_seconds", 0) < 0 or zone.get("cooldown_seconds", 0) < 0:
            raise ValueError(f"zones[{index}] dwell and cooldown cannot be negative")
        if zone.get("active_days") and any(day not in range(7) for day in zone["active_days"]):
            raise ValueError(f"zones[{index}].active_days must contain weekdays 0 through 6")
        if "active_hours" in zone:
            hours = zone["active_hours"]
            try:
                valid = len(hours) == 2 and all(
                    len(value.split(":")) == 2
                    and 0 <= int(value.split(":")[0]) < 24
                    and 0 <= int(value.split(":")[1]) < 60
                    for value in hours
                )
            except (AttributeError, TypeError, ValueError):
                valid = False
            if not valid:
                raise ValueError(f"zones[{index}].active_hours must contain two UTC HH:MM values")
    for index, line in enumerate(config.get("lines", [])):
        if not line.get("name") or any(
            not isinstance(line.get(key), list)
            or len(line[key]) != 2
            or any(
                not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in line[key]
            )
            for key in ("start", "end")
        ):
            raise ValueError(f"lines[{index}] requires name, start=[x,y], and end=[x,y]")
        if line["start"] == line["end"]:
            raise ValueError(f"lines[{index}] endpoints must differ")
    for index, poi in enumerate(config.get("pois", [])):
        position = poi.get("position")
        if (
            not poi.get("name")
            or not isinstance(position, list)
            or len(position) != 2
            or any(
                not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in position
            )
        ):
            raise ValueError(f"pois[{index}] requires name and finite position=[x,y]")
        if poi.get("kind", "unknown") not in ("objective", "hazard", "rally", "unknown"):
            raise ValueError(f"pois[{index}].kind must be objective, hazard, rally, or unknown")
    key_path = config.get("auth_key_file")
    auth_key = None
    if key_path:
        try:
            auth_key = Path(key_path).read_bytes()
        except OSError as exc:
            raise ValueError(f"cannot read auth_key_file {key_path!r}: {exc}") from exc
        if len(auth_key) < 32:
            raise ValueError("auth_key_file must contain at least 32 random bytes")
    for name in ("endpoint", "console_endpoint", "command_endpoint"):
        endpoint = config[name]
        if not isinstance(endpoint, str) or not endpoint.startswith("tcp://"):
            raise ValueError(f"{name} must be a tcp:// endpoint")
        if not _is_loopback(endpoint) and auth_key is None:
            raise ValueError(f"{name} is non-loopback; configure auth_key_file (32+ random bytes)")
    config["_auth_key"] = auth_key
    return config


def load(path=None):
    config = copy.deepcopy(DEFAULT)
    if path:
        with Path(path).open("rb") as f:
            config.update(tomllib.load(f))
    overlay_path = _overlay_path(path)
    if overlay_path.exists():
        with overlay_path.open("rb") as f:
            overlays = tomllib.load(f)
        config.update(overlays)
    calibration_path = _calibration_path(path)
    if calibration_path.exists():
        with calibration_path.open("rb") as f:
            config.update(tomllib.load(f))
    return validate(config)


def _overlay_path(path):
    return Path(path).with_suffix(".overlays.toml") if path else Path("sentinel.overlays.toml")


def _calibration_path(path):
    return Path(path).with_suffix(".camera.toml") if path else Path("sentinel.camera.toml")


def _toml_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("overlay values must be finite")
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    raise ValueError(f"unsupported TOML overlay value: {type(value).__name__}")


def save_overlays(path, zones, lines, pois):
    """Atomically write HUD-created zones, lines, and POIs to a TOML sidecar."""
    overlay_path = _overlay_path(path)
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    sections = []
    for name, items in (("zones", zones), ("lines", lines), ("pois", pois)):
        for item in items:
            fields = [f"{key} = {_toml_value(value)}" for key, value in item.items()]
            sections.append(f"[[{name}]]\n" + "\n".join(fields))
    content = "\n\n".join(sections) + ("\n" if sections else "")
    with NamedTemporaryFile(
        "w", encoding="utf8", dir=overlay_path.parent, delete=False, suffix=".tmp"
    ) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    temporary_path.replace(overlay_path)
    return overlay_path


def save_camera_calibration(path, calibration):
    """Atomically persist camera FOV and the measurement used to derive it."""
    calibration_path = _calibration_path(path)
    calibration_path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        "\n".join(f"{key} = {_toml_value(value)}" for key, value in calibration.items()) + "\n"
    )
    with NamedTemporaryFile(
        "w", encoding="utf8", dir=calibration_path.parent, delete=False, suffix=".tmp"
    ) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    temporary_path.replace(calibration_path)
    return calibration_path
