"""
Hybrid detector: fast motion detection plus periodic YOLO verification.

Throughput depends on the host, model, input size, and YOLO check interval.
"""

import logging
import time
from pathlib import Path

from sentinel.core.world import Detection

log = logging.getLogger(__name__)


def _resolve_model_path(model_path: str) -> str:
    """Resolve a relative model path against the repository root when possible."""
    path = Path(model_path)
    if path.is_absolute() or path.exists():
        return str(path)
    repo_root = Path(__file__).resolve().parents[4]
    candidate = repo_root / path
    return str(candidate) if candidate.exists() else str(path)


class HybridDetector:
    """
    Smart detector that uses:
    1. Motion detection (fast) to detect any movement
    2. YOLO verification (accurate) only when motion detected
    3. A lightweight track cache to retain verified boxes between YOLO checks

    The cache intentionally stays separate from ``sentinel.core.tracker.Tracker``:
    it returns ``Detection`` objects (not ``Track`` objects), uses a 100 px center
    distance gate, and has no Kalman prediction. The core tracker remains the
    authoritative identity tracker for the pipeline.
    """

    def __init__(
        self,
        min_area: int = 300,
        yolo_confidence: float = 0.4,
        yolo_check_interval: int = 3,  # Check every 3 frames when motion detected
        track_timeout: int = 10,  # Keep tracking for 10 frames after last verification
        model_path: str = "yolov8n.pt",
        input_size: int = 320,
        device: str = "cpu",
        nms_threshold: float = 0.45,
        classes: list[int] | None = None,
    ):
        self.min_area = min_area
        self.yolo_confidence = yolo_confidence
        self.yolo_check_interval = yolo_check_interval
        self.track_timeout = track_timeout
        self.model_path = model_path
        self.input_size = input_size
        self.device = device
        self.nms_threshold = nms_threshold
        self.classes = list(classes) if classes is not None else [0]

        # Motion detector state
        self.bg = None
        self.frames_seen = 0
        self.warmup_frames = 3
        self.latency_ms = 0

        # YOLO detector (lazy-loaded)
        self.yolo_detector = None
        self.yolo_available = False

        # Tracking state
        self.tracks = {}  # track_id -> (detection, last_seen_frame, timeout_counter)
        self.next_track_id = 0
        self.frame_count = 0

    def _init_yolo(self):
        """Lazy initialization of YOLO detector."""
        if self.yolo_detector is None:
            try:
                # Try to import YOLO detector
                from .yolov8_light import YOLOv8LightDetector

                model_path = _resolve_model_path(self.model_path)
                self.yolo_detector = YOLOv8LightDetector(
                    model_path=model_path,
                    confidence=self.yolo_confidence,
                    nms_threshold=self.nms_threshold,
                    input_size=self.input_size,
                    device=self.device,
                    classes=self.classes,
                )
                self.yolo_available = True
                log.info("Hybrid detector: %s loaded for verification", model_path)
            except Exception as e:  # noqa: BLE001 - optional backend must not stop motion mode
                log.warning("Hybrid detector: YOLO unavailable (%s), using motion only", e)
                self.yolo_available = False

    def _motion_detect(self, gray_frame) -> list[tuple[int, int, int, int]]:
        """Detect motion regions using background subtraction."""
        import cv2

        if self.bg is None:
            self.bg = cv2.createBackgroundSubtractorMOG2(
                history=120, varThreshold=28, detectShadows=False
            )

        mask = self.bg.apply(gray_frame)

        if self.frames_seen <= self.warmup_frames:
            return []

        mask = cv2.medianBlur(mask, 5)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        motion_regions = []
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if w * h >= self.min_area:
                motion_regions.append((x, y, w, h))

        return motion_regions

    def _verify_with_yolo(self, frame, motion_regions) -> list[Detection]:
        """Verify motion regions with YOLO to identify people."""
        if not self.yolo_available or not motion_regions:
            return []

        try:
            # Run YOLO on the entire frame
            yolo_detections = self.yolo_detector.detect(frame)

            # Filter to only keep person detections that overlap with motion regions
            verified_detections = []
            for det in yolo_detections:
                if det.label != "person":
                    continue

                # Check if YOLO detection overlaps with any motion region
                for mx, my, mw, mh in motion_regions:
                    # Calculate overlap
                    overlap_x = max(
                        0, min(det.x + det.width / 2, mx + mw) - max(det.x - det.width / 2, mx)
                    )
                    overlap_y = max(
                        0, min(det.y + det.height / 2, my + mh) - max(det.y - det.height / 2, my)
                    )
                    overlap_area = overlap_x * overlap_y

                    if overlap_area > 0:
                        # This is a verified person detection
                        verified_detections.append(det)
                        break

            return verified_detections
        except Exception as e:  # noqa: BLE001 - optional backend falls back to motion
            log.warning("YOLO verification failed: %s", e)
            return []

    def _update_tracks(self, detections: list[Detection]) -> list[Detection]:
        """Update tracking of detected people."""
        current_time = self.frame_count

        # Mark all existing tracks as not seen this frame
        for track_id in list(self.tracks.keys()):
            detection, last_seen, timeout = self.tracks[track_id]
            self.tracks[track_id] = (detection, last_seen, timeout - 1)

        # Associate new detections with existing tracks or create new ones
        for det in detections:
            best_track_id = None
            best_distance = float("inf")

            for track_id, (track_det, last_seen, timeout) in self.tracks.items():
                if timeout <= 0:
                    continue

                # Simple distance-based association
                distance = ((det.x - track_det.x) ** 2 + (det.y - track_det.y) ** 2) ** 0.5
                if distance < 100 and distance < best_distance:  # 100 pixel max distance
                    best_distance = distance
                    best_track_id = track_id

            if best_track_id is not None:
                # Update existing track
                self.tracks[best_track_id] = (det, current_time, self.track_timeout)
            else:
                # Create new track
                self.tracks[self.next_track_id] = (det, current_time, self.track_timeout)
                self.next_track_id += 1

        # Remove expired tracks
        expired_ids = [tid for tid, (_, _, timeout) in self.tracks.items() if timeout <= 0]
        for tid in expired_ids:
            del self.tracks[tid]

        # Return all active track detections
        active_detections = []
        for track_id, (det, last_seen, timeout) in self.tracks.items():
            if timeout > 0:
                # Optional: update position with simple smoothing
                active_detections.append(det)

        return active_detections

    def _motion_update_tracks(self, motion_regions) -> list[Detection]:
        """Update existing tracks with motion information when no YOLO check."""
        if not motion_regions:
            return []

        current_time = self.frame_count
        updated_tracks = {}
        active_detections = []

        # For each existing track, try to find overlapping motion
        for track_id, (track_det, last_seen, timeout) in self.tracks.items():
            if timeout <= 0:
                continue

            best_motion = None
            best_overlap = 0

            for mx, my, mw, mh in motion_regions:
                # Calculate overlap between track and motion region
                track_left = track_det.x - track_det.width / 2
                track_right = track_det.x + track_det.width / 2
                track_top = track_det.y - track_det.height / 2
                track_bottom = track_det.y + track_det.height / 2

                motion_left = mx
                motion_right = mx + mw
                motion_top = my
                motion_bottom = my + mh

                overlap_x = max(0, min(track_right, motion_right) - max(track_left, motion_left))
                overlap_y = max(0, min(track_bottom, motion_bottom) - max(track_top, motion_top))
                overlap_area = overlap_x * overlap_y

                if overlap_area > best_overlap:
                    best_overlap = overlap_area
                    # Create new detection centered on motion region (optional: blend with track position)
                    best_motion = Detection(
                        mx + mw / 2,
                        my + mh / 2,
                        max(30, min(mw, track_det.width * 1.2)),  # Width with limits
                        max(30, min(mh, track_det.height * 1.2)),  # Height with limits
                        0.7,  # Confidence for motion-tracked detections
                        "person",  # Keep as person since track was originally person
                    )

            if best_motion:
                # Update track with motion-refined position
                updated_tracks[track_id] = (best_motion, current_time, timeout)
                active_detections.append(best_motion)
            else:
                # Track still active but no motion evidence
                updated_tracks[track_id] = (track_det, last_seen, timeout)
                active_detections.append(track_det)

        # Apply updates
        self.tracks.update(updated_tracks)

        return active_detections

    def detect(self, frame) -> list[Detection]:
        """Main detection method combining motion + YOLO + tracking."""
        import cv2

        start_time = time.perf_counter()
        self.frame_count += 1
        self.frames_seen += 1

        # Initialize YOLO on first detection (lazy loading)
        self._init_yolo()

        # Convert to grayscale for motion detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Step 1: Motion detection (always fast)
        motion_regions = self._motion_detect(gray)

        # Step 2: Decide if we need YOLO verification
        need_yolo_check = (
            self.yolo_available
            and motion_regions
            and (self.frame_count % self.yolo_check_interval == 0)
            and self.track_timeout > 0  # Only if we have active tracks or need new ones
        )

        if need_yolo_check:
            # Step 3: YOLO verification (occasional, expensive)
            yolo_detections = self._verify_with_yolo(frame, motion_regions)

            if yolo_detections:
                # Step 4: Update tracking with verified detections
                final_detections = self._update_tracks(yolo_detections)
            else:
                # No YOLO detections, return empty or motion-based
                final_detections = []
        else:
            # No YOLO check this frame, update existing tracks with motion info
            if self.tracks:
                # Try to update existing tracks with motion information
                track_updates = self._motion_update_tracks(motion_regions)
                if track_updates:
                    final_detections = track_updates
                else:
                    # No tracks could be updated with motion
                    final_detections = []
                    for det, last_seen, timeout in self.tracks.values():
                        if timeout > 0:
                            final_detections.append(det)
            else:
                # No existing tracks
                final_detections = []

            # If we have motion but no person tracks, create basic motion detections
            if motion_regions and not any(d.label == "person" for d in final_detections):
                for x, y, w, h in motion_regions:
                    final_detections.append(Detection(x + w / 2, y + h / 2, w, h, 0.3, "motion"))

        self.latency_ms = (time.perf_counter() - start_time) * 1000
        return final_detections
