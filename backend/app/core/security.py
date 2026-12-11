"""Upload validation. Rejects macro-enabled files, oversized files and malformed archives.

Macros are never executed: .docx files are only read as ZIP/XML.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass

from app.core.config import get_settings

MAX_UNCOMPRESSED_BYTES = 300 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 2000
MACRO_CONTENT_TYPE = "application/vnd.ms-word.document.macroEnabled"


@dataclass
class UploadRejected(Exception):
    """Raised with an i18n message key and parameters when an upload is refused."""

    message_key: str
    params: dict[str, object]


def validate_docx_upload(filename: str, data: bytes) -> None:
    """Validate an uploaded manuscript. Raises UploadRejected when it must be refused."""
    name = (filename or "").lower()
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise UploadRejected("upload.too_large", {"max_mb": get_settings().max_upload_mb})
    if name.endswith((".docm", ".dotm")):
        raise UploadRejected("upload.macro_rejected", {})
    if name.endswith(".pdf"):
        raise UploadRejected("upload.pdf_not_available", {})
    if name.endswith(".tex"):
        raise UploadRejected("upload.tex_not_available", {})
    if not name.endswith(".docx"):
        raise UploadRejected("upload.wrong_type", {})
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UploadRejected("upload.not_a_docx", {}) from exc
    infos = zf.infolist()
    if len(infos) > MAX_ARCHIVE_MEMBERS or sum(i.file_size for i in infos) > MAX_UNCOMPRESSED_BYTES:
        raise UploadRejected("upload.archive_too_large", {})
    names = {i.filename for i in infos}
    if "[Content_Types].xml" not in names or "word/document.xml" not in names:
        raise UploadRejected("upload.not_a_docx", {})
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise UploadRejected("upload.macro_rejected", {})
    content_types = zf.read("[Content_Types].xml").decode("utf-8", errors="ignore")
    if MACRO_CONTENT_TYPE in content_types:
        raise UploadRejected("upload.macro_rejected", {})
