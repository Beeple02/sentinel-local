# SENTINEL

SENTINEL is a local-first, modular video monitoring prototype. Its core world, association tracker, Kalman predictor, geometry, events, and zone rules are pure Python and can be imported without OpenCV or networking. The current implementation is an honest CPU-first MVP: synthetic and OpenCV sources, MOG2 motion detection, track trails, JSONL events, AVI clips, ZeroMQ JPEG transport, a basic OpenCV HUD, and an optional Arduino serial bridge.

## Install and demo

From the project folder, with Python 3.11+:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev,arduino]"
.\.venv\Scripts\sentinel run --role all --source synthetic --headless --frames 600
```

On Linux/macOS replace the final two commands with `.venv/bin/python -m pip install -e ".[dev,arduino]"` and `.venv/bin/sentinel run --role all --source synthetic --headless --frames 600`. The demo writes `data/events.jsonl`; clips are written when a configured zone alerts. `--frames N` makes a bounded demo; omit it for continuous operation. `--no-record` disables disk recording. Configs are TOML and validated on startup.

### Run it on Windows

In PowerShell, open this project folder and run the following. If `.venv` already exists, skip the first two commands:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,arduino]"
.\.venv\Scripts\sentinel.exe run --role all --source synthetic --frames 600
```

This opens the synthetic demo HUD for 600 frames (about 30 seconds) and writes events and clips under `data/`. For a no-window run, add `--headless`; for a live webcam, replace `synthetic` with camera index `0`. Use `--no-record` to avoid recordings. After installation, the direct launch command is `.\.venv\Scripts\sentinel.exe run --role all --source synthetic --frames 600`.

For a status of what was tested and what a future maintainer should do next, see [docs/hand-off.md](docs/hand-off.md), the [Antigravity CLI hand-off prompt](docs/antigravity-prompt.md), and [docs/acceptance-status.md](docs/acceptance-status.md).

## Known limitations

