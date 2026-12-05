# SENTINEL project hand-off

This document is the starting point for the next maintainer or coding agent. SENTINEL is a local-first surveillance and tracking **prototype**; it is not a finished or hardware-validated product. The original mission explicitly says not to claim completion before every criterion is verified. The per-criterion record is in [`acceptance-status.md`](acceptance-status.md).

## Run it on the current Windows computer

Open PowerShell in the project directory. This workspace already has `.venv` with Python 3.11 and the project dependencies installed. Start the finite synthetic GUI demo with:

```powershell
.\.venv\Scripts\sentinel.exe run --role all --source synthetic --frames 600
```

The demo uses generated imagery and requires no camera. It writes events and clips under `data/` (ignored by Git). Add `--headless` to run without an OpenCV window, `--no-record` to suppress recordings, and replace `synthetic` with `0` to try the first local webcam. For a fresh checkout, see the three-command installation in the root [`README.md`](../README.md).

Useful commands from PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check src tests benchmarks scripts
.\.venv\Scripts\ruff.exe format --check src tests benchmarks scripts
.\.venv\Scripts\sentinel.exe bench --frames 300
```

## What is implemented

- Pure Python `sentinel.core` world, Kalman prediction, multi-object association, geometry and zone/finite-line rules.
- Synthetic, local OpenCV and remote ZeroMQ video sources; MOG2 fallback detection and an optional ONNX adapter.
- `camera`, `node`, `console`, and combined `all` roles, with HMAC message authentication for non-loopback transport.
- Event JSONL, bounded pre/post-roll AVI recording, health snapshots, HUD controls, and persisted overlay sidecars.
- An optional Arduino serial bridge and simulator, PID/sweep commands, and reference Uno/Nano/ESP32 firmware.
- Reconnect/error tests, loopback transport exercises, and a reproducible synthetic pipeline.

## Verified on 2026-12-04/05

- Python suite: 60 passed; Ruff lint, Ruff format check, and `compileall` passed.
- Audit cleanup B1-B7: config isolation, OpenVINO default, minimal-HUD node path, benchmark discovery/ground-truth mapping, install-script safety, benchmark/media documentation, packaging extras, verified model download, Docker isolation, and lint/format debt.
- Uno and Nano firmware compile succeeded with Arduino CLI: Uno 14,966 bytes flash / 565 bytes SRAM; Nano 14,966 bytes flash / 565 bytes SRAM.
- Synthetic headless recording, authenticated loopback multi-process transport, publisher/camera restart recovery, fake serial telemetry/reconnect, and persisted HUD overlay add/move/delete were exercised. See [`acceptance-status.md`](acceptance-status.md) for detail and scope.
- The classic ESP32 core 2.0.17 and ESP32Servo 1.2.1 were installed in an isolated tooling directory, but the ESP32 compile was interrupted before a result was obtained. Do not report ESP32 compile as passed.

## Important unfinished work

1. **Hardware checks:** No physical camera, Arduino, compass, servo rig, Raspberry Pi, or Jetson was available. Run hardware-in-loop tests before relying on the firmware or control loop.
2. **Actuator/sensor feedback:** Servo angles in telemetry are commanded values, not measured shaft positions. There is no IMU tilt feedback. The optional HMC5883L heading path needs a real sensor test, hard/soft-iron calibration, declination and mount-offset setup, and interference evaluation.
3. **ESP32 compile:** Reproduce the classic DevKit build with ESP32 core `2.0.17`, ESP32Servo `1.2.1`, and FQBN `esp32:esp32:esp32`. The Uno and Nano branches already compile.
4. **HUD acceptance:** The UI and overlay persistence have automated/rendered checks, but a complete operator-driven mouse review (lock/unlock, drawing, moving/deleting, alert visibility, reconnects) is still due.
5. **Tracking and detector quality:** MOG2 identifies motion blobs, not semantic objects. No model weights are bundled. `scripts/download_yolo.py` fetches the pinned YOLOv8n asset with SHA-256 verification; ONNX/OpenVINO models must come from a trusted source with an operator-supplied SHA-256. Verify output/class mapping, and measure precision/recall and latency on representative footage. Test identity swaps and alert rate under noisy real scenes.
6. **Platforms and deployment:** The current tests ran on Windows only. Validate Linux/Raspberry Pi/Jetson/macOS installs and real multi-machine routing. HMAC authenticates messages but does not encrypt the video stream.
7. **Project governance:** No open-source license was selected. Add one only after the repository owner chooses the intended reuse terms. Do not claim that public visibility by itself grants a particular license.

## Suggested next sequence

1. Clone the public repository, install with the README's PowerShell steps, then run pytest and lint.
2. Complete and record the classic ESP32 compile; add a reproducible firmware-check script if the CLI setup is stable.
3. Review the GUI on a visible synthetic demo and capture a short manual acceptance checklist.
4. Test with real equipment, first using servos disconnected or a safe limited-motion setup, then validate sensor calibration and loss-of-heartbeat neutral behavior.
5. Revisit the acceptance table and update statuses only with evidence. Keep unverified hardware and cross-platform claims marked partial.

## Repository hygiene

The repository intentionally excludes `.venv/`, `work/`, `data/`, `outputs/`, generated caches and local `*.overlays.toml` files. These contain local captures, test artifacts, downloaded compiler packages, a test key, or machine-specific edits. The nine benchmark MP4s and their ground-truth JSON are tracked deliberately; keep new real video, credentials, model weights, and sensor/location data out of public commits. See [`../README_VIDEOS.md`](../README_VIDEOS.md) for the media policy.
