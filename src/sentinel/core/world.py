import math
from dataclasses import dataclass, field

from .tracker import Tracker


@dataclass(slots=True)
class Detection:
    x: float
    y: float
    width: float
    height: float
    confidence: float = 1.0
    label: str = "motion"

    @property
    def box(self):
        return (self.x, self.y, self.width, self.height)


@dataclass(slots=True)
class Track:
    id: str
    label: str
    confidence: float
    box: tuple
    kalman: object
    age: int = 1
    missed: int = 0
    history: list = field(default_factory=list)

    @property
    def speed(self):
        return math.hypot(self.kalman.vx, self.kalman.vy)


class World:
    def __init__(self):
        self.tracker = Tracker()
        self.tracks = []
        self.time = 0.0
        self._subscribers = {}
        self.events = []

    def step(self, dt):
        self.time += max(0, float(dt))
        return self.tracks

    def update_detections(self, detections):
        self.tracks = self.tracker.update(detections)
        return self.tracks

    def subscribe(self, event_type, cb):
        self._subscribers.setdefault(event_type, []).append(cb)

    def publish(self, event):
        self.events.append(event)
        for cb in self._subscribers.get(event.type, []) + self._subscribers.get("*", []):
            cb(event)
