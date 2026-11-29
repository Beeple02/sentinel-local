import math
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from sentinel.core.geo import estimate_distance, pixel_to_angles, relative_to_absolute

REFERENCE_HEIGHTS = {
    "person": 1.7,
    "car": 1.5,
    "truck": 2.8,
    "bus": 3.0,
    "motorcycle": 1.2,
    "bird": 0.3,
    "cat": 0.3,
    "dog": 0.6,
}


@dataclass(slots=True)
class TrackView:
    id: str
    label: str
    confidence: float
    box: tuple
    history: list = field(default_factory=list)


class HUD:
    def __init__(self, title="SENTINEL | LOCAL CONSOLE", on_command=None):
        self.title = title
        self.locked = None
        self.mode = "DAY"
        self.on_command = on_command
        self.tracks = []
        self._mouse_ready = False
        self.edit_mode = None
        self.draft = []
        self.pointer = (0, 0)
        self.poi_kind = "unknown"
        self.show_help = False
        self.sweep_enabled = False
        self._zones = []
        self._lines = []
        self._pois = []
        self._drag = None

    @staticmethod
    def _segment_distance(point, start, end):
        x, y = point
        x1, y1 = start
        x2, y2 = end
        dx, dy = x2 - x1, y2 - y1
        length_squared = dx * dx + dy * dy
        if length_squared == 0:
            return math.hypot(x - x1, y - y1)
        fraction = min(1.0, max(0.0, ((x - x1) * dx + (y - y1) * dy) / length_squared))
        return math.hypot(x - (x1 + fraction * dx), y - (y1 + fraction * dy))

    def _hit_overlay(self, x, y):
        candidates = []
        for index, zone in enumerate(self._zones):
            polygon = zone.get("polygon", [])
            if len(polygon) < 3:
                continue
            signed_distance = cv2.pointPolygonTest(
                np.asarray(polygon, dtype=np.float32), (float(x), float(y)), True
            )
            distance = max(0.0, -signed_distance)
            if distance <= 12:
                candidates.append((distance, "zone", index))
        for index, line in enumerate(self._lines):
            distance = self._segment_distance((x, y), line.get("start", ()), line.get("end", ()))
            if distance <= 12:
                candidates.append((distance, "line", index))
        for index, poi in enumerate(self._pois):
            position = poi.get("position", ())
            if len(position) == 2:
                distance = math.hypot(x - position[0], y - position[1])
                if distance <= 14:
                    candidates.append((distance, "poi", index))
        if not candidates:
            return None
        _distance, kind, index = min(candidates)
        return kind, index

    def _mouse(self, event, x, y, _flags, _param):
        self.pointer = (x, y)
        if event == cv2.EVENT_RBUTTONDOWN and self.edit_mode == "zone":
            self._finish_edit()
            return
        if event == cv2.EVENT_MOUSEMOVE and self._drag:
            origin_x, origin_y = self._drag["origin"]
            self._drag["dx"], self._drag["dy"] = x - origin_x, y - origin_y
            return
        if event == cv2.EVENT_LBUTTONUP and self._drag:
            drag = self._drag
            if (drag["dx"] or drag["dy"]) and self.on_command:
                self.on_command(
                    {
                        "type": "move_overlay",
                        "kind": drag["kind"],
                        "index": drag["index"],
                        "dx": drag["dx"],
                        "dy": drag["dy"],
                    }
                )
            self._drag = None
            self.edit_mode = None
            return
        if event != cv2.EVENT_LBUTTONDOWN:
            return
        if self.edit_mode in ("move", "delete"):
            selected = self._hit_overlay(x, y)
            if selected and self.on_command:
                kind, index = selected
                if self.edit_mode == "delete":
                    self.on_command({"type": "delete_overlay", "kind": kind, "index": index})
                    self.edit_mode = None
                else:
                    self._drag = {"kind": kind, "index": index, "origin": (x, y), "dx": 0, "dy": 0}
            return
        if self.edit_mode:
            self.draft.append([int(x), int(y)])
            if self.edit_mode == "poi" or self.edit_mode == "line" and len(self.draft) == 2:
                self._finish_edit()
            return
        for track in self.tracks:
            cx, cy, width, height = track.box
            if abs(x - cx) <= width / 2 and abs(y - cy) <= height / 2:
                self.locked = track.id
                if self.on_command:
                    self.on_command({"type": "lock_target", "target_id": track.id})
                return

    def _finish_edit(self):
        if self.edit_mode == "zone" and len(self.draft) >= 3 and self.on_command:
            self.on_command({"type": "add_zone", "polygon": self.draft})
        elif self.edit_mode == "line" and len(self.draft) == 2 and self.on_command:
            self.on_command({"type": "add_line", "start": self.draft[0], "end": self.draft[1]})
        elif self.edit_mode == "poi" and len(self.draft) == 1 and self.on_command:
            self.on_command({"type": "add_poi", "position": self.draft[0], "kind": self.poi_kind})
        self.edit_mode = None
        self.draft = []

    def render(
        self,
        frame,
        tracks,
        events=(),
        fps=0,
        latency=0,
        zones=(),
        lines=(),
        pois=(),
        status=None,
        camera_fov=(70.0, 43.0),
        camera_pose=None,
    ):
        image = frame.copy()
        self.tracks = tracks
        if self.mode == "NIGHT":
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            image = cv2.merge((gray * 0, gray, gray * 0))
        elif self.mode == "THERMAL":
            image = cv2.applyColorMap(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), cv2.COLORMAP_INFERNO)
        elif self.mode == "EDGES":
            edges = cv2.Canny(image, 60, 140)
            image = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        h, w = image.shape[:2]
        camera_pose = camera_pose or {}
        self._zones = zones
        self._lines = lines
        self._pois = pois
        zones = [
            dict(zone, polygon=[list(point) for point in zone.get("polygon", [])]) for zone in zones
        ]
        lines = [dict(line, start=list(line["start"]), end=list(line["end"])) for line in lines]
        pois = [dict(poi, position=list(poi["position"])) for poi in pois]
        if self._drag:
            dx, dy = self._drag["dx"], self._drag["dy"]
            kind, index = self._drag["kind"], self._drag["index"]
            if kind == "zone":
                zones[index]["polygon"] = [[x + dx, y + dy] for x, y in zones[index]["polygon"]]
            elif kind == "line":
                for endpoint in ("start", "end"):
                    x, y = lines[index][endpoint]
                    lines[index][endpoint] = [x + dx, y + dy]
            else:
                x, y = pois[index]["position"]
                pois[index]["position"] = [x + dx, y + dy]
        pan_deg = camera_pose.get("pan_deg", 90.0)
        tilt_deg = camera_pose.get("tilt_deg", 90.0)
        heading_offset = camera_pose.get("heading_offset_deg", 0.0)
        elevation_offset = camera_pose.get("elevation_offset_deg", 0.0)
        heading = (heading_offset + pan_deg - 90.0) % 360.0
        color = (70, 230, 170)
        for zone in zones:
            polygon = np.asarray(zone.get("polygon", []), dtype=np.int32)
            if len(polygon) >= 3:
                cv2.polylines(image, [polygon], True, (40, 150, 230), 1, cv2.LINE_AA)
                cv2.putText(
                    image,
                    zone.get("name", "ZONE"),
                    tuple(polygon[0]),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (40, 170, 230),
                    1,
                    cv2.LINE_AA,
                )
        for line in lines:
            start, end = line.get("start"), line.get("end")
            if start and end:
                cv2.line(image, tuple(map(int, start)), tuple(map(int, end)), (220, 160, 45), 1)
        for poi in pois:
            x, y = map(int, poi.get("position", (0, 0)))
            cv2.drawMarker(image, (x, y), (230, 190, 80), cv2.MARKER_DIAMOND, 12, 1)
            cv2.putText(
                image,
                poi.get("name", "POI"),
                (x + 8, y - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.38,
                (230, 190, 80),
                1,
                cv2.LINE_AA,
            )
        if self.edit_mode and self.draft:
            points = [tuple(point) for point in self.draft]
            if self.edit_mode == "line" and len(points) == 1:
                points.append(self.pointer)
            if len(points) > 1:
                cv2.polylines(image, [np.asarray(points, dtype=np.int32)], False, (255, 220, 70), 1)
            for point in points:
                cv2.circle(image, point, 3, (255, 220, 70), -1)
        alert = False
        for event in events:
            if isinstance(event, dict):
                alert |= event.get("level") == "ALERTE"
            else:
                alert |= "entered" in str(event).lower() or "intrusion" in str(event).lower()
        for t in tracks:
            x, y, bw, bh = map(int, t.box)
            x0, y0 = x - bw // 2, y - bh // 2
            c = (50, 80, 255) if t.id == self.locked else color
            arm = max(4, min(12, bw // 4, bh // 4))
            for px, py, sx, sy in (
                (x0, y0, 1, 1),
                (x0 + bw, y0, -1, 1),
                (x0, y0 + bh, 1, -1),
                (x0 + bw, y0 + bh, -1, -1),
            ):
                cv2.line(image, (px, py), (px + sx * arm, py), c, 1, cv2.LINE_AA)
                cv2.line(image, (px, py), (px, py + sy * arm), c, 1, cv2.LINE_AA)
            predicted = (
                (int(x + t.kalman.vx * 3), int(y + t.kalman.vy * 3))
                if hasattr(t, "kalman")
                else None
            )
            if predicted and (predicted[0] != x or predicted[1] != y):
                cv2.arrowedLine(image, (x, y), predicted, c, 1, cv2.LINE_AA, tipLength=0.25)
            cv2.putText(
                image,
                f"{t.id} {t.label} {t.confidence:.0%}",
                (x0, y0 - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                c,
                1,
                cv2.LINE_AA,
            )
            if t.label in REFERENCE_HEIGHTS and bh > 0:
                distance = estimate_distance(bh, h, REFERENCE_HEIGHTS[t.label], camera_fov[1])
                relative_azimuth, relative_elevation = pixel_to_angles(x, y, w, h, *camera_fov)
                azimuth, elevation = relative_to_absolute(
                    relative_azimuth,
                    relative_elevation,
                    pan_deg,
                    tilt_deg,
                    heading_offset,
                    elevation_offset,
                )
                cv2.putText(
                    image,
                    f"~{distance:.0f}m +/-30% AZ{azimuth:03.0f} EL{elevation:+.0f}",
                    (x0, y0 + bh + 14),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.38,
                    c,
                    1,
                    cv2.LINE_AA,
                )
            pts = [(int(a), int(b)) for a, b in t.history]
            if len(pts) > 1:
                cv2.polylines(image, [np.asarray(pts)], False, c, 1)
        cv2.line(image, (w // 2 - 12, h // 2), (w // 2 + 12, h // 2), (80, 180, 180), 1)
        cv2.line(image, (w // 2, h // 2 - 12), (w // 2, h // 2 + 12), (80, 180, 180), 1)
        self._draw_heading(image, w, heading)
        self._draw_radar(image, tracks, camera_fov, camera_pose)
        if alert:
            alert_left = max(12, w - 222)
            cv2.rectangle(image, (alert_left, 52), (alert_left + 210, 74), (30, 30, 220), -1)
            cv2.putText(
                image,
                "INTRUSION ALERT",
                (alert_left + 20, 68),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
        cv2.putText(
            image,
            f"SENTINEL  |  {self.mode}  |  {fps:.1f} FPS  |  infer {latency:.1f} ms",
            (14, 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (100, 220, 190),
            1,
        )
        if self.edit_mode:
            hint = {
                "zone": "DRAW ZONE: click vertices, right-click to finish",
                "line": "DRAW LINE: click start and end",
                "poi": f"PLACE {self.poi_kind.upper()}: click location; O cycles type",
                "move": "MOVE: drag an overlay to reposition",
                "delete": "DELETE: click an overlay to remove it",
            }[self.edit_mode]
            cv2.putText(
                image,
                hint,
                (14, 38),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (255, 220, 70),
                1,
                cv2.LINE_AA,
            )
        if self.show_help:
            help_lines = (
                "H HELP | Click target: lock",
                "Esc unlock/cancel | X stop | S sweep | Q quit",
                "1-4 vision | Z zone | L line | P POI",
                "Zone: clicks + right-click ends | Line: two clicks",
                "POI: O cycles objective / hazard / rally / unknown",
                "M move/drag overlay | D delete overlay",
            )
            help_left = max(12, w - 430)
            cv2.rectangle(image, (help_left, 56), (w - 12, 171), (8, 18, 20), -1)
            for index, line in enumerate(help_lines):
                cv2.putText(
                    image,
                    line,
                    (help_left + 8, 76 + index * 17),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (100, 230, 190),
                    1,
                    cv2.LINE_AA,
                )
        if status:
            node = "NODE:ONLINE" if status.get("node_ok") else "NODE:LOST"
            source_ok = status.get("source_ok")
            source = "SRC:--" if source_ok is None else "SRC:ONLINE" if source_ok else "SRC:LOST"
            arduino_status = status.get("arduino_status")
            arduino = {
                "SIMULATOR": "ARD:SIM",
                "CONNECTED": "ARD:LINK",
                "RECONNECTING": "ARD:WAIT",
            }.get(arduino_status, "ARD:--")
            sweep = " SWEEP" if status.get("sweep") else ""
            color = (
                (80, 220, 150)
                if source_ok is not False and arduino_status != "RECONNECTING"
                else (40, 60, 255)
            )
            cv2.putText(
                image,
                f"{node} {source} {arduino}{sweep}",
                (max(14, w - 250), 18),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                color,
                1,
                cv2.LINE_AA,
            )
            memory_mb = status.get("process_memory_mb")
            if isinstance(memory_mb, (int, float)) and math.isfinite(memory_mb) and memory_mb > 0:
                sensor = status.get("arduino_sensor_status", "--")
                heading = status.get("compass_heading_deg")
                heading_text = (
                    f"HDG:{heading:03.0f}" if isinstance(heading, (int, float)) else "HDG:--"
                )
                cv2.putText(
                    image,
                    f"RSS:{memory_mb:.0f}M SEN:{sensor} {heading_text}",
                    (max(14, w - 320), 36),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.32,
                    color,
                    1,
                    cv2.LINE_AA,
                )
        if events:
            last_event = events[-1]
            if isinstance(last_event, dict):
                last_event = last_event.get("message", last_event)
            cv2.putText(
                image,
                str(last_event)[:70],
                (14, h - 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (40, 70, 255),
                1,
            )
        return image

    @staticmethod
    def _draw_heading(image, width, heading=0.0):
        center = width // 2
        fov = 70.0
        cv2.line(image, (center - 130, 30), (center + 130, 30), (50, 110, 100), 1)
        for angle in range(-30, 31, 5):
            x = int(center + angle / fov * width)
            if not 0 <= x < width:
                continue
            tick = 7 if angle % 10 == 0 else 4
            cv2.line(image, (x, 30), (x, 30 + tick), (70, 170, 140), 1)
            if angle % 10 == 0:
                cv2.putText(
                    image,
                    f"{(heading + angle) % 360:03.0f}",
                    (x - 10, 48),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.3,
                    (80, 160, 140),
                    1,
                )

    @staticmethod
    def _draw_radar(image, tracks, camera_fov=(70.0, 43.0), camera_pose=None):
        h, w = image.shape[:2]
        camera_pose = camera_pose or {}
        radius = max(24, min(44, h // 7))
        cx, cy = w - radius - 12, h - radius - 12
        for scale in (1.0, 0.66, 0.33):
            r = int(radius * scale)
            cv2.circle(image, (cx, cy), r, (45, 95, 80), 1)
        cv2.line(image, (cx - radius, cy), (cx + radius, cy), (45, 95, 80), 1)
        cv2.line(image, (cx, cy - radius), (cx, cy + radius), (45, 95, 80), 1)
        sweep = time.monotonic() % 4 / 4 * math.tau
        endpoint = (int(cx + math.sin(sweep) * radius), int(cy - math.cos(sweep) * radius))
        cv2.line(image, (cx, cy), endpoint, (60, 170, 120), 1)
        for track in tracks:
            x, y, _bw, bh = track.box
            azimuth, elevation = pixel_to_angles(x, y, w, h, *camera_fov)
            azimuth, _ = relative_to_absolute(
                azimuth,
                elevation,
                camera_pose.get("pan_deg", 90.0),
                camera_pose.get("tilt_deg", 90.0),
                camera_pose.get("heading_offset_deg", 0.0),
                camera_pose.get("elevation_offset_deg", 0.0),
            )
            reference = REFERENCE_HEIGHTS.get(track.label, 1.7)
            meters = estimate_distance(max(1, bh), h, reference, camera_fov[1])
            radial = radius * min(1.0, max(0.12, meters / 80.0))
            px = int(cx + math.sin(math.radians(azimuth)) * radial)
            py = int(cy - math.cos(math.radians(azimuth)) * radial)
            cv2.circle(image, (px, py), 2, (70, 235, 170), -1)
        cv2.putText(
            image,
            "RADAR / 80m",
            (cx - radius, cy - radius - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            (80, 170, 145),
            1,
        )

    def show(self, frame):
        if not self._mouse_ready:
            cv2.namedWindow(self.title)
            cv2.setMouseCallback(self.title, self._mouse)
            self._mouse_ready = True
        cv2.imshow(self.title, frame)
        key = cv2.waitKey(1) & 0xFF
        if key == 27:
            if self.edit_mode:
                self.edit_mode = None
                self.draft = []
                self._drag = None
            else:
                self.locked = None
                if self.on_command:
                    self.on_command({"type": "unlock_target"})
        elif key == ord("z"):
            self.edit_mode, self.draft = "zone", []
        elif key == ord("l"):
            self.edit_mode, self.draft = "line", []
        elif key == ord("p"):
            self.edit_mode, self.draft = "poi", []
        elif key == ord("m"):
            self.edit_mode, self.draft = "move", []
        elif key == ord("d"):
            self.edit_mode, self.draft = "delete", []
        elif key == ord("o") and self.edit_mode == "poi":
            kinds = ("unknown", "objective", "hazard", "rally")
            self.poi_kind = kinds[(kinds.index(self.poi_kind) + 1) % len(kinds)]
        elif key == ord("h"):
            self.show_help = not self.show_help
        elif key == ord("s"):
            self.sweep_enabled = not self.sweep_enabled
            if self.on_command:
                self.on_command({"type": "set_sweep", "enabled": self.sweep_enabled})
        elif key in (8, 127) and self.edit_mode and self.draft:
            self.draft.pop()
        elif key in (ord("1"), ord("2"), ord("3")):
            self.mode = {ord("1"): "DAY", ord("2"): "NIGHT", ord("3"): "THERMAL"}[key]
            if self.on_command:
                self.on_command({"type": "set_mode", "mode": self.mode})
        elif key == ord("4"):
            self.mode = "EDGES"
            if self.on_command:
                self.on_command({"type": "set_mode", "mode": self.mode})
        elif key == ord("x"):
            self.locked = None
            if self.on_command:
                self.on_command({"type": "emergency_stop"})
        return key
