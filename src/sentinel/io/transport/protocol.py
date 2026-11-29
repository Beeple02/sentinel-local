"""Msgpack wire encoding with optional HMAC-SHA256 integrity/authentication."""

import hashlib
import hmac

import msgpack


def pack(message, key=None):
    payload = msgpack.packb(message, use_bin_type=True)
    if key is None:
        return payload
    mac = hmac.new(key, payload, hashlib.sha256).digest()
    return msgpack.packb({"_sentinel_hmac": mac, "payload": payload}, use_bin_type=True)


def unpack(data, key=None):
    envelope = msgpack.unpackb(data, raw=False)
    if key is None:
        if isinstance(envelope, dict) and "_sentinel_hmac" in envelope:
            raise ValueError("authenticated packet received without a configured key")
        return envelope
    if not isinstance(envelope, dict) or "_sentinel_hmac" not in envelope:
        raise ValueError("unauthenticated packet rejected")
    payload = envelope.get("payload")
    mac = envelope.get("_sentinel_hmac")
    if not isinstance(payload, bytes) or not isinstance(mac, bytes):
        raise TypeError("malformed authenticated packet")
    expected = hmac.new(key, payload, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected):
        raise ValueError("invalid message authentication code")
    return msgpack.unpackb(payload, raw=False)
