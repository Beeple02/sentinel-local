"""Download YOLOv8n.pt with SHA-256 verification.

The default digest is the asset published for the pinned Ultralytics release.
Operators can override it with --sha256 when using a different trusted mirror.
"""

import argparse
import hashlib
import sys
from pathlib import Path

DEFAULT_URL = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt"
DEFAULT_SHA256 = "31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95"


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--sha256", default=DEFAULT_SHA256)
    parser.add_argument("--output", default="yolov8n.pt")
    args = parser.parse_args(argv)

    output = Path(args.output)
    if output.exists():
        actual = _sha256(output)
        if actual.lower() == args.sha256.lower():
            print(f"[OK] {output} already present and verified ({actual})")
            return 0
        print(f"[ERROR] {output} exists but its SHA-256 does not match")
        print(f"        expected: {args.sha256.lower()}")
        print(f"        actual:   {actual}")
        print("        Remove or rename the file explicitly, then run this script again.")
        return 1

    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from get_models import download_model
    except ImportError as exc:
        print(f"[ERROR] Cannot import the shared verified downloader: {exc}")
        return 1

    print(f"Downloading {args.url}")
    try:
        digest = download_model(args.url, args.sha256, output)
    except (OSError, ValueError) as exc:
        print(f"[ERROR] Download failed: {exc}")
        return 1

    print(f"[OK] Verified SHA-256 {digest}; saved to {output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
