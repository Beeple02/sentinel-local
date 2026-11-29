import json
from collections import deque
from dataclasses import asdict, is_dataclass
from datetime import UTC, datetime
from pathlib import Path


class EventClipBuffer:
    """Bounded pre-roll ring and fixed post-roll accumulator for event clips."""

    def __init__(self, pre_frames, post_frames):
        self.pre = deque(maxlen=max(0, int(pre_frames)))
        self.post_frames = max(0, int(post_frames))
        self.frames = []
        self.remaining = 0
        self.ident = None

    def trigger(self, ident):
        if self.ident is None:
            self.frames = list(self.pre)
            self.ident = ident
            self.remaining = self.post_frames
        else:
            self.remaining = max(self.remaining, self.post_frames)

    def push(self, frame):
        copy = frame.copy()
        self.pre.append(copy)
        if self.ident is None:
            return None
        self.frames.append(copy)
        if self.remaining:
            self.remaining -= 1
        if self.remaining == 0:
            return self._take()
        return None

    def finish(self):
        return self._take() if self.ident is not None else None

    def _take(self):
        result = (self.ident, self.frames)
        self.frames = []
        self.ident = None
        self.remaining = 0
        return result


class Recorder:
    def __init__(
        self,
        directory="data",
        enabled=True,
        fps=15,
        max_storage_mb=1024,
        max_log_mb=10,
        log_backups=3,
    ):
        self.directory = Path(directory)
        self.enabled = enabled
        self.fps = fps
        self.max_storage_bytes = int(max_storage_mb * 1024 * 1024)
        self.max_log_bytes = int(max_log_mb * 1024 * 1024)
        self.log_backups = max(0, int(log_backups))
        self.directory.mkdir(parents=True, exist_ok=True)
        self.log = self.directory / "events.jsonl"

    def _rotate_log(self):
        if not self.log.exists() or self.log.stat().st_size < self.max_log_bytes:
            return
        oldest = self.directory / f"events.jsonl.{self.log_backups}"
        oldest.unlink(missing_ok=True)
        for index in range(self.log_backups - 1, 0, -1):
            source = self.directory / f"events.jsonl.{index}"
            if source.exists():
                source.replace(self.directory / f"events.jsonl.{index + 1}")
        if self.log_backups:
            self.log.replace(self.directory / "events.jsonl.1")
        else:
            self.log.unlink()

    def _prune_clips(self):
        clips = sorted(
            (*self.directory.glob("event-*.avi"), *self.directory.glob("event-*.mp4")),
            key=lambda path: path.stat().st_mtime,
        )
        total = sum(path.stat().st_size for path in clips)
        while clips and total > self.max_storage_bytes:
            oldest = clips.pop(0)
            total -= oldest.stat().st_size
            oldest.unlink(missing_ok=True)

    def event(self, event):
        if self.enabled:
            self._rotate_log()
            payload = asdict(event) if is_dataclass(event) else event
            with self.log.open("a", encoding="utf8") as f:
                f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def detection(self, track, timestamp):
        if not self.enabled:
            return
        self.event(
            {
                "type": "detection",
                "level": "INFO",
                "track_id": track.id,
                "timestamp": datetime.fromtimestamp(timestamp, UTC).isoformat(),
                "message": f"detected {track.label}",
                "details": {
                    "class": track.label,
                    "confidence": track.confidence,
                    "box": track.box,
                },
            }
        )

    def clip(self, frames, ident):
        if not self.enabled or not frames:
            return None
        import cv2

        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        safe_ident = "".join(c for c in str(ident) if c.isalnum() or c in "-_")[:40]
        path = self.directory / f"event-{timestamp}-{safe_ident}.avi"
        h, w = frames[0].shape[:2]
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), self.fps, (w, h))
        for frame in frames:
            writer.write(frame)
        writer.release()
        self._prune_clips()
        return path
