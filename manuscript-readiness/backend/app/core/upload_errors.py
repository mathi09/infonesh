"""The error raised when an uploaded file is refused."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UploadRejected(Exception):
    """Raised with an i18n message key and parameters when an upload is refused."""

    message_key: str
    params: dict[str, object]
