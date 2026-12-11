"""Upload validation. Rejects macro-enabled files, oversized files, malformed archives and unreadable PDFs.

Nothing in an upload is executed: .docx files are only read as ZIP/XML, and PDFs only for their text and
metadata (scripts, forms and embedded files in a PDF are ignored).
"""

from __future__ import annotations

import io
import zipfile

from app.core.config import get_settings
from app.core.upload_errors import UploadRejected
from app.parsing.pdf_reader import open_pdf

MAX_UNCOMPRESSED_BYTES = 300 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 2000
MACRO_CONTENT_TYPE = "application/vnd.ms-word.document.macroEnabled"


def validate_upload(filename: str, data: bytes) -> None:
    """Validate an uploaded manuscript (.docx or .pdf). Raises UploadRejected when it must be refused."""
    name = (filename or "").lower()
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise UploadRejected("upload.too_large", {"max_mb": get_settings().max_upload_mb})
    if name.endswith((".docm", ".dotm")):
        raise UploadRejected("upload.macro_rejected", {})
    if name.endswith(".tex"):
        raise UploadRejected("upload.tex_not_available", {})
    if name.endswith(".pdf"):
        _validate_pdf(data)
        return
    if not name.endswith(".docx"):
        raise UploadRejected("upload.wrong_type", {})
    _validate_docx(data)


def _validate_pdf(data: bytes) -> None:
    """A PDF must start like one, open without a password and stay within the page limit."""
    if b"%PDF-" not in data[:1024]:
        raise UploadRejected("upload.not_a_pdf", {})
    max_pages = get_settings().max_pdf_pages
    with open_pdf(data) as pdf:
        if len(pdf.pages) > max_pages:
            raise UploadRejected("upload.pdf_too_many_pages", {"max_pages": max_pages})


def _validate_docx(data: bytes) -> None:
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
