"""Render an ExportDocument as a PDF file (reportlab).

A TrueType font is needed for characters outside Latin-1 (the Golden Thread symbols, check boxes, curly quotes).
DejaVu Sans is looked up in PDF_FONT_DIR and the folders in config/exports.yaml. Without it the built-in Helvetica is
used, and characters it cannot draw are replaced with plain equivalents.
"""

from __future__ import annotations

import io
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from reportlab.platypus import (
    PageBreak as RLPageBreak,
)
from reportlab.platypus import Table as RLTable

from app.reports.export_document import (
    FILL,
    Bullets,
    ExportDocument,
    Heading,
    KeyValues,
    PageBreak,
    Para,
    Table,
)

FALLBACK_CHARS = {"☑": "[x]", "☐": "[ ]", "✓": "+", "✕": "x", "→": "->", "⇢": "->", "·": "-", "“": '"', "”": '"',
                  "‘": "'", "’": "'", "–": "-", "—": "-", "…": "..."}  # fmt: skip


@lru_cache(maxsize=4)
def register_fonts(font_dirs: tuple[str, ...], regular: str, bold: str, italic: str) -> tuple[str, str, str, bool]:
    """Register the TrueType font family; return (regular, bold, italic, unicode_ok)."""
    dirs = [os.environ.get("PDF_FONT_DIR", ""), *font_dirs]
    for d in dirs:
        if not d:
            continue
        base = Path(d)
        files = [base / regular, base / bold, base / italic]
        if all(f.is_file() for f in files):
            try:
                pdfmetrics.registerFont(TTFont("Report", str(files[0])))
                pdfmetrics.registerFont(TTFont("Report-Bold", str(files[1])))
                pdfmetrics.registerFont(TTFont("Report-Italic", str(files[2])))
                pdfmetrics.registerFontFamily("Report", normal="Report", bold="Report-Bold", italic="Report-Italic")
                return "Report", "Report-Bold", "Report-Italic", True
            except Exception:  # noqa: BLE001 - an unreadable font file falls back to Helvetica
                continue
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", False


class _Styles:
    def __init__(self, regular: str, bold: str, italic: str) -> None:
        base = {"fontName": regular, "fontSize": 9.5, "leading": 12.5, "alignment": TA_LEFT, "spaceAfter": 3}
        self.normal = ParagraphStyle("normal", **base)
        self.small = ParagraphStyle(
            "small", **{**base, "fontSize": 8, "leading": 10, "textColor": colors.HexColor("#5F5B55")}
        )
        self.note = ParagraphStyle("note", **{**base, "fontName": italic, "textColor": colors.HexColor("#5F5B55")})
        self.warning = ParagraphStyle("warning", **{**base, "fontName": bold, "textColor": colors.HexColor("#9B1C1C")})
        self.quote = ParagraphStyle(
            "quote",
            **{**base, "fontName": italic, "leftIndent": 14, "borderPadding": 0, "textColor": colors.HexColor("#222222")},
        )
        self.issue_title = ParagraphStyle("issue_title", **{**base, "fontName": bold, "spaceBefore": 7})
        self.label = ParagraphStyle("label", **{**base, "fontName": bold})
        self.cell = ParagraphStyle("cell", **{**base, "fontSize": 8, "leading": 10, "spaceAfter": 0})
        self.cell_bold = ParagraphStyle(
            "cell_bold", **{**base, "fontName": bold, "fontSize": 8, "leading": 10, "spaceAfter": 0}
        )
        self.title = ParagraphStyle("title", **{**base, "fontName": bold, "fontSize": 18, "leading": 22, "spaceAfter": 4})
        self.subtitle = ParagraphStyle(
            "subtitle", **{**base, "fontName": bold, "fontSize": 12, "leading": 15, "spaceAfter": 10}
        )
        self.h = {
            1: ParagraphStyle(
                "h1", **{**base, "fontName": bold, "fontSize": 13.5, "leading": 17, "spaceBefore": 12, "spaceAfter": 5}
            ),
            2: ParagraphStyle(
                "h2", **{**base, "fontName": bold, "fontSize": 11, "leading": 14, "spaceBefore": 8, "spaceAfter": 4}
            ),
            3: ParagraphStyle(
                "h3", **{**base, "fontName": bold, "fontSize": 10, "leading": 13, "spaceBefore": 6, "spaceAfter": 3}
            ),
        }


def _plain(value: str, unicode_ok: bool) -> str:
    """Text the font can draw: without a Unicode font, symbols become plain equivalents."""
    if not unicode_ok:
        for k, v in FALLBACK_CHARS.items():
            value = value.replace(k, v)
        value = value.encode("latin-1", "replace").decode("latin-1")
    return value.replace("\n", " ")


