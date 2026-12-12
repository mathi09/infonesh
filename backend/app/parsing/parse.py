"""Entry point: .docx, .pdf or LaTeX bytes -> Manuscript."""

from __future__ import annotations

from typing import Any

from app.core.language import detect_language
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.parsing.citations import extract_citations
from app.parsing.content import DocumentContent
from app.parsing.docx_reader import read_docx
from app.parsing.figures import extract_figures_tables
from app.parsing.formats import sniff_format
from app.parsing.latex_reader import LatexDocument, read_latex
from app.parsing.pdf_reader import read_pdf
from app.parsing.references import extract_references
from app.parsing.structure import compute_word_counts, detect_structure

PARSER_VERSION = "1.3"


def parse_manuscript(
    data: bytes, config: ConfigBundle, overrides: list[dict[str, Any]] | None = None, manuscript_id: str = ""
) -> Manuscript:
    """Parse a .docx, .pdf or LaTeX (.tex or project .zip) manuscript into the shared Manuscript model."""
    fmt = sniff_format(data)
    if fmt == "pdf":
        return _build(read_pdf(data), "pdf", config, overrides, manuscript_id)
    if fmt == "latex":
        doc = read_latex(data)
        return _build(doc.content, "latex", config, overrides, manuscript_id, latex=doc)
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
    latex: LatexDocument | None = None,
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
    if latex is not None:
        apply_latex(ms, latex)
    extract_citations(ms)
    extract_figures_tables(ms)
    compute_word_counts(ms, set(config["headings"].get("declaration_kinds") or []))
    return ms


def apply_latex(ms: Manuscript, doc: LatexDocument) -> None:
    """Fields from the .bib file replace the re-parse of the written-out entries; parse notes are kept."""
    ms.parse_notes = list(doc.notes)
    for entry in ms.references:
        f = doc.reference_fields.get(entry.par_index)
        if not f:
            continue
        entry.authors = list(f["authors"])
        entry.et_al_in_list = bool(f["et_al_in_list"])
        entry.author_count_known = True
        entry.year = f.get("year")
        entry.year_suffix = f.get("year_suffix") or ""
        for key in ("title", "source", "volume", "issue", "pages", "publisher", "edition", "doi", "url"):
            setattr(entry, key, f.get(key))
        entry.doi_format = "https_doi_org" if entry.doi else None
        entry.type_guess = f["type_guess"]
        entry.parsed_by = "bibtex"
        entry.parse_confidence = 1.0
