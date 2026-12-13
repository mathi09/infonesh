"""Render an ExportDocument as a Word file (python-docx)."""

from __future__ import annotations

import io

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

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

GREY = RGBColor(0x5F, 0x5B, 0x55)
RED = RGBColor(0x9B, 0x1C, 0x1C)
DARK = RGBColor(0x22, 0x22, 0x22)


def _shade(cell: object, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()  # type: ignore[attr-defined]
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _set_cell_text(cell: object, text: str, bold: bool = False, size: float = 9) -> None:
    lines = text.split("\n") if text else [""]
    first = cell.paragraphs[0]  # type: ignore[attr-defined]
    for i, line in enumerate(lines):
        p = first if i == 0 else cell.add_paragraph()  # type: ignore[attr-defined]
        p.paragraph_format.space_after = Pt(1)
        run = p.add_run(line)
        run.bold = bold
        run.font.size = Pt(size)


def _para(doc: object, block: Para) -> None:
    p = doc.add_paragraph()  # type: ignore[attr-defined]
    run = p.add_run(block.text)
    fmt = p.paragraph_format
    if block.style == "small":
        run.font.size = Pt(8.5)
        run.font.color.rgb = GREY
    elif block.style == "note":
        run.font.size = Pt(9.5)
        run.font.color.rgb = GREY
        run.italic = True
    elif block.style == "warning":
        run.font.color.rgb = RED
        run.bold = True
    elif block.style == "quote":
        run.italic = True
        fmt.left_indent = Cm(0.8)
        run.font.color.rgb = DARK
    elif block.style == "issue_title":
        run.bold = True
        fmt.space_before = Pt(8)
        fmt.keep_with_next = True
    elif block.style == "label":
        run.bold = True
    fmt.space_after = Pt(3)


def _table(doc: object, block: Table, key_column: bool = False) -> None:
    cols = len(block.header)
    has_header = any(block.header)
    table = doc.add_table(rows=1 if has_header else 0, cols=cols)  # type: ignore[attr-defined]
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    if has_header:
        for i, h in enumerate(block.header):
            cell = table.rows[0].cells[i]
            _set_cell_text(cell, h, bold=True)
            _shade(cell, FILL["header"])
    for r, row in enumerate(block.rows):
        cells = table.add_row().cells
        for i in range(cols):
            text = row[i] if i < len(row) else ""
            _set_cell_text(cells[i], text, bold=key_column and i == 0)
            fill = block.fills[r][i] if block.fills and r < len(block.fills) and i < len(block.fills[r]) else None
            if fill:
                _shade(cells[i], fill)
    if block.widths:
        total = sum(block.widths)
        usable = 17.0  # cm on A4 with 2 cm margins
        table.autofit = False
        # Word reads the cell widths; LibreOffice and Google Docs read the table grid. Set both.
        for i, w in enumerate(block.widths[:cols]):
            table.columns[i].width = Cm(usable * w / total)
        for row in table.rows:
            for i, w in enumerate(block.widths[:cols]):
                row.cells[i].width = Cm(usable * w / total)
    doc.add_paragraph()  # type: ignore[attr-defined]


def render_docx(doc_model: ExportDocument) -> bytes:
    """The report as .docx bytes."""
    doc = Document()
    section = doc.sections[0]
    section.page_height, section.page_width = Cm(29.7), Cm(21.0)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(2))
    normal = doc.styles["Normal"]
    normal.font.size = Pt(10)
    doc.core_properties.title = f"{doc_model.title}: {doc_model.subtitle}"
    doc.core_properties.author = ""
    doc.core_properties.language = doc_model.lang

    doc.add_heading(doc_model.title, level=0)
    sub = doc.add_paragraph()
    sub_run = sub.add_run(doc_model.subtitle)
    sub_run.bold = True
    sub_run.font.size = Pt(13)
    for block in doc_model.blocks:
        if isinstance(block, Heading):
            doc.add_heading(block.text, level=min(max(block.level, 1), 3))
        elif isinstance(block, Para):
            _para(doc, block)
        elif isinstance(block, Bullets):
            for item in block.items:
                if item:
                    doc.add_paragraph(item, style="List Bullet")
        elif isinstance(block, KeyValues):
            _table(doc, Table(["", ""], [[k, v] for k, v in block.rows], None, [1, 3]), key_column=True)
        elif isinstance(block, Table):
            _table(doc, block)
        elif isinstance(block, PageBreak):
            doc.add_page_break()
    footer = section.footer.paragraphs[0]
    footer.text = doc_model.footer
    for run in footer.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = GREY
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
