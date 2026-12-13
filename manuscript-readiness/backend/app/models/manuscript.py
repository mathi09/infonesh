"""In-memory representation of a parsed manuscript.

Paragraph indices are stable for a given file, so issues can be anchored back to the
original .docx (Phase 5 Word comments).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Part = Literal["body", "table", "footnote", "endnote", "textbox"]


class TextRun(BaseModel):
    """A run of text with the formatting needed by the checks."""

    start: int
    text: str
    italic: bool = False
    superscript: bool = False


class Paragraph(BaseModel):
    """One paragraph in document order."""

    index: int
    text: str
    style_name: str = ""
    heading_level: int | None = None
    part: Part = "body"
    table_index: int | None = None
    has_image: bool = False
    is_list: bool = False
    bold_all: bool = False
    runs: list[TextRun] = Field(default_factory=list)
    page: int | None = None  # 1-based page of the paragraph's first line (PDF input only)

    def italic_coverage(self, start: int, end: int) -> bool:
        """True if every non-space character in [start, end) is italic."""
        for run in self.runs:
            r_start, r_end = run.start, run.start + len(run.text)
            lo, hi = max(start, r_start), min(end, r_end)
            if lo < hi and not run.italic and run.text[lo - r_start : hi - r_start].strip():
                return False
        return True


class TableBlock(BaseModel):
    """A Word table and the paragraph range of its cells."""

    table_index: int
    first_par: int
    last_par: int


class Section(BaseModel):
    """A detected section. end_par is exclusive."""

    kind: str
    label: str
    heading_par: int | None
    start_par: int
    end_par: int
    level: int = 1
    confidence: float = 1.0
    detected_by: Literal["style", "dictionary", "inline", "position", "user", "ai"] = "style"


class Citation(BaseModel):
    """An in-text citation (one cited work)."""

    kind: Literal["author_date", "numeric"]
    raw: str
    authors: list[str] = Field(default_factory=list)
    et_al: bool = False
    year: str | None = None
    year_suffix: str = ""
    numbers: list[int] = Field(default_factory=list)
    narrative: bool = False
    par_index: int
    start: int
    end: int


class ReferenceEntry(BaseModel):
    """One entry in the reference list: rules first, then GROBID (PDF) or AI for entries the rules cannot read."""

    index: int
    raw: str
    number: int | None = None
    authors: list[str] = Field(default_factory=list)
    author_count_known: bool = True
    et_al_in_list: bool = False
    year: str | None = None
    year_suffix: str = ""
    year_format: str = ""
    title: str | None = None
    source: str | None = None
    doi: str | None = None
    doi_format: str | None = None
    url: str | None = None
    type_guess: Literal["journal", "book", "chapter", "web", "preprint", "report", "thesis", "conference", "other"] = "other"
    par_index: int
    parse_confidence: float = 0.5
    # Phase 3 fields
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None  # first-last, abbreviated ranges expanded (319-40 -> 319-340)
    publisher: str | None = None
    edition: str | None = None
    parsed_by: Literal["rules", "ai", "grobid", "bibtex"] = "rules"
    prompt_version: str | None = None  # when parsed_by == "ai"


class FigTab(BaseModel):
    """A figure or table caption."""

    kind: Literal["figure", "table"]
    label: str
    number: int | None
    caption_par: int
    caption_text: str
    object_par: int | None = None


class DocProperties(BaseModel):
    """Metadata stored in the .docx package."""

    author: str = ""
    last_modified_by: str = ""
    title: str = ""
    subject: str = ""
    keywords: str = ""
    comments: str = ""
    category: str = ""
    company: str = ""
    manager: str = ""
    comment_authors: list[str] = Field(default_factory=list)
    revision_authors: list[str] = Field(default_factory=list)


class ParseNote(BaseModel):
    """Something the reader could not do, reported by the named rule module (LaTeX input)."""

    module: str
    code: str
    params: dict[str, str] = Field(default_factory=dict)
    par_index: int | None = None


class Manuscript(BaseModel):
    """A parsed manuscript."""

    id: str = ""
    language: str = "en"
    language_confidence: float = 0.0
    paragraphs: list[Paragraph] = Field(default_factory=list)
    tables: list[TableBlock] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    structure_confidence: float = 0.0
    citations: list[Citation] = Field(default_factory=list)
    citation_style_detected: Literal["author_date", "numeric", "unknown"] = "unknown"
    references: list[ReferenceEntry] = Field(default_factory=list)
    figures_tables: list[FigTab] = Field(default_factory=list)
    properties: DocProperties = Field(default_factory=DocProperties)
    word_counts: dict[str, int] = Field(default_factory=dict)
    title: str = ""
    keywords: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)
    parser_version: str = "1"
    source_format: Literal["docx", "pdf", "latex"] = "docx"
    parse_notes: list[ParseNote] = Field(default_factory=list)

    # ---- helpers -------------------------------------------------------
    def section_of(self, par_index: int) -> Section | None:
        """The innermost section containing a paragraph."""
        found = None
        for s in self.sections:
            inside = s.start_par <= par_index < s.end_par or s.heading_par == par_index
            if inside and (found is None or (s.end_par - s.start_par) <= (found.end_par - found.start_par)):
                found = s
        return found

    def sections_of_kind(self, kind: str) -> list[Section]:
        """All sections of a given kind."""
        return [s for s in self.sections if s.kind == kind]

    def has_kind(self, kind: str) -> bool:
        """True if a section of this kind was detected."""
        return any(s.kind == kind for s in self.sections)

    def pars_in(self, kind: str) -> list[Paragraph]:
        """Paragraphs inside sections of a kind (headings excluded)."""
        out: list[Paragraph] = []
        for s in self.sections_of_kind(kind):
            out.extend(p for p in self.paragraphs[s.start_par : s.end_par] if p.index != s.heading_par)
        return out

    def text_of(self, kind: str) -> str:
        """Joined text of sections of a kind."""
        return "\n".join(p.text for p in self.pars_in(kind))

    def excluded_pars(self, kinds: tuple[str, ...] = ("references",)) -> set[int]:
        """Indices of paragraphs belonging to the given kinds (and their headings)."""
        out: set[int] = set()
        for s in self.sections:
            if s.kind in kinds:
                out.update(range(s.start_par, s.end_par))
                if s.heading_par is not None:
                    out.add(s.heading_par)
        return out

    def heading_pars(self) -> set[int]:
        """Indices of all heading paragraphs."""
        return {s.heading_par for s in self.sections if s.heading_par is not None} | {
            p.index for p in self.paragraphs if p.heading_level is not None
        }
