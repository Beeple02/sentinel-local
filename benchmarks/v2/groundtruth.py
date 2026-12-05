"""Ground-truth loading for the Ostrich v2 and v3 annotations.

The v2 files contain boxes only.  The v3 files are expected to add ``class`` and
``track_id`` fields, but their final schema is owned by the dataset author, so the
loader is deliberately tolerant about the usual spellings.

A frame that is *absent* from ``frames`` is unannotated and is excluded from all
metrics.  A frame that is *present with an empty list* is an annotated empty frame
and is eligible for false positives.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

COCO_NAMES = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    4: "airplane",
    5: "bus",
    6: "train",
    7: "truck",
    14: "bird",
    15: "cat",
    16: "dog",
}

LABEL_ALIASES = {
    "human": "person",
    "people": "person",
    "pedestrian": "person",
    "automobile": "car",
    "vehicle": "car",
    "motorbike": "motorcycle",
    "bike": "bicycle",
}


def normalize_label(value) -> str | None:
    """Return a stable lowercase label, mapping integer COCO ids when possible."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return COCO_NAMES.get(value, str(value))
    text = str(value).strip().lower()
    if not text:
        return None
    if text.isdigit():
        return COCO_NAMES.get(int(text), text)
    return LABEL_ALIASES.get(text, text)


@dataclass(frozen=True)
class GtBox:
    x: float
    y: float
    width: float
    height: float
    label: str | None = None
    track_id: str | None = None
    confidence: float = 1.0

    @property
    def box(self):
        return (self.x, self.y, self.width, self.height)


@dataclass
class GroundTruth:
    path: Path
    width: float | None
    height: float | None
    fps: float | None
    total_frames: int | None
    frames: dict[int, list[GtBox]]
    has_track_ids: bool
    has_classes: bool
    schema: str

    @property
    def box_count(self) -> int:
        return sum(len(boxes) for boxes in self.frames.values())

    def boxes_for(self, frame_index: int, out_width: int, out_height: int):
        """Return scaled GT boxes, or None when the frame is unannotated."""
        boxes = self.frames.get(int(frame_index))
        if boxes is None:
            return None
        if not self.width or not self.height:
            return list(boxes)
        sx = out_width / float(self.width)
        sy = out_height / float(self.height)
        result = []
        for item in boxes:
            x = max(0.0, min(float(out_width), item.x * sx))
            y = max(0.0, min(float(out_height), item.y * sy))
            right = max(0.0, min(float(out_width), (item.x + item.width) * sx))
            bottom = max(0.0, min(float(out_height), (item.y + item.height) * sy))
            width = right - x
            height = bottom - y
            if width <= 0 or height <= 0:
                continue
            result.append(GtBox(x, y, width, height, item.label, item.track_id, item.confidence))
        return result


