"""Turn fetched guideline pages and documents into plain text that keeps section headings.

HTML: trafilatura (main content only, headings kept as Markdown '#'). PDF: pdfplumber. Word: python-docx.
Links are read separately with lxml so the crawler can follow them.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlparse

from lxml import html as lxml_html

from app.core.logging import get_logger

log = get_logger(__name__)

PDF_TYPES = {"application/pdf"}
DOCX_TYPES = {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


@dataclass
class Link:
    url: str
    text: str


@dataclass
class ExtractedPage:
    title: str | None
    text: str  # Markdown-like text with '#' headings
    links: list[Link]
    kind: str  # html | pdf | docx

    @property
    def word_count(self) -> int:
        return len(self.text.split())


def _clean(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def html_title(html: str) -> str | None:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.DOTALL | re.IGNORECASE)
    if not m:
        return None
    from html import unescape

    return re.sub(r"\s+", " ", unescape(m.group(1))).strip() or None


def extract_links(html: str, base_url: str) -> list[Link]:
    """All http(s) links on the page with their visible text (fragments removed)."""
    try:
        doc = lxml_html.fromstring(html)
    except (ValueError, lxml_html.etree.ParserError):
        return []
    out: list[Link] = []
    seen: set[str] = set()
    for a in doc.iter("a"):
        href = (a.get("href") or "").strip()
        if not href or href.startswith(("mailto:", "javascript:", "tel:", "#")):
            continue
        url = urldefrag(urljoin(base_url, href))[0]
        if urlparse(url).scheme not in ("http", "https") or url in seen:
            continue
        seen.add(url)
        text = re.sub(r"\s+", " ", a.text_content() or "").strip() or (a.get("title") or a.get("aria-label") or "")
        out.append(Link(url, text[:200]))
    return out


def extract_html(html: str, url: str) -> ExtractedPage:
    """Main content of a web page as text with headings."""
    import trafilatura

    text = (
        trafilatura.extract(
            html,
            url=url,
            output_format="markdown",
            include_formatting=True,
            include_links=False,
            include_tables=True,
            include_comments=False,
            favor_recall=True,
        )
        or ""
    )
    return ExtractedPage(html_title(html), _clean(text), extract_links(html, url), "html")


def extract_pdf(data: bytes) -> ExtractedPage:
    """Text of a PDF guideline file, page by page."""
    import pdfplumber

    parts: list[str] = []
    title = None
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        title = (pdf.metadata or {}).get("Title") or None
        for page in pdf.pages[:80]:
            parts.append(page.extract_text() or "")
    return ExtractedPage(title, _clean("\n\n".join(parts)), [], "pdf")


def extract_docx(data: bytes) -> ExtractedPage:
    """Text of a Word guideline or template file, with headings marked."""
    import docx

    d = docx.Document(io.BytesIO(data))
    lines: list[str] = []
    for p in d.paragraphs:
        text = p.text.strip()
        if not text:
            continue
        style = (p.style.name if p.style is not None else "") or ""
        m = re.match(r"Heading (\d)", style)
        lines.append(f"{'#' * int(m.group(1))} {text}" if m else text)
    title = d.core_properties.title or None
    return ExtractedPage(title, _clean("\n\n".join(lines)), [], "docx")


def extract(body: bytes, content_type: str | None, url: str) -> ExtractedPage:
    """Dispatch on content type (falling back to the URL extension)."""
    ctype = (content_type or "").lower()
    path = urlparse(url).path.lower()
    if ctype in PDF_TYPES or path.endswith(".pdf") or body[:5] == b"%PDF-":
        return extract_pdf(body)
    if ctype in DOCX_TYPES or path.endswith(".docx"):
        return extract_docx(body)
    return extract_html(body.decode("utf-8", errors="replace"), url)


def split_sentences(text: str) -> list[str]:
    """Sentences and list items of extracted text (used to check that a quoted source sentence exists)."""
    out: list[str] = []
    for line in text.splitlines():
        line = line.strip().lstrip("#*->|").strip()
        if not line:
            continue
        out.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])", line) if s.strip())
    return out
