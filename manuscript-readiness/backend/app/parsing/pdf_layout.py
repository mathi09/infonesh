"""PDF page layout: characters to words to lines, in reading order.

Works on what pdfplumber reports for each character (text, font name, size, position). Margin line numbers,
rotated text and duplicated characters are dropped. A page with two text columns is read column by column;
lines that cross the gutter (a title, a wide table) are kept whole and in place.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

_BOLD = re.compile(r"bold|black|heavy|semibold|demi", re.IGNORECASE)
_ITALIC = re.compile(r"italic|oblique|-it$|-boldit$|-bdit$|^cmti|^cmbxti", re.IGNORECASE)
_LETTERS = re.compile(r"[^\W\d_]")
_PAGE_NUMBER = re.compile(
    r"^[-–—\s]*(?:page|halaman|hlm\.?|ms\.?)?\s*\d{1,4}(?:\s*(?:of|/|dari|daripada)\s*\d{1,4})?[-–—\s]*$"
    r"|^[ivxlc]{1,7}$",
    re.IGNORECASE,
)
MARGIN_ZONE = 0.075  # top and bottom 7.5% of the page (inside the usual 1-inch margin), where running heads sit


def font_base(fontname: str) -> str:
    """'ABCDEF+Calibri-Bold' -> 'Calibri-Bold' (drops the subset prefix)."""
    return fontname.split("+", 1)[-1]


def is_bold(fontname: str) -> bool:
    """True for bold-weight font names."""
    return bool(_BOLD.search(font_base(fontname)))


def is_italic(fontname: str) -> bool:
    """True for italic or oblique font names."""
    return bool(_ITALIC.search(font_base(fontname)))


@dataclass
class Word:
    """A word as pdfplumber groups characters, with its characters kept for formatting."""

    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    chars: list[dict[str, Any]]

    @property
    def size(self) -> float:
        sizes = Counter(round(float(c.get("size", 0.0)), 1) for c in self.chars)
        return sizes.most_common(1)[0][0] if sizes else 0.0


@dataclass
class Line:
    """One line of text (or an embedded image) on a page."""

    page: int
    column: int  # 0: full width or single column; 1: left column; 2: right column
    words: list[Word] = field(default_factory=list)
    image_box: tuple[float, float, float, float] | None = None  # x0, top, x1, bottom
    col_left: float = 0.0
    col_right: float = 0.0
    table: int | None = None

    @property
    def image(self) -> bool:
        return self.image_box is not None

    @property
    def x0(self) -> float:
        return self.image_box[0] if self.image_box else min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return self.image_box[2] if self.image_box else max(w.x1 for w in self.words)

    @property
    def top(self) -> float:
        return self.image_box[1] if self.image_box else min(w.top for w in self.words)

    @property
    def bottom(self) -> float:
        return self.image_box[3] if self.image_box else max(w.bottom for w in self.words)

    @property
    def rel_x0(self) -> float:
        return self.x0 - self.col_left

    @property
    def chars(self) -> list[dict[str, Any]]:
        return [c for w in self.words for c in w.chars]

    @property
    def size(self) -> float:
        sizes = Counter(round(float(c.get("size", 0.0)), 1) for c in self.chars if str(c.get("text", "")).strip())
        return sizes.most_common(1)[0][0] if sizes else 0.0

    @property
    def bold(self) -> bool:
        letters = [c for c in self.chars if _LETTERS.match(str(c.get("text", "")))]
        return bool(letters) and all(is_bold(str(c.get("fontname", ""))) for c in letters)

    def separators(self) -> list[str]:
        """The separator before each word: '' when the words touch (a superscript after its word), else ' '."""
        seps = [""] if self.words else []
        for prev, cur in zip(self.words, self.words[1:], strict=False):
            seps.append("" if cur.x0 - prev.x1 < 1.0 else " ")
        return seps

    @property
    def text(self) -> str:
        return "".join(sep + w.text for sep, w in zip(self.separators(), self.words, strict=True))


# ---------------------------------------------------------------------------------------------------------------
# Words


def page_words(page: Any) -> list[Word]:
    """Upright, de-duplicated words of a pdfplumber page."""
    page = page.dedupe_chars()
    page = page.filter(lambda obj: obj.get("object_type") != "char" or obj.get("upright", True))
    raw = page.extract_words(keep_blank_chars=False, use_text_flow=False, return_chars=True)
    words = [
        Word(str(w["text"]), float(w["x0"]), float(w["x1"]), float(w["top"]), float(w["bottom"]), list(w["chars"]))
        for w in raw
        if str(w["text"]).strip()
    ]
    return _drop_margin_line_numbers(words)


def _drop_margin_line_numbers(words: list[Word]) -> list[Word]:
    """Remove the line numbers some journals ask for, printed in the left or right margin."""
    text_words = [w for w in words if len(_LETTERS.findall(w.text)) >= 2]
    if not text_words:
        return words
    left = min(w.x0 for w in text_words)
    right = max(w.x1 for w in text_words)

    def margin_number(w: Word) -> bool:
        return w.text.isdigit() and len(w.text) <= 4 and (w.x1 < left - 3 or w.x0 > right + 3)

    if sum(1 for w in words if margin_number(w)) < 3:
        return words
    return [w for w in words if not margin_number(w)]


# ---------------------------------------------------------------------------------------------------------------
# Lines and columns


def _cluster(words: list[Word]) -> list[list[Word]]:
    """Group words into lines by vertical overlap (a raised superscript still joins its line)."""
    lines: list[list[Word]] = []
    bands: list[tuple[float, float]] = []
    for w in sorted(words, key=lambda w: (w.top, w.x0)):
        placed = False
        for i in range(len(lines) - 1, max(-1, len(lines) - 4), -1):
            top, bottom = bands[i]
            overlap = min(bottom, w.bottom) - max(top, w.top)
            if overlap >= 0.4 * min(bottom - top, w.bottom - w.top):
                lines[i].append(w)
                placed = True
                break
        if not placed:
            lines.append([w])
            bands.append((w.top, w.bottom))
    for ln in lines:
        ln.sort(key=lambda w: w.x0)
    return lines


def _gutter(raw: list[list[Word]]) -> tuple[float, float] | None:
    """The empty vertical band between two text columns, if the page has two columns."""
    words = [w for ln in raw for w in ln]
    if len(words) < 60 or len(raw) < 12:
        return None
    left, right = min(w.x0 for w in words), max(w.x1 for w in words)
    width = right - left
    lo, hi = left + 0.3 * width, left + 0.7 * width
    slots = int(hi - lo)
    if slots < 10:
        return None
    cover = [0] * slots
    for w in words:
        for i in range(max(int(w.x0 - lo), 0), min(math.ceil(w.x1 - lo), slots)):
            cover[i] += 1
    allowed = max(2, int(0.03 * len(raw)))
    best: tuple[int, int] | None = None
    start = None
    for i, n in enumerate([*cover, allowed + 1]):
        if n <= allowed and start is None:
            start = i
        elif n > allowed and start is not None:
            if best is None or i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    if best is None or best[1] - best[0] < 8:
        return None
    g0, g1 = lo + best[0], lo + best[1]
    spanning = sum(1 for ln in raw if any(w.x0 < g1 and w.x1 > g0 for w in ln))
    sides = [[w for w in ln if w.x1 <= g0] for ln in raw], [[w for w in ln if w.x0 >= g1] for ln in raw]
    for side in sides:
        parts = [len(p) for p in side if p]
        if len(parts) < 6 or sorted(parts)[len(parts) // 2] < 3:
            return None
    if spanning > 0.35 * len(raw):
        return None
    return g0, g1


def page_lines(page: Any, page_no: int) -> list[Line]:
    """Lines of one page in reading order, with embedded images as image lines."""
    raw = _cluster(page_words(page))
    images = [
        (float(im["x0"]), float(im["top"]), float(im["x1"]), float(im["bottom"]))
        for im in page.images
        if float(im["x1"]) - float(im["x0"]) >= 40 and float(im["bottom"]) - float(im["top"]) >= 40
    ]
    gutter = _gutter(raw)
    lines: list[Line] = []
    if gutter is None:
        lines = [Line(page_no, 0, ws) for ws in raw]
        lines += [Line(page_no, 0, image_box=box) for box in images]
        lines.sort(key=lambda ln: ln.top)
    else:
        g0, g1 = gutter
        items: list[tuple[float, Line | None, Line | None, Line | None]] = []
        for ws in raw:
            if any(w.x0 < g1 and w.x1 > g0 for w in ws):
                items.append((min(w.top for w in ws), Line(page_no, 0, ws), None, None))
                continue
            left = [w for w in ws if w.x1 <= g0]
            right = [w for w in ws if w.x0 >= g1]
            items.append(
                (
                    min(w.top for w in ws),
                    None,
                    Line(page_no, 1, left) if left else None,
                    Line(page_no, 2, right) if right else None,
                )
            )
        for box in images:
            centre = (box[0] + box[2]) / 2
            if box[0] < g1 and box[2] > g0:
                items.append((box[1], Line(page_no, 0, image_box=box), None, None))
            elif centre < g0:
                items.append((box[1], None, Line(page_no, 1, image_box=box), None))
            else:
                items.append((box[1], None, None, Line(page_no, 2, image_box=box)))
        items.sort(key=lambda it: it[0])
        left_buf: list[Line] = []
        right_buf: list[Line] = []
        for _, full, left_line, right_line in items:
            if full is not None:
                lines += left_buf + right_buf + [full]
                left_buf, right_buf = [], []
                continue
            if left_line is not None:
                left_buf.append(left_line)
            if right_line is not None:
                right_buf.append(right_line)
        lines += left_buf + right_buf
    _set_column_edges(lines)
    return lines


def _set_column_edges(lines: list[Line]) -> None:
    """Left edge and usual right edge of each column, used for indents and short last lines."""
    by_col: dict[int, list[Line]] = {}
    for ln in lines:
        by_col.setdefault(ln.column, []).append(ln)
    for col_lines in by_col.values():
        text = [ln for ln in col_lines if not ln.image]
        if not text:
            continue
        left = min(ln.x0 for ln in text)
        rights = sorted(ln.x1 for ln in text)
        right = rights[min(len(rights) - 1, int(0.9 * len(rights)))]
        for ln in col_lines:
            ln.col_left, ln.col_right = left, max(right, ln.x1 if not ln.image else right)


# ---------------------------------------------------------------------------------------------------------------
# Running heads, footers and page numbers


def _zone(line: Line, height: float) -> bool:
    return line.bottom <= MARGIN_ZONE * height or line.top >= (1 - MARGIN_ZONE) * height


def _running_key(text: str) -> str:
    return re.sub(r"\s+", "", re.sub(r"\d+", "#", text.lower()))


def drop_running_lines(pages: list[list[Line]], heights: list[float]) -> list[list[Line]]:
    """Remove page numbers, and text repeated at the top or bottom of most pages."""
    counts: Counter[str] = Counter()
    for lines, height in zip(pages, heights, strict=True):
        counts.update({_running_key(ln.text) for ln in lines if not ln.image and _zone(ln, height)})
    n = len(pages)
    threshold = max(3, math.ceil(0.4 * n))
    repeated = {k for k, c in counts.items() if n >= 3 and c >= threshold}
    kept: list[list[Line]] = []
    for lines, height in zip(pages, heights, strict=True):
        kept.append(
            [
                ln
                for ln in lines
                if ln.image
                or not _zone(ln, height)
                or not (_PAGE_NUMBER.match(ln.text.strip()) or _running_key(ln.text) in repeated)
            ]
        )
    return kept
