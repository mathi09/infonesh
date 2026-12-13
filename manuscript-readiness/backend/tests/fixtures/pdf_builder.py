"""A tiny PDF writer for tests: placed text in the standard Helvetica fonts, images, metadata and comments.

Only what the PDF reader tests need. Text widths come from pdfminer's built-in metrics for the standard
fonts, so word wrapping here matches what the reader measures.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass, field

from pdfminer.fontmetrics import FONT_METRICS

FONTS = {"F1": "Helvetica", "F2": "Helvetica-Bold", "F3": "Helvetica-Oblique"}


def text_width(text: str, size: float, font: str = "F1") -> float:
    """Width of a string in points."""
    widths = FONT_METRICS[FONTS[font]][1]
    return sum(widths.get(c, 556) for c in text) * size / 1000.0


def _literal(text: str) -> str:
    out = []
    for b in text.encode("cp1252"):
        ch = chr(b)
        if ch in "()\\":
            out.append("\\" + ch)
        elif 32 <= b < 127:
            out.append(ch)
        else:
            out.append(f"\\{b:03o}")
    return "(" + "".join(out) + ")"


@dataclass
class Page:
    """One page. y is measured from the top of the page, like pdfplumber reports it."""

    width: float = 595.0
    height: float = 842.0
    ops: list[str] = field(default_factory=list)
    images: int = 0
    annots: list[tuple[str, str]] = field(default_factory=list)

    def text(self, x: float, y_top: float, text: str, size: float = 11.0, font: str = "F1") -> float:
        """Draw one line. Returns its width."""
        baseline = self.height - y_top - 0.8 * size
        self.ops.append(f"BT /{font} {size:g} Tf {x:.2f} {baseline:.2f} Td {_literal(text)} Tj ET")
        return text_width(text, size, font)

    def words(self, x: float, y_top: float, words: list[tuple[str, float, str]]) -> None:
        """Draw words in sequence on one line, each with its own size and font, separated by a space."""
        for word, size, font in words:
            w = self.text(x, y_top, word, size, font)
            x += w + text_width(" ", size, font)

    def paragraph(
        self,
        x: float,
        y_top: float,
        width: float,
        text: str,
        size: float = 11.0,
        font: str = "F1",
        leading: float = 14.0,
        first_indent: float = 0.0,
        hanging: float = 0.0,
    ) -> float:
        """Wrap and draw a left-aligned paragraph. Returns the y of the line after it."""
        line: list[str] = []
        y = y_top
        first = True

        def flush() -> None:
            nonlocal y, first, line
            offset = first_indent if first else hanging
            self.text(x + offset, y, " ".join(line), size, font)
            y += leading
            first = False
            line = []

        for word in text.split():
            offset = first_indent if first else hanging
            if line and text_width(" ".join([*line, word]), size, font) > width - offset:
                flush()
            line.append(word)
        if line:
            flush()
        return y

    def image(self, x: float, y_top: float, w: float, h: float) -> None:
        """Place a small grey image scaled to w by h points."""
        self.images += 1
        bottom = self.height - y_top - h
        self.ops.append(f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {bottom:.2f} cm /Im{self.images} Do Q")

    def comment(self, author: str, contents: str) -> None:
        """A sticky-note comment with an author name."""
        self.annots.append((author, contents))


@dataclass
class PdfDoc:
    """A document of pages, with optional document information and XMP metadata."""

    pages: list[Page] = field(default_factory=list)
    info: dict[str, str] = field(default_factory=dict)
    xmp_creators: list[str] = field(default_factory=list)

    def new_page(self) -> Page:
        page = Page()
        self.pages.append(page)
        return page

    def build(self) -> bytes:
        objects: list[bytes] = []

        def add(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        font_ids = {
            name: add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} /Encoding /WinAnsiEncoding >>".encode())
            for name, base in FONTS.items()
        }
        pixels = zlib.compress(b"\x80")
        image_id = add(
            b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8"
            + f" /Filter /FlateDecode /Length {len(pixels)} >>\nstream\n".encode()
            + pixels
            + b"\nendstream"
        )
        pages_id = len(objects) + 1
        objects.append(b"")  # placeholder for the page tree
        kids = []
        for page in self.pages:
            content = "\n".join(page.ops).encode("latin-1")
            content_id = add(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")
            annot_ids = [
                add(
                    f"<< /Type /Annot /Subtype /Text /Rect [20 20 40 40] /T {_literal(a)} /Contents {_literal(c)} >>".encode(
                        "latin-1"
                    )
                )
                for a, c in page.annots
            ]
            fonts = " ".join(f"/{n} {i} 0 R" for n, i in font_ids.items())
            xobjects = " ".join(f"/Im{i} {image_id} 0 R" for i in range(1, page.images + 1))
            annots = f" /Annots [{' '.join(f'{i} 0 R' for i in annot_ids)}]" if annot_ids else ""
            kids.append(
                add(
                    (
                        f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {page.width:g} {page.height:g}]"
                        f" /Resources << /Font << {fonts} >> /XObject << {xobjects} >> >>"
                        f" /Contents {content_id} 0 R{annots} >>"
                    ).encode()
                )
            )
        objects[pages_id - 1] = (
            f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
        )
        catalog_extra = ""
        if self.xmp_creators:
            items = "".join(f"<rdf:li>{c}</rdf:li>" for c in self.xmp_creators)
            xmp = (
                '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
                '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
                f"<dc:creator><rdf:Seq>{items}</rdf:Seq></dc:creator>"
                '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
            ).encode()
            meta_id = add(
                f"<< /Type /Metadata /Subtype /XML /Length {len(xmp)} >>\nstream\n".encode() + xmp + b"\nendstream"
            )
            catalog_extra = f" /Metadata {meta_id} 0 R"
        catalog_id = add(f"<< /Type /Catalog /Pages {pages_id} 0 R{catalog_extra} >>".encode())
        info_id = None
        if self.info:
            entries = " ".join(f"/{k} {_literal(v)}" for k, v in self.info.items())
            info_id = add(f"<< {entries} >>".encode("latin-1"))

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
        out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
        trailer = f"<< /Size {len(objects) + 1} /Root {catalog_id} 0 R"
        if info_id:
            trailer += f" /Info {info_id} 0 R"
        out += f"trailer\n{trailer} >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)
