"""Reads the text layer of a PDF into paragraphs (basic PDF input).

pdfplumber (MIT licence) and pdfminer.six (MIT) report each character with its font, size and position.
Nothing in the file is executed, and there is no OCR: a scanned PDF without a text layer is refused.

Lines (pdf_layout) are joined into paragraphs where the vertical gap, indentation, font size and weight, and
the length of the previous line agree. Words split by a hyphen at a line end are rejoined. Larger fonts
become headings, rows with wide gaps between cells become tables, and embedded images become figure
paragraphs. Document information (author, title, subject, keywords), XMP creators and the authors of PDF
comments feed the blind review check (A13).

This suits the PDF a word processor saves. Typeset journal PDFs are read column by column; footnotes,
sidebars, ruled-off boxes and complex tables are not rebuilt.
"""

from __future__ import annotations

import io
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import pdfplumber
from lxml import etree
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdfexceptions import PSException
from pdfminer.pdftypes import resolve1

from app.core.upload_errors import UploadRejected
from app.models.manuscript import DocProperties, Paragraph, TableBlock, TextRun
from app.parsing.content import DocumentContent
from app.parsing.pdf_layout import Line, drop_running_lines, is_italic, page_lines

MIN_TEXT_LETTERS = 300  # fewer letters than this in the whole file: treated as a scan without a text layer
_BULLET = re.compile(r"^[•◦▪‣●○■–—−\-·]\s")
_CAPTION = re.compile(r"^(table|figure|fig\.|jadual|rajah|note|notes|nota|source|sumber)\b", re.IGNORECASE)
_URLISH = re.compile(r"(https?://|www\.|doi\.org|\b10\.\d{4,9}/)", re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]+")
_XMP_NS = {"dc": "http://purl.org/dc/elements/1.1/", "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#"}


def open_pdf(data: bytes) -> Any:
    """Open a PDF, mapping password protection and damage to upload errors."""
    try:
        return pdfplumber.open(io.BytesIO(data))
    except Exception as exc:
        cause = exc.args[0] if exc.args else None
        if isinstance(cause, PDFPasswordIncorrect) or isinstance(exc, PDFPasswordIncorrect):
            raise UploadRejected("upload.pdf_encrypted", {}) from exc
        raise UploadRejected("upload.not_a_pdf", {}) from exc


def read_pdf(data: bytes) -> DocumentContent:
    """Read a PDF manuscript into paragraphs, table ranges and metadata."""
    with open_pdf(data) as pdf:
        pages = [page_lines(page, i) for i, page in enumerate(pdf.pages)]
        heights = [float(page.height) for page in pdf.pages]
        properties = _properties(pdf)
    letters = sum(1 for lines in pages for ln in lines for c in ln.chars if str(c.get("text", "")).isalpha())
    if letters < MIN_TEXT_LETTERS:
        raise UploadRejected("upload.pdf_no_text", {})
    lines = [ln for page in drop_running_lines(pages, heights) for ln in page]
    return _Assembler(lines).build(properties)


# ---------------------------------------------------------------------------------------------------------------
# Paragraphs


@dataclass
class _Block:
    lines: list[Line] = field(default_factory=list)
    is_list: bool = False
    cells: list[str] | None = None  # set for a table row cell
    table: int | None = None


