"""Reads a .docx file into paragraphs with stable indices, run formatting and package metadata.

The file is read as XML only; macros or embedded objects are never executed. Paragraph order:
body paragraphs and table cells in document order, then footnotes, endnotes and text boxes.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from docx import Document
from lxml import etree

from app.models.manuscript import DocProperties, Paragraph, TableBlock, TextRun

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {
    "w": W,
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "ep": "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties",
}
_RUNS = etree.XPath(
    "./w:r | ./w:hyperlink/w:r | ./w:ins/w:r | ./w:smartTag/w:r | ./w:sdt/w:sdtContent/w:r"
    " | ./w:fldSimple/w:r | ./w:customXml/w:r | ./w:hyperlink/w:ins/w:r | ./w:ins/w:hyperlink/w:r",
    namespaces=NS,
)
_TEXTBOX_PARS = etree.XPath(".//w:txbxContent[not(ancestor::mc:Fallback)]/w:p", namespaces=NS)
_IMAGES = etree.XPath(".//w:drawing | .//w:pict", namespaces=NS)
_AUTHOR_ATTR = etree.XPath(".//*[@w:author]", namespaces=NS)


def _q(tag: str) -> str:
    return f"{{{W}}}{tag}"


def _on(el: etree._Element | None) -> bool | None:
    """Interpret an on/off property element such as <w:i/> or <w:i w:val="0"/>."""
    if el is None:
        return None
    val = el.get(_q("val"))
    return val not in ("0", "false", "off", "none")


@dataclass
class _StyleInfo:
    name: str = ""
    based_on: str | None = None
    italic: bool | None = None
    bold: bool | None = None
    superscript: bool | None = None
    outline_level: int | None = None


@dataclass
class _Styles:
    by_id: dict[str, _StyleInfo] = field(default_factory=dict)
    default_paragraph: str | None = None

    def resolve(self, style_id: str | None, attr: str) -> bool | int | None:
        seen: set[str] = set()
        while style_id and style_id in self.by_id and style_id not in seen:
            seen.add(style_id)
            info = self.by_id[style_id]
            value = getattr(info, attr)
            if value is not None:
                return value  # type: ignore[no-any-return]
            style_id = info.based_on
        return None

    def name(self, style_id: str | None) -> str:
        if style_id and style_id in self.by_id:
            return self.by_id[style_id].name
        return ""


def _read_styles(doc: object) -> _Styles:
    styles = _Styles()
    try:
        root = doc.styles.element  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001  # pragma: no cover - documents without styles
        return styles
    for st in root.iterfind(_q("style")):
        sid = st.get(_q("styleId"))
        if not sid:
            continue
        info = _StyleInfo()
        name_el = st.find(_q("name"))
        info.name = (name_el.get(_q("val")) if name_el is not None else sid) or sid
        based = st.find(_q("basedOn"))
        info.based_on = based.get(_q("val")) if based is not None else None
        rpr = st.find(_q("rPr"))
        if rpr is not None:
            info.italic = _on(rpr.find(_q("i")))
            info.bold = _on(rpr.find(_q("b")))
            va = rpr.find(_q("vertAlign"))
            if va is not None:
                info.superscript = va.get(_q("val")) == "superscript"
        ppr = st.find(_q("pPr"))
        if ppr is not None:
            ol = ppr.find(_q("outlineLvl"))
            if ol is not None and (ol.get(_q("val")) or "").isdigit():
                info.outline_level = int(ol.get(_q("val")))
        if st.get(_q("type")) == "paragraph" and st.get(_q("default")) in ("1", "true"):
            styles.default_paragraph = sid
        styles.by_id[sid] = info
    return styles


def _run_text(r: etree._Element) -> str:
    parts: list[str] = []
    for child in r:
        tag = etree.QName(child).localname
        if tag == "t":
            parts.append(child.text or "")
        elif tag in ("tab", "ptab"):
            parts.append("\t")
        elif tag in ("br", "cr"):
            parts.append("\n")
        elif tag == "noBreakHyphen":
            parts.append("-")
    return "".join(parts)


class _ParagraphBuilder:
    def __init__(self, styles: _Styles) -> None:
        self.styles = styles

    def build(self, p: etree._Element, index: int, part: str, table_index: int | None) -> Paragraph:
        ppr = p.find(_q("pPr"))
        pstyle_id = None
        is_list = False
        outline = None
        if ppr is not None:
            ps = ppr.find(_q("pStyle"))
            pstyle_id = ps.get(_q("val")) if ps is not None else None
            is_list = ppr.find(_q("numPr")) is not None
            ol = ppr.find(_q("outlineLvl"))
            if ol is not None and (ol.get(_q("val")) or "").isdigit():
                outline = int(ol.get(_q("val")))
        pstyle_id = pstyle_id or self.styles.default_paragraph
        style_name = self.styles.name(pstyle_id)
        runs: list[TextRun] = []
        pos = 0
        bold_flags: list[bool] = []
        for r in _RUNS(p):
            text = _run_text(r)
            if not text:
                continue
            rpr = r.find(_q("rPr"))
            rstyle_id = None
            direct_i = direct_b = direct_sup = None
            if rpr is not None:
                rs = rpr.find(_q("rStyle"))
                rstyle_id = rs.get(_q("val")) if rs is not None else None
                direct_i = _on(rpr.find(_q("i")))
                direct_b = _on(rpr.find(_q("b")))
                va = rpr.find(_q("vertAlign"))
                if va is not None:
                    direct_sup = va.get(_q("val")) == "superscript"
            italic = self._first(direct_i, rstyle_id, pstyle_id, "italic")
            bold = self._first(direct_b, rstyle_id, pstyle_id, "bold")
            sup = self._first(direct_sup, rstyle_id, pstyle_id, "superscript")
            runs.append(TextRun(start=pos, text=text, italic=bool(italic), superscript=bool(sup)))
            if text.strip():
                bold_flags.append(bool(bold))
            pos += len(text)
        text = "".join(r.text for r in runs)
        level = self._heading_level(style_name, outline, pstyle_id)
        return Paragraph(
            index=index,
            text=text,
            style_name=style_name,
            heading_level=level,
            part=part,  # type: ignore[arg-type]
            table_index=table_index,
            has_image=bool(_IMAGES(p)),
            is_list=is_list or "list" in style_name.lower(),
            bold_all=bool(bold_flags) and all(bold_flags),
            runs=runs,
        )

    def _first(self, direct: bool | None, rstyle: str | None, pstyle: str | None, attr: str) -> bool | None:
        if direct is not None:
            return direct
        value = self.styles.resolve(rstyle, attr)
        if value is not None:
            return bool(value)
        value = self.styles.resolve(pstyle, attr)
        return None if value is None else bool(value)

    def _heading_level(self, style_name: str, outline: int | None, pstyle_id: str | None) -> int | None:
        name = style_name.lower().strip()
        if name == "title":
            return 0
        if name.startswith("heading"):
            digits = "".join(c for c in name if c.isdigit())
            return int(digits) if digits else 1
        if outline is None:
            res = self.styles.resolve(pstyle_id, "outline_level")
            outline = int(res) if isinstance(res, int) and not isinstance(res, bool) else None
        if outline is not None and outline < 9:
            return outline + 1
        return None


@dataclass
class DocxContent:
    """Raw content read from a .docx package."""

    paragraphs: list[Paragraph]
    tables: list[TableBlock]
    properties: DocProperties


def _part_xml(doc: object, partname: str) -> etree._Element | None:
    package = doc.part.package  # type: ignore[attr-defined]
    for part in package.iter_parts():
        if str(part.partname) == partname:
            try:
                return etree.fromstring(part.blob)
            except etree.XMLSyntaxError:  # pragma: no cover - corrupt part
                return None
    return None


def read_docx(data: bytes) -> DocxContent:
    """Read paragraphs, tables and metadata from .docx bytes."""
    doc = Document(io.BytesIO(data))
    styles = _read_styles(doc)
    builder = _ParagraphBuilder(styles)
    paragraphs: list[Paragraph] = []
    tables: list[TableBlock] = []
    textbox_ps: list[etree._Element] = []

    def add(p: etree._Element, part: str, table_index: int | None = None) -> None:
        paragraphs.append(builder.build(p, len(paragraphs), part, table_index))
        textbox_ps.extend(_TEXTBOX_PARS(p))

    def walk(container: etree._Element, table_index: int | None = None) -> None:
        for child in container:
            tag = etree.QName(child).localname
            if tag == "p":
                add(child, "table" if table_index is not None else "body", table_index)
            elif tag == "tbl":
                idx = len(tables)
                tables.append(TableBlock(table_index=idx, first_par=len(paragraphs), last_par=len(paragraphs)))
                for tr in child.iterfind(_q("tr")):
                    for tc in tr.iterfind(_q("tc")):
                        walk(tc, idx)
                tables[idx].last_par = max(len(paragraphs) - 1, tables[idx].first_par)
            elif tag == "sdt":
                content = child.find(_q("sdtContent"))
                if content is not None:
                    walk(content, table_index)

    walk(doc.element.body)

    for partname, part_type, item in (
        ("/word/footnotes.xml", "footnote", "footnote"),
        ("/word/endnotes.xml", "endnote", "endnote"),
    ):
        root = _part_xml(doc, partname)
        if root is None:
            continue
        for note in root.iterfind(_q(item)):
            if note.get(_q("type")) in ("separator", "continuationSeparator", "continuationNotice"):
                continue
            for p in note.iter(_q("p")):
                paragraphs.append(builder.build(p, len(paragraphs), part_type, None))

    for p in textbox_ps:
        paragraphs.append(builder.build(p, len(paragraphs), "textbox", None))

    return DocxContent(paragraphs=paragraphs, tables=tables, properties=_read_properties(doc))


def _read_properties(doc: object) -> DocProperties:
    cp = doc.core_properties  # type: ignore[attr-defined]
    props = DocProperties(
        author=cp.author or "",
        last_modified_by=cp.last_modified_by or "",
        title=cp.title or "",
        subject=cp.subject or "",
        keywords=cp.keywords or "",
        comments=cp.comments or "",
        category=cp.category or "",
    )
    app = _part_xml(doc, "/docProps/app.xml")
    if app is not None:
        for tag in ("Company", "Manager"):
            el = app.find(f"{{{NS['ep']}}}{tag}")
            if el is not None and el.text:
                setattr(props, tag.lower(), el.text.strip())
    comments = _part_xml(doc, "/word/comments.xml")
    if comments is not None:
        props.comment_authors = sorted(
            {c.get(_q("author")) for c in comments.iterfind(_q("comment")) if c.get(_q("author"))}
        )
    body = doc.element.body  # type: ignore[attr-defined]
    props.revision_authors = sorted({el.get(_q("author")) for el in _AUTHOR_ATTR(body) if el.get(_q("author"))})
    return props
