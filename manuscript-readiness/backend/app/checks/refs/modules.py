"""B2 reference verification and B3 retraction check, as check modules.

The lookups themselves run once per review, before the checks (app.checks.refs.verify). These modules turn the
stored results into issues, so they follow the same run(manuscript, profile, settings) interface as every check.
Wording rule (Section 5 B6): never "fabricated"; a reference that is not found must be checked by the author.
"""

from __future__ import annotations

from typing import Any

from app.checks.base import CheckModule, make_issue
from app.models.issue import Certainty, EvidenceType, Issue
from app.models.manuscript import Manuscript, ReferenceEntry
from app.models.profile import JournalProfile
from app.models.refcheck import Candidate, ReferenceCheck
from app.models.settings import CheckSettings

# Reference types for which a missing database record is a strong signal: Crossref and OpenAlex cover almost all
# journal articles and conference papers with a DOI. Books, reports and web pages are often missing from both.
WELL_COVERED = {"journal", "conference"}


def _label(source: str | None) -> str:
    return {"crossref": "Crossref", "openalex": "OpenAlex"}.get(source or "", source or "")


def _record(rec: Candidate | None) -> str:
    if rec is None:
        return ""
    parts = [rec.title or "", f"({rec.year})" if rec.year else "", rec.container or ""]
    return " ".join(p for p in parts if p).strip()


def _paired(ms: Manuscript, settings: CheckSettings) -> list[tuple[ReferenceEntry, ReferenceCheck]]:
    v = settings.reference_verification
    if v is None or not v.available:
        return []
    by_index = {r.index: r for r in ms.references}
    return [(by_index[c.ref_index], c) for c in v.checks if c.ref_index in by_index]


def _tag(issues: list[Issue], entry: ReferenceEntry) -> list[Issue]:
    """Record the prompt version when the AI fallback read the entry the finding rests on."""
    if entry.parsed_by == "ai":
        for i in issues:
            i.prompt_version = entry.prompt_version
    return issues


class ReferenceVerificationCheck(CheckModule):
    """B2: each reference compared with Crossref, then OpenAlex (B4)."""

    code = "B2"
    journal_dependent = False

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        issues: list[Issue] = []
        for entry, c in _paired(ms, settings):
            issues += _tag(self._for_entry(ms, settings, entry, c), entry)
        return issues

    def _for_entry(self, ms: Manuscript, settings: CheckSettings, entry: ReferenceEntry, c: ReferenceCheck) -> list[Issue]:
        common: dict[str, Any] = {
            "par_index": entry.par_index,
            "evidence": EvidenceType.DATABASE,
            "certainty": Certainty.CHECK,
        }

        def issue(code: str, params: dict[str, Any], key: str | None = None) -> Issue:
            return make_issue(self.code, code, ms, settings, message_key=key, params=params, **common)

        if c.status == "not_found":
            code = "B2.not_found" if entry.type_guess in WELL_COVERED else "B2.not_found_other"
            key = {"not_registered": "B2.not_found_doi_unregistered", "different_work": "B2.not_found_doi_other_work"}
            params = {"reference": entry.raw[:160], "doi": entry.doi or "", "closest": _record(c.closest)}
            return [issue(code, params, key.get(c.doi_problem or "", "B2.not_found"))]
        if c.match is None:
            return []
        source = _label(c.found_in)
        out: list[Issue] = []
        if c.doi_problem or any(d.field == "doi" for d in c.differences):
            key_doi = "B2.doi_incorrect_unregistered" if c.doi_problem == "not_registered" else "B2.doi_incorrect"
            out.append(
                issue(
                    "B2.doi_incorrect", {"doi": entry.doi or "", "found_doi": c.match.doi or "", "source": source}, key_doi
                )
            )
        other = [d.model_dump() for d in c.differences if d.field != "doi"]
        if other:
            out.append(issue("B2.minor_mismatch", {"source": source, "differences": other, "record": _record(c.match)}))
        if not entry.doi and c.match.doi:
            out.append(issue("B2.doi_missing", {"found_doi": c.match.doi, "source": source}))
        return out


class RetractionCheck(CheckModule):
    """B3: cited works that were retracted or carry an expression of concern."""

    code = "B3"
    journal_dependent = False

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        issues: list[Issue] = []
        for entry, c in _paired(ms, settings):
            r = c.retraction
            if r is None or r.status == "corrected":
                continue
            wanted = "retraction" if r.status == "retracted" else "expression_of_concern"
            notice = next((n for n in r.notices if wanted in n.type), r.notices[0] if r.notices else None)
            via = "Retraction Watch" if notice and notice.source == "retraction-watch" else _label(r.source)
            key = f"B3.{r.status}"
            if r.status == "retracted" and not (notice and notice.notice_doi):
                key = "B3.retracted_no_notice"
            issues.append(
                make_issue(
                    self.code,
                    f"B3.{r.status}",
                    ms,
                    settings,
                    par_index=entry.par_index,
                    evidence=EvidenceType.DATABASE,
                    message_key=key,
                    params={
                        "reference": entry.raw[:160],
                        "notice": (notice.label or notice.type) if notice else "",
                        "date": (notice.date or "")[:10] if notice else "",
                        "notice_doi": (notice.notice_doi or "") if notice else "",
                        "via": via,
                    },
                )
            )
        return issues
