"""Entry point: .docx or .pdf bytes -> Manuscript."""

from __future__ import annotations

from typing import Any

from app.core.language import detect_language
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.parsing.citations import extract_citations
from app.parsing.content import DocumentContent
from app.parsing.docx_reader import read_docx
from app.parsing.figures import extract_figures_tables
from app.parsing.pdf_reader import read_pdf
from app.parsing.references import extract_references
from app.parsing.structure import compute_word_counts, detect_structure

PARSER_VERSION = "1.2"


def sniff_format(data: bytes) -> str:
    """'pdf' or 'docx' from the file's first bytes, whatever its name says."""
    head = data[:1024]
    if b"%PDF-" in head:
        return "pdf"
    return "docx"


def parse_manuscript(
    data: bytes, config: ConfigBundle, overrides: list[dict[str, Any]] | None = None, manuscript_id: str = ""
) -> Manuscript:
    """Parse a .docx or .pdf manuscript into the shared Manuscript model."""
    if sniff_format(data) == "pdf":
        return _build(read_pdf(data), "pdf", config, overrides, manuscript_id)
    return parse_docx(data, config, overrides, manuscript_id)


def parse_docx(
    data: bytes, config: ConfigBundle, overrides: list[dict[str, Any]] | None = None, manuscript_id: str = ""
) -> Manuscript:
    """Parse a .docx manuscript into the shared Manuscript model."""
    return _build(read_docx(data), "docx", config, overrides, manuscript_id)


def _build(
    content: DocumentContent,
    source_format: str,
    config: ConfigBundle,
    overrides: list[dict[str, Any]] | None,
    manuscript_id: str,
) -> Manuscript:
    ms = Manuscript(
        id=manuscript_id,
        paragraphs=content.paragraphs,
        tables=content.tables,
        properties=content.properties,
        parser_version=PARSER_VERSION,
        source_format=source_format,
    )
    body_text = "\n".join(p.text for p in ms.paragraphs if p.part in ("body", "table"))
    ms.language, ms.language_confidence = detect_language(body_text)
    detect_structure(ms, config["headings"], overrides)
    extract_references(ms)
    extract_citations(ms)
    extract_figures_tables(ms)
    compute_word_counts(ms, set(config["headings"].get("declaration_kinds") or []))
    return ms
