"""A13 cleaned copy: the manuscript with identifying metadata removed.

Removes core properties (author, last modified by), Company and Manager in app.xml, and replaces
comment and tracked-change author names with "Anonymous". The body text is not changed: names
in the text are reported by A13 for the author to remove.
"""

from __future__ import annotations

import io
import zipfile

from docx import Document
from lxml import etree

ANON = "Anonymous"
_ATTRS_TO_ANON = ("author",)
_ATTRS_TO_BLANK = ("initials", "userId", "providerId")


def _clean_xml(data: bytes) -> bytes:
    try:
        root = etree.fromstring(data)
    except etree.XMLSyntaxError:
        return data
    changed = False
    for el in root.iter():
        for attr in list(el.attrib):
            local = etree.QName(attr).localname
            if local in _ATTRS_TO_ANON:
                el.set(attr, ANON)
                changed = True
            elif local in _ATTRS_TO_BLANK:
                el.set(attr, "")
                changed = True
    if root.tag.endswith("}Properties"):
        for el in root:
            if etree.QName(el).localname in ("Company", "Manager") and el.text:
                el.text = ""
                changed = True
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if changed else data


def clean_docx(original: bytes) -> bytes:
    """Return a copy of the .docx with identifying metadata removed."""
    doc = Document(io.BytesIO(original))
    cp = doc.core_properties
    cp.author = ""
    cp.last_modified_by = ""
    buf = io.BytesIO()
    doc.save(buf)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".xml") and (item.filename.startswith("word/") or item.filename == "docProps/app.xml"):
                data = _clean_xml(data)
            zout.writestr(item, data)
    return out.getvalue()
