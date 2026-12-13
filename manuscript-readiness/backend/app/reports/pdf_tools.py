"""PDF manuscripts: a cleaned copy without identifying metadata, and a copy with a note at each issue.

Cleaned copy (A13): removes the document information dictionary (Author, Creator, Producer, Company and the
rest), the XMP metadata stream, per-page XMP and application data (PieceInfo), and replaces the author name of
every existing comment with "Anonymous". The page content is not changed: names in the text are reported by A13
for the author to remove in the source file.

Annotated copy: each issue becomes a highlight over its quote, with the comment text as the highlight's note.
When the quote cannot be found on the page (a word split by a line-end hyphen, a ligature, text in a figure), the
note is a sticky note in the right margin of the paragraph's page instead. Issues with no location go into one
note on page 1. Both are standard PDF annotations that Acrobat, Preview, Edge and most readers show.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Highlight, Text
from pypdf.generic import ArrayObject, FloatObject, NameObject, TextStringObject

from app.parsing.pdf_reader import open_pdf

ANON = "Anonymous"
HIGHLIGHT_COLOUR = "ffd54f"
_PRIVATE_KEYS = ("/PieceInfo", "/Metadata")


def clean_pdf(original: bytes) -> bytes:
    """The PDF without document information, XMP metadata, application data or comment author names."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(original)))
    writer.metadata = None
    writer.xmp_metadata = None
    root = writer.root_object
    if "/PieceInfo" in root:
        del root["/PieceInfo"]
    for page in writer.pages:
        for key in _PRIVATE_KEYS:
            if key in page:
                del page[key]
        for ref in page.get("/Annots") or []:
            annot = ref.get_object()
            if "/T" in annot:
                annot[NameObject("/T")] = TextStringObject(ANON)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


@dataclass
class PdfNote:
    """One note: the page it belongs on (1-based), the text to highlight, and the comment."""

    page: int | None
    quote: str | None
    text: str


def _pattern(quote: str) -> re.Pattern[str] | None:
    """The quote's words with any white space between them (the page text breaks lines where the PDF does)."""
    words = quote.split()
    if not words:
        return None
    return re.compile(r"\s+".join(re.escape(w) for w in words))


def _find(page: Any, quote: str) -> list[tuple[float, float, float, float]]:
    """Rectangles (x0, top, x1, bottom in page space) of the first match, one per line; [] when not found."""
    for candidate in (quote, " ".join(quote.split()[:6])):
        rx = _pattern(candidate)
        if rx is None or len(candidate) < 8:
            continue
        hits = page.search(rx, return_chars=True)
        if not hits:
            continue
        lines: dict[int, list[dict[str, Any]]] = {}
        for ch in hits[0]["chars"]:
            lines.setdefault(round(float(ch["top"])), []).append(ch)
        return [
            (
                min(float(c["x0"]) for c in chars),
                min(float(c["top"]) for c in chars),
                max(float(c["x1"]) for c in chars),
                max(float(c["bottom"]) for c in chars),
            )
            for _, chars in sorted(lines.items())
        ]
    return []


def annotate_pdf(
    original: bytes, notes: list[PdfNote], general: list[str], *, author: str, general_title: str
) -> tuple[bytes, dict[str, int]]:
    """The PDF with a highlight (or a margin note) for each issue and one note on page 1 for the rest."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(original)))
    counts = {"anchored": 0, "page_notes": 0, "general": 0}
    margin_slots: dict[int, int] = {}
    with open_pdf(original) as pdf:
        n_pages = len(pdf.pages)
        for note in notes:
            if note.page is None or not 1 <= note.page <= n_pages:
                general.append(note.text)
                continue
            page = pdf.pages[note.page - 1]
            x_min, _, x_max, y_max = (float(v) for v in page.bbox)
            rects = _find(page, note.quote) if note.quote else []
            if rects:
                quads: list[float] = []
                for x0, top, x1, bottom in rects:
                    quads += [x0, y_max - top, x1, y_max - top, x0, y_max - bottom, x1, y_max - bottom]
                left, right = min(r[0] for r in rects), max(r[2] for r in rects)
                low, high = y_max - max(r[3] for r in rects), y_max - min(r[1] for r in rects)
                annot = Highlight(
                    rect=(left, low, right, high),
                    quad_points=ArrayObject(FloatObject(q) for q in quads),
                    highlight_color=HIGHLIGHT_COLOUR,
                    printing=True,
                    title_bar=author,
                )
                annot[NameObject("/Contents")] = TextStringObject(note.text)
                writer.add_annotation(note.page - 1, annot)
                counts["anchored"] += 1
            else:
                slot = margin_slots.get(note.page, 0)
                margin_slots[note.page] = slot + 1
                top = y_max - 40 - 26 * (slot % 25)
                rect = (x_max - 30, top - 20, x_max - 10, top)
                writer.add_annotation(note.page - 1, Text(rect=rect, text=note.text, title_bar=author))
                counts["page_notes"] += 1
        if general and n_pages:
            x_min, _, _, y_max = (float(v) for v in pdf.pages[0].bbox)
            body = general_title + "\n\n" + "\n\n----------\n\n".join(general)
            rect = (x_min + 10, y_max - 30, x_min + 30, y_max - 10)
            writer.add_annotation(0, Text(rect=rect, text=body, title_bar=author, open=True))
            counts["general"] = len(general)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue(), counts