class _Assembler:
    """Turns lines in reading order into Paragraph objects."""

    def __init__(self, lines: list[Line]) -> None:
        self.lines = lines
        sizes: Counter[float] = Counter()
        for ln in lines:
            for c in ln.chars:
                if str(c.get("text", "")).strip():
                    sizes[round(float(c.get("size", 0.0)) * 2) / 2] += 1
        self.body_size = sizes.most_common(1)[0][0] if sizes else 10.0
        self.pitch = self._pitch()
        self.vocab = {w.lower() for ln in lines for w in _WORD.findall(ln.text)}

    def _pitch(self) -> float:
        steps = [
            cur.top - prev.top
            for prev, cur in zip(self.lines, self.lines[1:], strict=False)
            if not prev.image
            and not cur.image
            and prev.page == cur.page
            and prev.column == cur.column
            and abs(prev.size - self.body_size) < 0.6
            and abs(cur.size - self.body_size) < 0.6
            and 0 < cur.top - prev.top < 3 * self.body_size
        ]
        return statistics.median(steps) if len(steps) >= 3 else 1.2 * self.body_size

    # -- tables ---------------------------------------------------------------------------------------------
    def _gaps(self, ln: Line, cell: bool = False) -> list[int]:
        """Positions of wide gaps: a row needs two of at least two ems; cells split at 0.7 em."""
        limit = max(0.7 * ln.size, 6.0) if cell else max(2.0 * ln.size, 15.0)
        return [i for i, (a, b) in enumerate(zip(ln.words, ln.words[1:], strict=False)) if b.x0 - a.x1 > limit]

    def _mark_tables(self) -> None:
        """Rows with two or more wide gaps form a table, with the short wrapped lines between them."""
        table, prev = -1, None
        counts: Counter[int] = Counter()
        for ln in self.lines:
            if ln.image:
                prev = None
                continue
            if len(self._gaps(ln)) >= 2:
                if prev is None or prev.table is None:
                    table += 1
                ln.table = table
                counts[table] += 1
            elif prev is not None and prev.table is not None and self._continues_table(prev, ln):
                ln.table = prev.table
            prev = ln
        for ln in self.lines:
            if ln.table is not None and counts[ln.table] < 2:
                ln.table = None

    def _continues_table(self, prev: Line, ln: Line) -> bool:
        wrapped = len(ln.words) <= 4 or bool(self._gaps(ln))
        same_font = abs(ln.size - prev.size) < 0.6 and ln.bold == prev.bold
        near = ln.page != prev.page or ln.column != prev.column or ln.top - prev.bottom < 2.2 * self.pitch
        return wrapped and same_font and near and not _CAPTION.match(ln.text)

    # -- paragraph breaks -----------------------------------------------------------------------------------
    def _room(self, prev: Line) -> float:
        """Free space at the end of the previous line, allowing for centred or symmetric-indented text."""
        left_gap = prev.x0 - prev.col_left
        right_gap = prev.col_right - prev.x1
        if left_gap > 10 and abs(left_gap - right_gap) < 6:
            return left_gap + right_gap
        return right_gap

    def _breaks(self, block: _Block, cur: Line) -> bool:
        prev = block.lines[-1]
        if prev.image or cur.image:
            return True
        if abs(cur.size - prev.size) > 0.75 or cur.bold != prev.bold:
            return True
        if _BULLET.match(cur.text):
            return True
        if cur.page == prev.page and cur.column == prev.column and cur.top > prev.top:
            scaled = self.pitch * max(prev.size, 1.0) / self.body_size
            if cur.top - prev.top > 1.4 * scaled:
                return True
        if prev.text.endswith(("-", "\u00ad", "\u2010")) and cur.text[:1].islower():
            return False  # a word hyphenated across the line break
        first = cur.words[0]
        block_indent = len(block.lines) >= 2 and abs(cur.rel_x0 - block.lines[1].rel_x0) <= 3 and cur.rel_x0 > 15
        room = self._room(prev) - (cur.rel_x0 if block_indent else 0.0)
        if room > (first.x1 - first.x0) + 0.3 * cur.size + 2:
            return True
        return len(block.lines) >= 2 and abs(cur.rel_x0 - block.lines[1].rel_x0) > 6

    def _blocks(self) -> list[_Block]:
        self._mark_tables()
        blocks: list[_Block] = []
        current: _Block | None = None
        for ln in self.lines:
            if ln.table is not None:
                current = None
                gaps = self._gaps(ln, cell=True)
                if gaps:
                    cuts = [0, *(g + 1 for g in gaps), len(ln.words)]
                    for a, b in pairwise(cuts):
                        blocks.append(
                            _Block([Line(ln.page, ln.column, ln.words[a:b], col_left=ln.col_left)], table=ln.table)
                        )
                else:
                    blocks.append(_Block([ln], table=ln.table))
                continue
            if current is None or self._breaks(current, ln):
                current = _Block([ln], is_list=bool(_BULLET.match(ln.text)) if not ln.image else False)
                blocks.append(current)
            else:
                current.lines.append(ln)
        return blocks

    # -- text and runs --------------------------------------------------------------------------------------
    def _join(self, prev_text: str, next_text: str) -> tuple[str, bool]:
        """How to join two lines: the separator, and whether to drop the hyphen ending the first one."""
        last = prev_text.split()[-1] if prev_text.split() else ""
        first = next_text.split()[0] if next_text.split() else ""
        if not last or not first:
            return " ", False
        if last.endswith("­"):
            return "", True
        if last.endswith(("-", "‐")) and len(last) > 1 and last[-2].isalpha():
            if first[0].islower():
                stem = _WORD.findall(last[:-1])
                tail = _WORD.findall(first)
                joined = (stem[-1] + tail[0]).lower() if stem and tail else ""
                return "", bool(joined) and joined in self.vocab
            return "", False
        if last.endswith("–") and first[0].isdigit():
            return "", False
        if _URLISH.search(last) and last.endswith(("/", "-", "_", "=", "&", "?", "#", ":")):
            return "", False
        return " ", False

    def _text_and_runs(self, lines: list[Line]) -> tuple[str, list[TextRun]]:
        chars: list[tuple[str, bool, bool]] = []
        for li, ln in enumerate(lines):
            if li:
                sep, drop = self._join(lines[li - 1].text, ln.text)
                if drop and chars:
                    chars.pop()
                chars.extend((c, chars[-1][1] if chars else False, False) for c in sep)
            baseline = _baseline(ln)
            for sep, word in zip(ln.separators(), ln.words, strict=True):
                chars.extend((c, chars[-1][1] if chars else False, False) for c in sep)
                for ch in word.chars:
                    text = str(ch.get("text", ""))
                    size = float(ch.get("size", 0.0))
                    sup = size < 0.85 * ln.size and float(ch.get("bottom", 0.0)) < baseline - 0.15 * ln.size
                    chars.extend((t, is_italic(str(ch.get("fontname", ""))), sup) for t in text)
        text = "".join(c for c, _, _ in chars)
        runs: list[TextRun] = []
        for i, (c, italic, sup) in enumerate(chars):
            if runs and runs[-1].italic == italic and runs[-1].superscript == sup:
                runs[-1].text += c
            else:
                runs.append(TextRun(start=i, text=c, italic=italic, superscript=sup))
        return text, runs

    # -- headings and output --------------------------------------------------------------------------------
    def build(self, properties: DocProperties) -> DocumentContent:
        blocks = self._blocks()
        paragraphs: list[Paragraph] = []
        tables: dict[int, list[int]] = {}
        sizes: list[float] = []
        for block in blocks:
            index = len(paragraphs)
            if block.lines[0].image:
                paragraphs.append(Paragraph(index=index, text="", has_image=True, page=block.lines[0].page + 1))
                sizes.append(0.0)
                continue
            text, runs = self._text_and_runs(block.lines)
            par = Paragraph(
                index=index,
                text=text,
                part="table" if block.table is not None else "body",
                table_index=block.table,
                is_list=block.is_list,
                bold_all=all(ln.bold for ln in block.lines),
                runs=runs,
                page=block.lines[0].page + 1,
            )
            if block.table is not None:
                tables.setdefault(block.table, []).append(index)
            paragraphs.append(par)
            sizes.append(statistics.median(ln.size for ln in block.lines))
        self._set_headings(paragraphs, sizes, blocks)
        renumber = {old: new for new, old in enumerate(sorted(tables))}
        for p in paragraphs:
            if p.table_index is not None:
                p.table_index = renumber[p.table_index]
        table_blocks = [
            TableBlock(table_index=renumber[t], first_par=min(ix), last_par=max(ix)) for t, ix in sorted(tables.items())
        ]
        return DocumentContent(paragraphs=paragraphs, tables=table_blocks, properties=properties)

    def _set_headings(self, paragraphs: list[Paragraph], sizes: list[float], blocks: list[_Block]) -> None:
        """Paragraphs in a larger font are headings: the largest at the top of page 1 is the title."""
        cands = [
            i
            for i, p in enumerate(paragraphs)
            if p.part == "body"
            and p.text.strip()
            and sizes[i] >= self.body_size + 1.0
            and len(p.text.split()) <= 25
            and not p.text.rstrip().endswith((".", ";", ","))
        ]
        if not cands:
            return
        largest = max(sizes[i] for i in cands)
        first_text = next((i for i, p in enumerate(paragraphs) if p.text.strip()), None)
        title = cands[0]
        if (
            sizes[title] >= largest
            and blocks[title].lines[0].page == 0
            and first_text is not None
            and title - first_text <= 2
        ):
            paragraphs[title].heading_level = 0
            cands = cands[1:]
        levels = sorted({round(sizes[i] * 2) / 2 for i in cands}, reverse=True)
        for i in cands:
            paragraphs[i].heading_level = min(levels.index(round(sizes[i] * 2) / 2) + 1, 3)


