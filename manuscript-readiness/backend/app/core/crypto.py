"""Encryption at rest for manuscripts and manuscript-derived text.

AES-256-GCM with a random 96-bit nonce per message. Stored format:
    b"\\x01" + nonce (12 bytes) + ciphertext-with-tag

Limits (also stated in docs): this protects database dumps, backups and stolen disks.
It does not protect against an attacker who controls the running server, because the
key is in the server's environment.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

_VERSION = b"\x01"


class EncryptionKeyError(RuntimeError):
    """Raised when the encryption key is missing or malformed."""


def _key() -> bytes:
    return _decode_key(get_settings().encryption_key)


def _decode_key(raw: str | None) -> bytes:
    if not raw:
        raise EncryptionKeyError("ENCRYPTION_KEY is not set. Generate one with: python -m app.core.crypto --new-key")
    try:
        key = base64.b64decode(raw, validate=True)
    except ValueError as exc:
        raise EncryptionKeyError(
            "ENCRYPTION_KEY is not valid base64. Generate one with: python -m app.core.crypto --new-key"
        ) from exc
    if len(key) != 32:
        raise EncryptionKeyError("ENCRYPTION_KEY must decode to exactly 32 bytes")
    return key


def check_key(raw: str | None) -> None:
    """Raise EncryptionKeyError now if this key is missing or malformed (used at start-up)."""
    _decode_key(raw)


def encrypt_bytes(data: bytes) -> bytes:
    """Encrypt bytes with AES-256-GCM."""
    nonce = os.urandom(12)
    return _VERSION + nonce + AESGCM(_key()).encrypt(nonce, data, None)


def decrypt_bytes(blob: bytes) -> bytes:
    """Decrypt bytes produced by :func:`encrypt_bytes`."""
    if not blob or blob[:1] != _VERSION:
        raise ValueError("Unknown ciphertext format")
    return AESGCM(_key()).decrypt(blob[1:13], blob[13:], None)


def encrypt_text(text: str) -> str:
    """Encrypt a string and return base64 text suitable for a database column."""
    return base64.b64encode(encrypt_bytes(text.encode("utf-8"))).decode("ascii")


def decrypt_text(token: str) -> str:
    """Reverse :func:`encrypt_text`."""
    return decrypt_bytes(base64.b64decode(token)).decode("utf-8")


def encrypt_json(value: Any) -> str:
    """Encrypt any JSON-serialisable value."""
    return encrypt_text(json.dumps(value, ensure_ascii=False))


def decrypt_json(token: str) -> Any:
    """Reverse :func:`encrypt_json`."""
    return json.loads(decrypt_text(token))


def new_key() -> str:
    """Return a fresh random key, base64 encoded."""
    return base64.b64encode(os.urandom(32)).decode("ascii")


if __name__ == "__main__":  # pragma: no cover
    if "--new-key" in sys.argv:
        print(new_key())
