"""Simple polygon entry and dwell-time rule engine."""

from datetime import UTC, datetime


class RuleEngine:
    def __init__(
        self,
        zones=None,
        dwell_seconds=1.0,
        cooldown=10.0,
        lines=None,
        class_thresholds=None,
    ):
        self.zones = zones or []
        self.dwell = dwell_seconds
        self.cooldown = cooldown
        self.entered = {}
        self.last_alert = {}
        self.lines = lines or []
        self.previous = {}
        self.crossing_counts = {line["name"]: {"positive": 0, "negative": 0} for line in self.lines}
        self.crossings = []
        self.new_crossings = []
        self.class_thresholds = class_thresholds or {}

    @staticmethod
    def _scheduled(zone, wall_time):
        days = zone.get("active_days")
        if days and wall_time.weekday() not in days:
            return False
        hours = zone.get("active_hours")
        if not hours:
            return True
        current = wall_time.hour * 60 + wall_time.minute
        start = int(hours[0][:2]) * 60 + int(hours[0][3:])
        end = int(hours[1][:2]) * 60 + int(hours[1][3:])
        return start <= current < end if start <= end else current >= start or current < end

    @staticmethod
    def contains(point, polygon):
        x, y = point
        inside = False
        for i, (xi, yi) in enumerate(polygon):
            xj, yj = polygon[i - 1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                inside = not inside
        return inside

    def evaluate(self, tracks, now, wall_time=None):
        alerts = []
        self.new_crossings = []
        wall_time = wall_time or datetime.now(UTC)
        active_ids = {track.id for track in tracks}
        self.previous = {key: value for key, value in self.previous.items() if key in active_ids}
        self.entered = {key: value for key, value in self.entered.items() if key[0] in active_ids}
        self.last_alert = {
            key: value for key, value in self.last_alert.items() if key[0] in active_ids
        }
        for t in tracks:
            if getattr(t, "missed", 0):
                self.entered = {key: value for key, value in self.entered.items() if key[0] != t.id}
                continue
            x, y = t.kalman.x, t.kalman.y
            current = (x, y)
            previous = self.previous.get(t.id)
            if previous is not None:
                for line in self.lines:
                    (x1, y1), (x2, y2) = line["start"], line["end"]
                    old_side = (x2 - x1) * (previous[1] - y1) - (y2 - y1) * (previous[0] - x1)
                    new_side = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
                    move_x, move_y = x - previous[0], y - previous[1]
                    line_x, line_y = x2 - x1, y2 - y1
                    denominator = move_x * line_y - move_y * line_x
                    if old_side * new_side < 0 and abs(denominator) > 1e-12:
                        offset_x, offset_y = x1 - previous[0], y1 - previous[1]
                        move_fraction = (offset_x * line_y - offset_y * line_x) / denominator
                        line_fraction = (offset_x * move_y - offset_y * move_x) / denominator
                        if not 0 <= move_fraction <= 1 or not 0 <= line_fraction <= 1:
                            continue
                        direction = "positive" if new_side > 0 else "negative"
                        self.crossing_counts[line["name"]][direction] += 1
                        crossing = (t.id, line["name"], direction, now)
                        self.crossings.append(crossing)
                        self.new_crossings.append(crossing)
            self.previous[t.id] = current
            for zone in self.zones:
                key = (t.id, zone["name"])
                inside = self.contains((x, y), zone["polygon"])
                required_confidence = max(
                    self.class_thresholds.get(getattr(t, "label", ""), 0.0),
                    zone.get("min_confidence", 0.0),
                )
                classes = zone.get("classes")
                eligible = (
                    inside
                    and getattr(t, "confidence", 1.0) >= required_confidence
                    and (not classes or getattr(t, "label", "") in classes)
                    and self._scheduled(zone, wall_time)
                )
                if eligible:
                    self.entered.setdefault(key, now)
                    dwell = zone.get("dwell_seconds", self.dwell)
                    cooldown = zone.get("cooldown_seconds", self.cooldown)
                    if (
                        now - self.entered[key] >= dwell
                        and now - self.last_alert.get(key, -1e9) >= cooldown
                    ):
                        alerts.append((t.id, zone["name"]))
                        self.last_alert[key] = now
                else:
                    self.entered.pop(key, None)
        return alerts