def _text(value: str, unicode_ok: bool) -> str:
    """Paragraph markup: escaped, with line breaks kept."""
    lines = [_plain(line, unicode_ok) for line in value.split("\n")]
    return "<br/>".join(escape(line) for line in lines)


def _table(block: Table, st: _Styles, unicode_ok: bool, width: float, key_column: bool = False) -> RLTable:
    cols = len(block.header)
    has_header = any(block.header)
    data: list[list[Any]] = []
    if has_header:
        data.append([Paragraph(_text(h, unicode_ok), st.cell_bold) for h in block.header])
    for row in block.rows:
        data.append(
            [
                Paragraph(
                    _text(row[i] if i < len(row) else "", unicode_ok), st.cell_bold if key_column and i == 0 else st.cell
                )
                for i in range(cols)
            ]
        )
    weights = block.widths or [1.0] * cols
    total = sum(weights[:cols])
    table = RLTable(data, colWidths=[width * w / total for w in weights[:cols]], repeatRows=1 if has_header else 0)
    cmds: list[tuple[Any, ...]] = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B9B4AB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if has_header:
        cmds.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + FILL["header"])))
    offset = 1 if has_header else 0
    for r, row_fills in enumerate(block.fills or []):
        for c, fill in enumerate(row_fills):
            if fill:
                cmds.append(("BACKGROUND", (c, r + offset), (c, r + offset), colors.HexColor("#" + fill)))
    table.setStyle(TableStyle(cmds))
    return table


def render_pdf(doc_model: ExportDocument, config: dict[str, Any]) -> bytes:
    """The report as PDF bytes."""
    cfg = config or {}
    regular, bold, italic, unicode_ok = register_fonts(
        tuple(cfg.get("font_dirs") or ()),
        cfg.get("regular", "DejaVuSans.ttf"),
        cfg.get("bold", "DejaVuSans-Bold.ttf"),
        cfg.get("italic", "DejaVuSans-Oblique.ttf"),
    )
    st = _Styles(regular, bold, italic)
    page = LETTER if str(cfg.get("page_size", "A4")).upper() == "LETTER" else A4
    buf = io.BytesIO()
    margin = 1.8 * cm
    pdf = SimpleDocTemplate(
        buf,
        pagesize=page,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin + 0.4 * cm,
        title=f"{doc_model.title}: {doc_model.subtitle}",
        author="",
        lang=doc_model.lang,
    )
    width = page[0] - 2 * margin
    story: list[Any] = [
        Paragraph(_text(doc_model.title, unicode_ok), st.title),
        Paragraph(_text(doc_model.subtitle, unicode_ok), st.subtitle),
    ]
    pending_title: list[Any] = []
    for block in doc_model.blocks:
        if pending_title and not isinstance(block, Para):
            story.extend(pending_title)
            pending_title = []
        if isinstance(block, Heading):
            story.append(Paragraph(_text(block.text, unicode_ok), st.h[min(max(block.level, 1), 3)]))
        elif isinstance(block, Para):
            style = getattr(st, block.style, st.normal)
            para = Paragraph(_text(block.text, unicode_ok), style)
            if block.style == "issue_title":
                pending_title = [para]
                continue
            if pending_title:
                story.append(KeepTogether([*pending_title, para]))
                pending_title = []
            else:
                story.append(para)
        elif isinstance(block, Bullets):
            items = [ListItem(Paragraph(_text(i, unicode_ok), st.normal), leftIndent=12) for i in block.items if i]
            if items:
                story.append(ListFlowable(items, bulletType="bullet", start="-" if not unicode_ok else "•", leftIndent=12))
        elif isinstance(block, KeyValues):
            story.append(_table(Table(["", ""], [[k, v] for k, v in block.rows], None, [1, 3]), st, unicode_ok, width, True))
            story.append(Spacer(1, 6))
        elif isinstance(block, Table):
            story.append(_table(block, st, unicode_ok, width))
            story.append(Spacer(1, 6))
        elif isinstance(block, PageBreak):
            story.append(RLPageBreak())
    story.extend(pending_title)

    footer = _plain(doc_model.footer, unicode_ok)

    def on_page(canvas: Any, document: Any) -> None:
        canvas.saveState()
        canvas.setFont(regular, 7.5)
        canvas.setFillColor(colors.HexColor("#5F5B55"))
        canvas.drawString(margin, margin * 0.6, footer[:160])
        canvas.drawRightString(page[0] - margin, margin * 0.6, str(document.page))
        canvas.restoreState()

    pdf.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()
