"""Which reader a manuscript needs: decided from the file's bytes, and from its name only for display."""

from __future__ import annotations

import io
import zipfile

from app.parsing.latex_source import looks_like_latex


def sniff_format(data: bytes) -> str:
    """'pdf', 'docx' or 'latex' from the file's content, whatever its name says."""
    if b"%PDF-" in data[:1024]:
        return "pdf"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
        except zipfile.BadZipFile:
            return "docx"  # refused later as a damaged file
        if "word/document.xml" in names or "[Content_Types].xml" in names:
            return "docx"
        if any(n.lower().endswith(".tex") for n in names):
            return "latex"
        return "docx"
    if looks_like_latex(data):
        return "latex"
    return "docx"


def file_type(filename: str) -> str:
    """'docx', 'pdf' or 'latex' from an upload's file name (for labels and buttons in the interface)."""
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return "pdf"
    if name.endswith((".tex", ".zip")):
        return "latex"
    return "docx"
