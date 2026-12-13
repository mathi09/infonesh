"""Encrypted file store on local disk. Files are written encrypted and never in plain form."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes


def _root() -> Path:
    root = get_settings().storage_dir
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_encrypted(owner_id: str, data: bytes) -> str:
    """Encrypt and store bytes. Returns the storage key (a relative path)."""
    rel = Path(owner_id) / f"{uuid.uuid4().hex}.bin"
    path = _root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encrypt_bytes(data))
    return rel.as_posix()


def load_decrypted(key: str) -> bytes:
    """Read and decrypt a stored file."""
    path = (_root() / key).resolve()
    if _root().resolve() not in path.parents:
        raise ValueError("Invalid storage key")
    return decrypt_bytes(path.read_bytes())


def delete(key: str | None) -> None:
    """Delete a stored file if it exists."""
    if not key:
        return
    path = (_root() / key).resolve()
    if _root().resolve() in path.parents and path.exists():
        path.unlink()
