import numpy as np

from sentinel.core import Detection, World
from sentinel.ui.hud import HUD


def test_hud_renders_tracks_zones_lines_and_alert_without_window():
    world = World()
    tracks = world.update_detections([Detection(220, 140, 32, 72, 0.9, "person")])
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    hud = HUD()
    rendered = hud.render(
        frame,
        tracks,
        [{"level": "ALERTE", "message": "zone intrusion"}],
        fps=15,
        latency=2.5,
        zones=[{"name": "yard", "polygon": [[100, 100], [300, 100], [300, 250], [100, 250]]}],
        lines=[{"name": "gate", "start": [320, 40], "end": [320, 320]}],
        status={"node_ok": True, "source_ok": False},
        pois=[{"name": "rally", "position": [500, 80], "kind": "rally"}],
    )
    assert rendered.shape == frame.shape
    assert np.any(rendered != frame)


def test_hud_edit_gestures_emit_zone_line_and_poi_commands():
    import cv2

    commands = []
    hud = HUD(on_command=commands.append)
    hud.edit_mode = "zone"
    for point in ((10, 10), (80, 10), (80, 80)):
        hud._mouse(cv2.EVENT_LBUTTONDOWN, *point, 0, None)
    hud._mouse(cv2.EVENT_RBUTTONDOWN, 80, 80, 0, None)
    hud.edit_mode = "line"
    hud._mouse(cv2.EVENT_LBUTTONDOWN, 5, 10, 0, None)
    hud._mouse(cv2.EVENT_LBUTTONDOWN, 5, 90, 0, None)
    hud.edit_mode = "poi"
    hud._mouse(cv2.EVENT_LBUTTONDOWN, 40, 50, 0, None)
    assert commands == [
        {"type": "add_zone", "polygon": [[10, 10], [80, 10], [80, 80]]},
        {"type": "add_line", "start": [5, 10], "end": [5, 90]},
        {"type": "add_poi", "position": [40, 50], "kind": "unknown"},
    ]


def test_hud_moves_and_deletes_selected_overlays():
    import cv2

    commands = []
    hud = HUD(on_command=commands.append)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    poi = {"name": "rally", "kind": "rally", "position": [50, 50]}
    hud.render(frame, [], pois=[poi])
    hud.edit_mode = "move"
    hud._mouse(cv2.EVENT_LBUTTONDOWN, 50, 50, 0, None)
    hud._mouse(cv2.EVENT_MOUSEMOVE, 60, 65, cv2.EVENT_FLAG_LBUTTON, None)
    hud._mouse(cv2.EVENT_LBUTTONUP, 60, 65, 0, None)
    assert commands == [{"type": "move_overlay", "kind": "poi", "index": 0, "dx": 10, "dy": 15}]

    hud.render(frame, [], pois=[{**poi, "position": [60, 65]}])
    hud.edit_mode = "delete"
    hud._mouse(cv2.EVENT_LBUTTONDOWN, 60, 65, 0, None)
    assert commands[-1] == {"type": "delete_overlay", "kind": "poi", "index": 0}


def test_hud_sweep_shortcut_emits_toggle(monkeypatch):
    import cv2

    commands = []
    hud = HUD(on_command=commands.append)
    monkeypatch.setattr(cv2, "namedWindow", lambda *_args: None)
    monkeypatch.setattr(cv2, "setMouseCallback", lambda *_args: None)
    monkeypatch.setattr(cv2, "imshow", lambda *_args: None)
    monkeypatch.setattr(cv2, "waitKey", lambda _delay: ord("s"))
    assert hud.show(np.zeros((64, 64, 3), dtype=np.uint8)) == ord("s")
    assert hud.sweep_enabled
    assert commands == [{"type": "set_sweep", "enabled": True}]


def test_hud_uses_calibrated_fov_and_mount_pose(monkeypatch):
    from sentinel.ui import hud as hud_module

    world = World()
    tracks = world.update_detections([Detection(320, 180, 32, 72, 0.9, "person")])
    angles = []
    convert = hud_module.relative_to_absolute

    def capture_angles(*values):
        result = convert(*values)
        angles.append(result)
        return result

    monkeypatch.setattr(hud_module, "relative_to_absolute", capture_angles)
    HUD().render(
        np.zeros((360, 640, 3), dtype=np.uint8),
        tracks,
        camera_fov=(90, 60),
        camera_pose={
            "pan_deg": 100,
            "tilt_deg": 95,
            "heading_offset_deg": 15,
            "elevation_offset_deg": -2,
        },
    )
    assert angles[0] == (25, 3)
