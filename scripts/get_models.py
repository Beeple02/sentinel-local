"""Download an ONNX model only when the operator supplies its trusted SHA-256."""

import argparse
import hashlib
import re
import urllib.request
from pathlib import Path


def download_model(url, expected_sha256, output):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("sha256 must contain exactly 64 hexadecimal characters")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".part")
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=30) as response, temporary.open("wb") as target:
            while chunk := response.read(1024 * 1024):
                target.write(chunk)
                digest.update(chunk)
        actual_sha256 = digest.hexdigest()
        if actual_sha256.lower() != expected_sha256.lower():
            raise ValueError(f"SHA-256 mismatch: expected {expected_sha256}, got {actual_sha256}")
        temporary.replace(output)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return actual_sha256


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("sha256", help="trusted expected SHA-256 digest")
    parser.add_argument("--output", default="models/yolo.onnx")
    args = parser.parse_args(argv)
    try:
        digest = download_model(args.url, args.sha256, args.output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Verified SHA-256 {digest}; model saved to {args.output}")


if __name__ == "__main__":
    main()
