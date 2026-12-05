# Models

No model weights are committed to this repository. The optional YOLO/hybrid
paths expect `yolov8n.pt` in the repository root. It is ignored by Git.

## Verified YOLOv8n download

```powershell
.\.venv\Scripts\python.exe scripts\download_yolo.py
```

The script downloads the pinned Ultralytics v8.1.0 asset and verifies its SHA-256
before replacing the target file. Existing files are never deleted automatically.

Pinned digest:

```text
31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95
```

Use `--sha256` to supply a different trusted digest, or `--url` to use a mirror:

```powershell
.\.venv\Scripts\python.exe scripts\download_yolo.py --url <trusted-url> --sha256 <64-hex-digest>
```

## ONNX and OpenVINO models

The `onnx` and `openvino` detectors use `model_path` from the TOML profile. Use
`scripts/get_models.py` with an operator-supplied SHA-256:

```powershell
.\.venv\Scripts\python.exe scripts\get_models.py <url> <64-hex-digest> --output models/yolo.onnx
```

Install the matching runtime extras:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[onnx]"
.\.venv\Scripts\python.exe -m pip install -e ".[openvino]"
```

## Offline use

After the model file is present, the local pipeline and benchmarks do not need a
network connection. Ultralytics may still attempt its own model resolution if the
configured path is missing; keep the verified file in place for offline runs.
