import hashlib

import pytest

from scripts.get_models import download_model


def test_model_download_verifies_sha_and_cleans_failed_temporary(tmp_path):
    source = tmp_path / "source.onnx"
    payload = b"test model bytes"
    source.write_bytes(payload)
    destination = tmp_path / "models" / "model.onnx"
    digest = hashlib.sha256(payload).hexdigest()

    assert download_model(source.as_uri(), digest, destination) == digest
    assert destination.read_bytes() == payload
    destination.unlink()

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        download_model(source.as_uri(), "0" * 64, destination)
    assert not destination.exists()
    assert not destination.with_suffix(".onnx.part").exists()


def test_model_download_rejects_malformed_digest_before_fetch(tmp_path):
    with pytest.raises(ValueError, match="64 hexadecimal"):
        download_model("https://example.invalid/model.onnx", "bad", tmp_path / "model.onnx")
