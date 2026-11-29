# Antigravity CLI hand-off prompt

Copy the prompt below into a **local** Antigravity CLI session started from the existing SENTINEL workspace root. Do not start with `agy --remote-agent` if you want to reuse this computer's `.venv` and Arduino tooling. Remote Agents use a separate Google-managed environment and can access the repository only when it is attached to their remote project; they cannot see local folders or toolchains. See Google's [Remote Agents documentation](https://antigravity.google/docs/remote-agents?tab=cli).

The folders `.venv/` and `work/` are ignored by Git. They exist in the current Codex workspace but are not included in this public repository. A fresh clone will not contain them.

---

## Prompt to paste into Antigravity

You are taking over development of **SENTINEL**, a local-first Python video monitoring and target-tracking prototype. Continue from the existing implementation and keep the acceptance record honest. Do not describe the project as complete while any acceptance criteria remain unverified.

### Repository and starting point

- Public GitHub repository: `https://github.com/Beeple02/sentinel-local`
- Default branch: `main`
- Read `README.md`, `docs/hand-off.md`, `docs/acceptance-status.md`, and `docs/arduino-protocol.md` before changing code.
- This prompt is intended for Antigravity CLI launched from the existing Codex workspace folder on the same Windows computer. Use that working tree if it is available. Do not clone a second copy or reinstall packages before checking what already exists.
- Start by inspecting the current directory, `git status --short --branch`, `git remote -v`, and recent commits. Preserve all existing user changes. Do not reset, clean, force-push, or overwrite unrelated work.

### Reuse the local environment

In the existing Codex workspace, check for and reuse:

- `.venv/` — Python 3.11.9 and the project's installed dependencies. On Windows, Python and project entry points are under `.venv\Scripts\`.
- `work/arduino-cli-tool/bin/arduino-cli.exe` and `work/arduino-cli-tool/config/` — isolated Arduino CLI installation and Board Manager configuration.
- The isolated Arduino tool installation already has AVR core 1.8.8 with Servo 1.2.2, the Espressif classic ESP32 core 2.0.17, and ESP32Servo 1.2.1. Uno and Nano firmware compiles passed. The ESP32 compile was interrupted before a result was obtained; it has not passed.
- The workspace's Git remote uses `https://github.com/Beeple02/sentinel-local.git`. Git Credential Manager is configured as `credential.helper=manager`; reuse normal Git authentication and never ask me to paste a token into source files or terminal history. The GitHub CLI (`gh`) was not installed at hand-off.

The `.venv/` and `work/` directories are intentionally ignored by Git and will be absent from a fresh clone. If this session is not in the existing workspace, inspect first, then tell me exactly which local tools are missing before downloading or reinstalling anything. Never assume a remote agent can access local toolchains.

### Product and architecture

SENTINEL is a CPU-first prototype with a pure-Python core, synthetic and OpenCV sources, MOG2 motion fallback, optional ONNX detector, tracker/Kalman filter, zone and finite-line rules, event JSONL and AVI pre/post-roll recording, ZeroMQ camera/node/console roles, OpenCV HUD, optional Arduino bridge/simulator, health snapshots, and Uno/Nano/classic ESP32 reference firmware. See the README for run commands and design details.

The Python API under `src/sentinel/core/` is intended to stay independent of OpenCV, networks, and hardware I/O so a later simulator or policy can drive it.

### Status at hand-off (2026-11-29)

- Latest known Python result: `37 passed`; Ruff lint, Ruff format check, and `compileall` passed.
- Uno and Nano firmware compiles passed. ESP32 core 2.0.17 and ESP32Servo 1.2.1 are installed locally, but no ESP32 compile result exists yet.
- Synthetic pipeline, recording, HMAC-protected loopback transport, reconnect recovery, fake serial telemetry, and persisted HUD overlay edits were exercised.
- Hardware-in-loop tests, complete manual HUD acceptance, real-world detector/tracker quality, and non-Windows / Raspberry Pi / Jetson deployment remain incomplete.
- Firmware telemetry reports commanded servo angles only; it has no actual servo-position feedback or IMU tilt. Compass calibration and real sensor behavior are unverified.
- No ONNX model is bundled. A compatible model and its trusted SHA-256 must be provided before exercising YOLO.
- HMAC authenticates messages but does not encrypt video. No open-source license has been selected.
- `docs/acceptance-status.md` is the source of truth. Update it only when there is evidence for a status change.

### Development workflow

1. Understand the existing code and run `git status` before editing. Keep changes focused on my current request.
2. Preserve the modular interfaces and the pure-core boundary. Add or update relevant tests when changing behavior; run pytest and Ruff for code changes and report the actual results.
3. Prefer reusing `.venv` and the isolated Arduino CLI described above. Check the executable and installed package list before installing. Do not redownload compiler packages or recreate environments if they already work.
4. Treat real hardware as unavailable unless I explicitly provide it. Do not infer that a compile proves physical behavior.
5. Summarize changed files, checks run, results, and remaining acceptance gaps. Never claim an unrun test, compile, or hardware check passed.

### GitHub edits when I ask

When I explicitly ask you to edit or publish changes on GitHub, use the existing repository and its authenticated `origin` remote. Inspect the branch and working tree first, preserve history, make the requested change, run the relevant checks, and push the requested commit to `main` unless I specify a branch or pull request. Never force-push, rewrite history, change repository visibility, or create/delete repositories. Do not publish local video, recordings, credentials, `.venv/`, `work/`, model weights, or `*.overlays.toml` sidecars.

If I ask for code changes without asking to publish them on GitHub, leave the changes local and show me the diff/status before pushing.

---

## How to start with the local environment

From a PowerShell window in the existing Codex workspace root, start the local CLI with:

```powershell
agy
```

Avoid `agy --remote-agent` for work that needs the local `.venv/` or `work/arduino-cli-tool/`. A fresh repository clone can still be used in a remote project if GitHub is attached, but that environment cannot reuse this computer's ignored local tooling.
