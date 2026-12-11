"""Journal Profile (Section 6 of the specification).

Every value is optional. An empty value means "Not provided" (manual) or "Not stated in the
journal's guidelines" (extracted, Phase 2). The system never substitutes a default.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]


class IndexingEntry(BaseModel):
    index: str
    status: str | None = None
    evidence_source: str | None = None
    date_checked: date | None = None


class WordLimit(BaseModel):
    """Word limit and what counts towards it. A None flag means the rule is not known."""

    min: int | None = None
    max: int | None = None
    counts_references: bool | None = None
    counts_tables: bool | None = None
    counts_abstract: bool | None = None
    counts_appendices: bool | None = None
    counts_captions: bool | None = None
    counts_footnotes: bool | None = None
    counts_declarations: bool | None = None


class TitleRule(BaseModel):
    max_words: int | None = None
    max_characters: int | None = None


class AbstractRule(BaseModel):
    max_words: int | None = None
    structured: bool | None = None
    required_headings: list[str] = Field(default_factory=list)


class KeywordsRule(BaseModel):
    min: int | None = None
    max: int | None = None


class HighlightsRule(BaseModel):
    required: bool | None = None
    min_items: int | None = None
    max_items: int | None = None
    max_characters_each: int | None = None


class OpenAccess(BaseModel):
    is_oa: bool | None = None
    in_doaj: bool | None = None
    apc_note: str | None = None


class Metric(BaseModel):
    name: str
    value: str
    year: int | None = None
    source: str | None = None
    retrieved_at: datetime | None = None


class SourcePage(BaseModel):
    url: str
    page_type: str | None = None
    retrieved_at: datetime | None = None
    content_hash: str | None = None
    access_status: str | None = None
    found_by: str | None = None  # doaj | adapter:<id> | crawler | linked | manual_paste | manual_upload


class Provenance(BaseModel):
    """Where a profile value came from. Manual entries are user-confirmed (High)."""

    source_sentence: str | None = None
    url: str | None = None
    retrieved_at: datetime | None = None
    confidence: Confidence = "High"
    confirmed_by_user: bool = True
    method: Literal["manual", "auto_extracted", "template", "database"] = "manual"
    notes: list[str] = Field(default_factory=list)  # e.g. conflicting values found on different pages


class JournalProfile(BaseModel):
    """All fields of a target journal profile."""

    journal_name: str
    publisher: str | None = None
    issn_print: str | None = None
    issn_online: str | None = None
    homepage_url: str | None = None
    indexing: list[IndexingEntry] = Field(default_factory=list)
    article_types_accepted: list[str] = Field(default_factory=list)
    peer_review_type: Literal["single-blind", "double-blind", "open"] | None = None
    word_limit: WordLimit = Field(default_factory=WordLimit)
    title: TitleRule = Field(default_factory=TitleRule)
    abstract: AbstractRule = Field(default_factory=AbstractRule)
    keywords: KeywordsRule = Field(default_factory=KeywordsRule)
    highlights: HighlightsRule = Field(default_factory=HighlightsRule)
    graphical_abstract_required: bool | None = None
    required_sections: list[str] = Field(default_factory=list)
    required_declarations: list[str] = Field(default_factory=list)
    reference_style: str | None = None
    citation_type: Literal["author-date", "numeric"] | None = None
    spelling: Literal["US", "UK", "any"] | None = None
    ai_use_policy_text: str | None = None
    aims_and_scope_text: str | None = None
    other_rules: list[str] = Field(default_factory=list)
    open_access: OpenAccess = Field(default_factory=OpenAccess)
    metrics: list[Metric] = Field(default_factory=list)
    source_pages: list[SourcePage] = Field(default_factory=list)
    field_provenance: dict[str, Provenance] = Field(default_factory=dict)
    source_text: str | None = None
    last_verified_date: date | None = None
    verified_by: str | None = None
    template_name: str | None = None
    # Phase 2: how the connector built this version (outcome, adapter, indexing checks, extraction notes).
    connector: dict[str, Any] | None = None
    extraction: dict[str, Any] | None = None

    def provenance_for(self, field: str) -> Provenance:
        """Provenance of a field.

        Looks up the field, then its dotted parents ('abstract.max_words' -> 'abstract'). For a group
        such as 'highlights' whose parts have their own provenance, the weakest part is returned, so a
        check that relies on the whole group never shows more certainty than its least certain value.
        """
        parts = field.split(".")
        for i in range(len(parts), 0, -1):
            key = ".".join(parts[:i])
            if key in self.field_provenance:
                return self.field_provenance[key]
        children = [p for k, p in self.field_provenance.items() if k.startswith(field + ".")]
        if children:
            rank = {"Low": 0, "Medium": 1, "High": 2}
            return min(children, key=lambda p: (p.confirmed_by_user, rank.get(p.confidence, 0)))
        return Provenance()

    def is_confident(self, field: str) -> bool:
        """True when a value may drive a 'Fail': High confidence or confirmed by the user."""
        p = self.provenance_for(field)
        return p.confirmed_by_user or p.confidence == "High"
