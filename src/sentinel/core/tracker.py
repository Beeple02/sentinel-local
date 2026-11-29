"""Two-pass ByteTrack-style association with a pure-Python Hungarian solver."""

from .kalman import Kalman

_INVALID = 1e6


def iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    inter = max(0, min(ax + aw / 2, bx + bw / 2) - max(ax - aw / 2, bx - bw / 2)) * max(
        0, min(ay + ah / 2, by + bh / 2) - max(ay - ah / 2, by - bh / 2)
    )
    return inter / max(1e-9, aw * ah + bw * bh - inter)


def linear_assignment(cost):
    """Return minimum-cost row/column pairs using the O(n^3) Hungarian method."""
    rows = len(cost)
    cols = len(cost[0]) if rows else 0
    if not rows or not cols:
        return []
    transposed = rows > cols
    matrix = [list(row) for row in cost]
    if transposed:
        matrix = [list(row) for row in zip(*matrix, strict=True)]
        rows, cols = cols, rows
    u = [0.0] * (rows + 1)
    v = [0.0] * (cols + 1)
    p = [0] * (cols + 1)
    way = [0] * (cols + 1)
    for i in range(1, rows + 1):
        p[0] = i
        j0 = 0
        minv = [float("inf")] * (cols + 1)
        used = [False] * (cols + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = float("inf")
            j1 = 0
            for j in range(1, cols + 1):
                if used[j]:
                    continue
                current = matrix[i0 - 1][j - 1] - u[i0] - v[j]
                if current < minv[j]:
                    minv[j] = current
                    way[j] = j0
                if minv[j] < delta:
                    delta = minv[j]
                    j1 = j
            for j in range(cols + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    pairs = [(p[j] - 1, j - 1) for j in range(1, cols + 1) if p[j] != 0]
    return [(j, i) for i, j in pairs] if transposed else pairs


class Tracker:
    def __init__(self, max_age=12, match_iou=0.02, high_confidence=0.45, new_track_confidence=0.45):
        self.tracks = {}
        self.next_id = 1
        self.max_age = max_age
        self.match_iou = match_iou
        self.high_confidence = high_confidence
        self.new_track_confidence = new_track_confidence

    def _cost(self, tracks, detections):
        matrix = []
        for track in tracks:
            row = []
            predicted = track.kalman.box
            for detection in detections:
                if track.label != detection.label:
                    row.append(_INVALID)
                    continue
                overlap = iou(predicted, detection.box)
                dx = track.kalman.x - detection.x
                dy = track.kalman.y - detection.y
                distance = (dx * dx + dy * dy) ** 0.5
                scale = max(35.0, predicted[2], predicted[3])
                if overlap < self.match_iou and distance > scale:
                    row.append(_INVALID)
                else:
                    row.append(1.0 - overlap + 0.15 * distance / scale)
            matrix.append(row)
        return matrix

    def _associate(self, tracks, detection_indices, detections):
        if not tracks or not detection_indices:
            return [], set(detection_indices)
        ordered_indices = sorted(detection_indices)
        candidates = [detections[index] for index in ordered_indices]
        pairs = linear_assignment(self._cost(tracks, candidates))
        matched = []
        unmatched = set(detection_indices)
        for track_index, local_detection_index in pairs:
            if (
                self._cost([tracks[track_index]], [candidates[local_detection_index]])[0][0]
                >= _INVALID
            ):
                continue
            detection_index = ordered_indices[local_detection_index]
            matched.append((tracks[track_index], detections[detection_index]))
            unmatched.discard(detection_index)
        return matched, unmatched

    def update(self, detections):
        tracks = list(self.tracks.values())
        for track in tracks:
            track.kalman.predict()
            track.age += 1

        high = {i for i, d in enumerate(detections) if d.confidence >= self.high_confidence}
        weak = {i for i, d in enumerate(detections) if 0.2 <= d.confidence < self.high_confidence}
        matched, high_unmatched = self._associate(tracks, high, detections)
        used_track_ids = set()
        for track, detection in matched:
            self._update_track(track, detection)
            used_track_ids.add(track.id)

        remaining_tracks = [track for track in tracks if track.id not in used_track_ids]
        weak_matches, _ = self._associate(remaining_tracks, weak, detections)
        for track, detection in weak_matches:
            self._update_track(track, detection)
            used_track_ids.add(track.id)

        for track in tracks:
            if track.id not in used_track_ids:
                track.missed += 1

        for index in sorted(high_unmatched, key=lambda i: detections[i].confidence, reverse=True):
            detection = detections[index]
            if detection.confidence < self.new_track_confidence:
                continue
            ident = f"TGT-{self.next_id:03d}"
            self.next_id += 1
            from .world import Track

            kalman = Kalman(detection.x, detection.y, detection.width, detection.height)
            self.tracks[ident] = Track(
                ident,
                detection.label,
                detection.confidence,
                kalman.box,
                kalman,
                history=[(detection.x, detection.y)],
            )
        self.tracks = {
            key: track for key, track in self.tracks.items() if track.missed <= self.max_age
        }
        return list(self.tracks.values())

    @staticmethod
    def _update_track(track, detection):
        track.kalman.update(detection.x, detection.y, detection.width, detection.height)
        track.box = track.kalman.box
        track.confidence = 0.7 * track.confidence + 0.3 * detection.confidence
        track.missed = 0
        track.history.append((track.kalman.x, track.kalman.y))
        track.history = track.history[-40:]