- The default MOG2 detector reports moving blobs, not semantic people or vehicles. Hybrid/YOLO modes need `yolov8n.pt`, which is not tracked; fetch it with `scripts/download_yolo.py`, which verifies a pinned SHA-256.
- Benchmarks on the development Windows CPU measured roughly 22 FPS for motion and 6-13 FPS for hybrid on one tracked clip. This is machine-specific and not a performance guarantee.
- The HUD, overlay editing, and hardware paths have automated coverage, but a full operator-driven GUI review and physical Arduino/compass/servo validation remain outstanding.
- No open-source license has been selected. Public visibility does not by itself grant reuse rights; see [docs/hand-off.md](docs/hand-off.md#important-unfinished-work).
- The nine benchmark MP4 files and their ground-truth JSON are tracked deliberately. New media stays local unless the owner adopts Git LFS; see [README_VIDEOS.md](README_VIDEOS.md).

## Architecture and use

`sentinel run --role all` runs source, detector, core, rules, recorder, and (unless `--headless`) HUD together. `--role camera` publishes JPEG frames with monotonic timestamps and a source ID; `--role node --source remote --headless` consumes them and republishes video with track metadata on the console endpoint; `--role console` displays tracks and sends lock/unlock/mode/edit commands to the node. Defaults are loopback endpoints `tcp://127.0.0.1:5556`, `tcp://127.0.0.1:5557`, and `tcp://127.0.0.1:5558`. For a LAN, set all three endpoints to reachable private interface addresses and ensure the host firewall allows them. Any non-loopback TCP endpoint requires `auth_key_file`; copy the same random key to each participating machine. HMAC-SHA256 authenticates message integrity but does not encrypt video. SUB sockets reconnect automatically; OpenCV capture uses a one-frame queue and exponential reconnect backoff.

For example, create a 32-byte key file and set `auth_key_file = "sentinel.key"` in the TOML profile on camera, node, and console machines. Keep the file private and distribute it out-of-band. Startup rejects non-loopback endpoints without a valid key file.

Profiles: `configs/laptop.toml`, `configs/rpi.toml`, `configs/remote-console.toml`. Use an integer or file/RTSP URL for `--source`. A practical split setup is Pi camera publisher (`sentinel run --role camera --source 0 --config configs/rpi.toml`) and laptop node (`sentinel run --role node --source remote --headless --config configs/remote-console.toml`), plus `sentinel run --role console --config configs/remote-console.toml`. Point the laptop node's camera endpoint at the Pi's private IP; configure the Pi publisher's endpoint and laptop console endpoint to bind/reach the chosen private interfaces.

## Core API

```python
from sentinel.core import World, Detection
world = World()
world.update_detections([Detection(100, 80, 30, 60, .9, "person")])
world.step(1 / 15)
```

The world model is independent of camera frames. A simulation can produce `Detection` values (or update its own entities) and call `World.update_detections`; event subscribers use `World.subscribe("event_type", callback)`. This is the intended seam for a future simulator or policy agent.

## Detection, tracking, and distance

MOG2 is the portable fallback and reports moving blobs as `motion`; it does not identify people or vehicles. Rendered synthetic video goes through the configured detector by default. Add `--synthetic-ground-truth` when deterministic box annotations are more useful for testing tracking and rules than image-based inference. Set `detector = "onnx"` in TOML to use the optional YOLOv8-style ONNX adapter with class filtering and NMS. Obtain a compatible model from a trusted source and verify it with `python scripts/get_models.py URL SHA256`; models are not committed. For the hybrid/YOLO `.pt` path, `scripts/download_yolo.py` downloads the pinned Ultralytics asset and verifies its SHA-256 before use; see [docs/models.md](docs/models.md). Adjust class mapping/output shape for other ONNX exports. Tracking uses two confidence passes, a pure Python Hungarian assignment, and a constant-velocity Kalman filter for box center and size. Calibrate the pinhole FOV from a known object with `sentinel calibrate --pixel-height 120 --distance-m 10 --object-height-m 1.7 --config configs/laptop.toml`; this writes a `laptop.camera.toml` sidecar. The HUD then uses calibrated FOV for monocular distance and combines image angles with configured heading/elevation offsets and commanded pan/tilt angles. Approximate range is shown with ±30% uncertainty; actual monocular range error can be much larger. Pan/tilt is open-loop, so absolute bearing remains an estimate until compass/servo feedback is added.

Zones can be configured as `[[zones]]` tables containing `name` and `polygon = [[x,y], ...]` in image pixels. Optional `classes`, `min_confidence`, `dwell_seconds`, `cooldown_seconds`, `active_hours = ["22:00", "06:00"]`, and `active_days = [0,1,2,3,4,5,6]` narrow a zone rule. Global `class_thresholds` can set per-class confidence thresholds. Lines use `[[lines]]` tables with `name`, `start = [x,y]`, and `end = [x,y]`; directional crossing events and counts are exposed. Alert events are JSONL and trigger configurable pre/post-roll AVI clips. Clips are raw by default; set `recording_annotated = true` in the TOML profile to include the HUD overlay. Logs rotate to numbered backups; `max_storage_mb` bounds retained clip storage.

Optional alert outputs are disabled by default. Set `alert_webhook_url` to a private/local HTTP(S) URL or `alert_command = ["program", "arg"]` to enable them; the command receives the event JSON as its final argument and runs without a shell. The worker queue keeps network/command latency out of the video loop. `alert_levels` defaults to `ATTENTION` and `ALERTE`; `alert_event_types` can narrow event types. Public webhook hosts are rejected, redirects are not followed, and proxy environment settings are ignored for webhooks.

## Arduino

`firmware/sentinel_arduino/sentinel_arduino.ino` is a safe-start reference for Uno/Nano and classic ESP32 DevKit boards. Uno/Nano wiring: servo pan signal D9, tilt D10, buzzer D6, LED D13; optional HMC5883L compass SDA=A4, SCL=A5. Classic ESP32 wiring: pan GPIO18, tilt GPIO19, buzzer GPIO25, LED GPIO2; compass uses default I2C pins. ESP32 builds require the `ESP32Servo` library; AVR builds use the Arduino `Servo` library. Servo power should use a separate regulated supply with common ground. When an operator locks a target and Arduino is connected, a bounded PID controller sends pan/tilt commands; firmware clamps angles and returns servos to neutral on heartbeat loss or `STOP`. `STATUS` reports commanded servo angles and optional compass heading; typical hobby servos do not provide angle feedback. An optional bounded sweep runs while no target is locked; set `sweep_enabled = true` and adjust `sweep_rate` in TOML. The `s` HUD shortcut toggles it, while emergency stop disables it. The serial bridge retries after disconnection and logs through its simulator while the board is unavailable. See [docs/arduino-protocol.md](docs/arduino-protocol.md). No physical Arduino, compass calibration, servo feedback, or hardware-in-loop test was available; the controller remains open-loop.

## Operations and limitations

`--headless` avoids GUI requirements; SIGINT/SIGTERM exit cleanly. Example systemd unit: `docs/sentinel.service`; optional Docker image: `Dockerfile`. Frames and recordings remain local unless a user explicitly configures a transport endpoint. No cloud, account, or telemetry is used. Loopback transport can omit authentication; remote transport requires HMAC keys and does not encrypt video. Capture queues are bounded; local capture retries with exponential backoff, while ZeroMQ reconnects its subscribers. One-second node health snapshots include FPS, inference latency, track count, process RSS memory, camera/source state, Arduino link, sensor status, commanded angles, and optional compass heading; the console logs and displays these metrics. The HUD has a basic animated mini-radar and persists drawn zones, lines, and typed points of interest, including moves and deletions. Full GUI acceptance review and physical sensor feedback remain incomplete. Local webhook and shell-free system-command outputs are available when explicitly configured and are disabled by default.

HUD controls: click a visible box to lock its track ID, Esc to unlock/cancel, x for emergency stop, s to toggle sweep, 1/2/3/4 for day/night/thermal/edge views, and q to quit. Press h for help. Press z and click polygon vertices, then right-click to save a zone; press l and click two endpoints to save a line; press p and click to place a point of interest, using o to cycle its type. Press m and drag a zone, line, or POI to move it; press d and click an overlay to delete it. Node saves edits to a `<profile>.overlays.toml` sidecar (or `sentinel.overlays.toml` when no profile path is supplied) and reloads them on restart. The HUD shows approximate range (±30%) and absolute bearing from calibrated FOV plus configured mount offsets/commanded pan-tilt; optional compass heading is used when the HMC5883L is connected, while servo angles remain open-loop. Node role publishes one-second `health` snapshots on its output ZeroMQ endpoint; the console displays FPS, inference latency, RSS memory, camera/source state, and Arduino link/sensor state. Detection observations and events are written to rotated JSONL; `sentinel report` prints counts per class, intrusions, and peak UTC hour, and writes the summary to `data/report.csv`. Run tests with `python -m pytest`; lint with `ruff check src tests scripts`. `sentinel bench --frames 300` prints throughput and mean detector latency. The acceptance criteria in the original mission are broader than this prototype; see limitations above before deployment.