def _frame_index(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    digits = "".join(character for character in str(value) if character.isdigit())
    return int(digits) if digits else None


def _first(mapping: dict, names: Iterable[str], default=None):
    for name in names:
        if name in mapping and mapping[name] is not None:
            return mapping[name]
    return default


def _parse_box(item) -> GtBox | None:
    if isinstance(item, (list, tuple)) and len(item) >= 4:
        x, y, width, height = (float(value) for value in item[:4])
        return GtBox(x, y, width, height)
    if not isinstance(item, dict):
        return None
    raw = _first(item, ("bbox", "box", "bounds"))
    if isinstance(raw, dict):
        raw = _first(raw, ("bbox", "box"))
    if isinstance(raw, (list, tuple)) and len(raw) >= 4:
        x, y, width, height = (float(value) for value in raw[:4])
    elif isinstance(raw, dict):
        x = float(_first(raw, ("x", "left", "x_min"), 0.0))
        y = float(_first(raw, ("y", "top", "y_min"), 0.0))
        width = float(_first(raw, ("w", "width"), 0.0))
        height = float(_first(raw, ("h", "height"), 0.0))
    else:
        if not all(key in item for key in ("x", "y", "width", "height")):
            return None
        x, y, width, height = (float(item[key]) for key in ("x", "y", "width", "height"))
    label = normalize_label(
        _first(item, ("class", "label", "category", "class_name", "category_name", "type"))
    )
    track_id = _first(item, ("track_id", "track", "id", "object_id", "instance_id"))
    confidence = float(_first(item, ("confidence", "score", "conf"), 1.0))
    if track_id is not None:
        track_id = str(track_id)
    return GtBox(x, y, width, height, label, track_id, confidence)


def _merge_box(frames: dict[int, list[GtBox]], frame_index: int, box: GtBox) -> None:
    frames.setdefault(frame_index, []).append(box)


def _parse_tracks(data: dict, frames: dict[int, list[GtBox]]) -> None:
    """Accept several plausible v3 layouts without guessing box values."""
    tracks = data.get("tracks")
    if isinstance(tracks, dict):
        items = tracks.items()
    elif isinstance(tracks, list):
        items = ((None, track) for track in tracks)
    else:
        items = ()
    for key, payload in items:
        if not isinstance(payload, dict):
            continue
        track_id = _first(payload, ("track_id", "id", "track"))
        if track_id is None:
            track_id = key
        label = normalize_label(
            _first(payload, ("class", "label", "category", "class_name", "type"))
        )
        raw_frames = _first(payload, ("frames", "boxes", "observations", "annotations"))
        if isinstance(raw_frames, dict):
            for frame_key, raw_box in raw_frames.items():
                frame_index = _frame_index(frame_key)
                if frame_index is None:
                    continue
                entries = raw_box if isinstance(raw_box, list) else [raw_box]
                for entry in entries:
                    box = _parse_box(entry)
                    if box is None:
                        continue
                    _merge_box(
                        frames,
                        frame_index,
                        GtBox(
                            box.x,
                            box.y,
                            box.width,
                            box.height,
                            box.label or label,
                            str(track_id) if track_id is not None else box.track_id,
                            box.confidence,
                        ),
                    )
        elif isinstance(raw_frames, list):
            for entry in raw_frames:
                if not isinstance(entry, dict):
                    continue
                frame_index = _frame_index(
                    _first(entry, ("frame", "frame_id", "frame_index", "index"))
                )
                box = _parse_box(entry)
                if frame_index is None or box is None:
                    continue
                _merge_box(
                    frames,
                    frame_index,
                    GtBox(
                        box.x,
                        box.y,
                        box.width,
                        box.height,
                        box.label or label,
                        str(track_id) if track_id is not None else box.track_id,
                        box.confidence,
                    ),
                )


def _parse_annotations(data: dict, frames: dict[int, list[GtBox]]) -> None:
    annotations = data.get("annotations")
    if not isinstance(annotations, list):
        return
    images = data.get("images")
    image_to_frame = {}
    if isinstance(images, list):
        for image in images:
            if not isinstance(image, dict):
                continue
            image_id = _first(image, ("id", "image_id"))
            frame_index = _frame_index(
                _first(image, ("frame", "frame_id", "frame_index", "index", "file_name"))
            )
            if image_id is not None and frame_index is not None:
                image_to_frame[str(image_id)] = frame_index
    for annotation in annotations:
        if not isinstance(annotation, dict):
            continue
        box = _parse_box(annotation)
        if box is None:
            continue
        frame_index = _frame_index(
            _first(annotation, ("frame", "frame_id", "frame_index", "index"))
        )
        if frame_index is None:
            image_id = _first(annotation, ("image_id", "image"))
            if image_id is not None:
                frame_index = image_to_frame.get(str(image_id))
        if frame_index is None:
            continue
        _merge_box(frames, frame_index, box)


def load_ground_truth(path) -> GroundTruth:
    path = Path(path)
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"ground truth {path} must be a JSON object")
    video_info = data.get("video_info") if isinstance(data.get("video_info"), dict) else {}
    resolution = _first(video_info, ("resolution", "size"))
    width = height = None
    if isinstance(resolution, str) and "x" in resolution.lower():
        parts = resolution.lower().split("x", 1)
        width, height = float(parts[0]), float(parts[1])
    elif isinstance(resolution, (list, tuple)) and len(resolution) >= 2:
        width, height = float(resolution[0]), float(resolution[1])
    else:
        width = _first(video_info, ("width",))
        height = _first(video_info, ("height",))
        width = float(width) if width is not None else None
        height = float(height) if height is not None else None

    frames: dict[int, list[GtBox]] = {}
    raw_frames = data.get("frames")
    if isinstance(raw_frames, dict):
        for frame_key, entries in raw_frames.items():
            frame_index = _frame_index(frame_key)
            if frame_index is None:
                continue
            if entries is None:
                entries = []
            if not isinstance(entries, list):
                entries = [entries]
            frames.setdefault(frame_index, [])
            for entry in entries:
                box = _parse_box(entry)
                if box is not None:
                    frames[frame_index].append(box)
    _parse_annotations(data, frames)
    _parse_tracks(data, frames)

    all_boxes = [box for boxes in frames.values() for box in boxes]
    has_track_ids = bool(all_boxes) and all(box.track_id for box in all_boxes)
    has_classes = bool(all_boxes) and all(box.label for box in all_boxes)
    total_frames = _first(video_info, ("total_frames", "frame_count", "nb_frames"))
    if total_frames is None and frames:
        total_frames = max(frames) + 1
    fps = _first(video_info, ("fps", "frame_rate"))
    return GroundTruth(
        path=path,
        width=width,
        height=height,
        fps=float(fps) if fps is not None else None,
        total_frames=int(total_frames) if total_frames is not None else None,
        frames=frames,
        has_track_ids=has_track_ids,
        has_classes=has_classes,
        schema="v3" if path.name.lower().find("v3") >= 0 else "v2",
    )


def find_ground_truth(video_path, directories) -> Path | None:
    """Find the GT JSON matching a video stem in the supplied directory order."""
    video_path = Path(video_path)
    stem = video_path.stem
    if isinstance(directories, (str, Path)):
        directories = [directories]
    for directory in directories:
        directory = Path(directory)
        if not directory.is_dir():
            continue
        candidates = sorted(directory.glob(f"*gt*{stem}*.json"))
        if not candidates:
            candidates = sorted(directory.glob(f"*{stem}*.json"))
        if candidates:
            return candidates[0]
    return None
