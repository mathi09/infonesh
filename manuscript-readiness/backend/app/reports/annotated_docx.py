"""Annotated .docx (Section 8): the author's own manuscript with a Word comment at each issue location.

python-docx 1.2 supports comments (`Document.add_comment`), so comments.xml is written through it. A comment can
only start and end on run boundaries, so the run holding the start of the issue and the run holding its end are split
at the exact characters first. The body text is never changed: splitting a run copies its formatting to both parts.

Paragraph numbering follows the parser (app/parsing/docx_reader.py): body paragraphs and table cells in document
order. Footnotes, endnotes and text boxes are numbered after the body. Comments are anchored only in the main body
and tables; issues in footnotes, endnotes and text boxes, issues about the whole manuscript and unverified AI
findings are listed in one comment on the first paragraph instead.
"""

from __future__ import annotations

import copy
import io
from dataclasses import dataclass
from typing import Any

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph as DocxParagraph
from docx.text.run import Run
from lxml import etree

from app.parsing.docx_reader import _RUNS, _run_text

_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


@dataclass
class CommentSpec:
    """One comment: where it goes and what it says."""

    paragraph_index: int | None
    char_start: int | None
    char_end: int | None
    text: str


def body_paragraph_elements(doc: Any) -> list[etree._Element]:
    """`w:p` elements of the main body and table cells, in the parser's numbering order (indices 0..n-1)."""
    out: list[etree._Element] = []

    def walk(container: etree._Element) -> None:
        for child in container:
            tag = etree.QName(child).localname
            if tag == "p":
                out.append(child)
            elif tag == "tbl":
                for tr in child.iterfind(qn("w:tr")):
                    for tc in tr.iterfind(qn("w:tc")):
                        walk(tc)
            elif tag == "sdt":
                content = child.find(qn("w:sdtContent"))
                if content is not None:
                    walk(content)

    walk(doc.element.body)
    return out


def _text_runs(p: etree._Element) -> list[tuple[etree._Element, int, int]]:
    """(run, start, end) for each run with text, with offsets as the parser counts them."""
    out = []
    pos = 0
    for r in _RUNS(p):
        text = _run_text(r)
        if not text:
            continue
        out.append((r, pos, pos + len(text)))
        pos += len(text)
    return out


def _splittable(r: etree._Element) -> etree._Element | None:
    """The run's single `w:t`, when the run holds only formatting and that text (safe to split)."""
    content = [c for c in r if etree.QName(c).localname != "rPr"]
    if len(content) == 1 and etree.QName(content[0]).localname == "t":
        return content[0]
    return None


def _split_run(r: etree._Element, offset: int) -> bool:
    """Split the run into two runs at `offset` characters. False when the run cannot be split safely."""
    t_el = _splittable(r)
    text = (t_el.text or "") if t_el is not None else ""
    if t_el is None or not 0 < offset < len(text):
        return False
    second = copy.deepcopy(r)
    t_el.text = text[:offset]
    t_el.set(_XML_SPACE, "preserve")
    t2 = _splittable(second)
    assert t2 is not None
    t2.text = text[offset:]
    t2.set(_XML_SPACE, "preserve")
    r.addnext(second)
    return True


def _anchor_runs(p: etree._Element, start: int | None, end: int | None) -> tuple[etree._Element, etree._Element] | None:
    """First and last run covering [start, end) of the paragraph, splitting runs at the edges where possible."""
    runs = _text_runs(p)
    if not runs:
        return None
    total = runs[-1][2]
    if start is None or end is None or not 0 <= start < end <= total:
        return runs[0][0], runs[-1][0]
    for r, a, b in runs:
        if a < start < b and _split_run(r, start - a):
            break
    runs = _text_runs(p)
    for r, a, b in runs:
        if a < end < b and _split_run(r, end - a):
            break
    runs = _text_runs(p)
    covering = [r for r, a, b in runs if a < end and b > start]
    if not covering:
        return runs[0][0], runs[-1][0]
    return covering[0], covering[-1]


def _first_text_paragraph(elements: list[etree._Element]) -> etree._Element | None:
    return next((p for p in elements if _text_runs(p)), None)


def annotate_docx(
    original: bytes, comments: list[CommentSpec], general: list[str], author: str, initials: str, general_title: str
) -> tuple[bytes, dict[str, int]]:
    """Return the manuscript with comments added, and counts of anchored and general comments."""
    doc = Document(io.BytesIO(original))
    elements = body_paragraph_elements(doc)
    leftover: list[str] = list(general)
    anchored = 0
    body = doc._body
    for spec in comments:
        idx = spec.paragraph_index
        if idx is None or not 0 <= idx < len(elements):
            leftover.append(spec.text)
            continue
        p = elements[idx]
        span = _anchor_runs(p, spec.char_start, spec.char_end)
        if span is None:
            leftover.append(spec.text)
            continue
        para = DocxParagraph(p, body)
        first, last = Run(span[0], para), Run(span[1], para)  # type: ignore[arg-type]
        _add_comment(doc, [first, last], spec.text, author, initials)
        anchored += 1
    if leftover:
        p = _first_text_paragraph(elements)
        if p is not None:
            para = DocxParagraph(p, body)
            runs = _text_runs(p)
            _add_comment(
                doc, [Run(runs[0][0], para), Run(runs[-1][0], para)],  # type: ignore[arg-type]
                general_title + "\n\n" + "\n\n".join(leftover), author, initials,
            )  # fmt: skip
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), {"anchored": anchored, "general": len(leftover)}


def _add_comment(doc: Any, runs: list[Run], text: str, author: str, initials: str) -> None:
    """Add a comment whose text may have several paragraphs (separated by blank lines)."""
    blocks = [b for b in text.split("\n\n") if b.strip()] or [""]
    comment = doc.add_comment(runs, text=blocks[0], author=author, initials=initials)
    for block in blocks[1:]:
        comment.add_paragraph(block)
