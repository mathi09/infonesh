"""Results of reference verification (B2) and the retraction check (B3), shared by the checks, pipeline and report."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

RefStatus = Literal["verified", "minor_mismatch", "doi_missing", "not_found", "not_checked"]


class Update(BaseModel):
    """A notice that changes the status of a work (retraction, correction, expression of concern...)."""

    type: str
    label: str | None = None
    source: str | None = None  # retraction-watch | publisher | openalex
    date: str | None = None
    notice_doi: str | None = None


class Candidate(BaseModel):
    """A bibliographic record found in Crossref or OpenAlex, trimmed to what the comparison needs."""

    source: str  # crossref | openalex
    doi: str | None = None
    title: str | None = None
    authors: list[str] = Field(default_factory=list)  # family names, in order
    years: list[int] = Field(default_factory=list)  # every date the record gives (issued, print, online)
    container: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    type: str | None = None
    record_url: str | None = None
    updates: list[Update] = Field(default_factory=list)
    is_retracted: bool | None = None
    retrieved_at: str | None = None

    @property
    def year(self) -> int | None:
        return min(self.years) if self.years else None


class Difference(BaseModel):
    """One field where the reference and the database record disagree."""

    field: str  # title | year | first_author | source | volume | issue | first_page | doi
    reference: str | None
    database: str | None


class Retraction(BaseModel):
    """Status notices attached to the matched record."""

    status: Literal["retracted", "expression_of_concern", "corrected"]
    notices: list[Update] = Field(default_factory=list)
    source: str  # crossref (includes Retraction Watch data) | openalex


class ReferenceCheck(BaseModel):
    """The verification result for one reference."""

    ref_index: int
    status: RefStatus
    found_in: Literal["crossref", "openalex"] | None = None
    method: Literal["doi", "search"] | None = None
    match: Candidate | None = None
    closest: Candidate | None = None  # for not_found: the nearest record, shown for information only
    title_similarity: float | None = None
    differences: list[Difference] = Field(default_factory=list)
    doi_problem: Literal["not_registered", "different_work"] | None = None
    retraction: Retraction | None = None
    reason: str | None = None  # for not_checked: no_contact_email, unparsed, over_limit, crossref_rate_limited...
    checked_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))


class RefSnapshot(BaseModel):
    """The reference text as it stood when the run checked it, so the report can show which entry each result is for.

    Stored (encrypted) with the results and deleted with them when the manuscript is deleted.
    """

    index: int
    raw: str
    parsed_by: str = "rules"


class ReferenceVerification(BaseModel):
    """Everything B2 to B4 produced for one run. `available` is False when verification could not run at all."""

    available: bool = True
    reason: str | None = None  # why it could not run (no_contact_email, ...)
    checks: list[ReferenceCheck] = Field(default_factory=list)
    entries: list[RefSnapshot] = Field(default_factory=list)
    checked_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))

    def for_ref(self, index: int) -> ReferenceCheck | None:
        return next((c for c in self.checks if c.ref_index == index), None)