def _baseline(ln: Line) -> float:
    bottoms = [float(c.get("bottom", 0.0)) for c in ln.chars if abs(float(c.get("size", 0.0)) - ln.size) < 0.6]
    return statistics.median(bottoms) if bottoms else ln.bottom


# ---------------------------------------------------------------------------------------------------------------
# Metadata


def _meta_text(value: Any) -> str:
    value = resolve1(value)
    if isinstance(value, bytes):
        if value.startswith(b"\xfe\xff"):
            return value[2:].decode("utf-16-be", errors="ignore").strip()
        return value.decode("latin-1", errors="ignore").strip()
    if isinstance(value, (list, tuple)):
        return "; ".join(t for t in (_meta_text(v) for v in value) if t)
    return str(value).strip() if value is not None else ""


def _xmp_creators(pdf: Any) -> str:
    try:
        stream = resolve1(pdf.doc.catalog.get("Metadata"))
        data = stream.get_data() if stream is not None else b""
        if not data or len(data) > 1_000_000:
            return ""
        parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
        root = etree.fromstring(data.strip(), parser=parser)
        names = root.xpath("//dc:creator//rdf:li/text()", namespaces=_XMP_NS)
        return "; ".join(str(n).strip() for n in names if str(n).strip())
    except (PSException, etree.XMLSyntaxError, AttributeError, TypeError, ValueError):
        # XMP is optional; a damaged packet simply means no XMP names.
        return ""


def _annotation_authors(pdf: Any) -> list[str]:
    authors: set[str] = set()
    for page in pdf.pages:
        for annot in page.annots or []:
            name = _meta_text(annot.get("title"))
            if name:
                authors.add(name)
    return sorted(authors)


def _properties(pdf: Any) -> DocProperties:
    """Document information, XMP creators and comment authors that could identify the author."""
    info = {str(k): v for k, v in (pdf.metadata or {}).items()}
    return DocProperties(
        author=_meta_text(info.get("Author")) or _xmp_creators(pdf),
        title=_meta_text(info.get("Title")),
        subject=_meta_text(info.get("Subject")),
        keywords=_meta_text(info.get("Keywords")),
        company=_meta_text(info.get("Company")),
        manager=_meta_text(info.get("Manager")),
        comment_authors=_annotation_authors(pdf),
    )
