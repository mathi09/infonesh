"""Verify each reference against Crossref, then OpenAlex (B2), and read its retraction status (B3).

Classification (Section 5 B2):
- verified        the database record matches the reference
- minor_mismatch  the same work, but some details differ (shown field by field)
- doi_missing     the same work; the reference has no DOI and the database has one (shown for the author to confirm)
- not_found       no matching record in Crossref or OpenAlex: the author must check this reference by hand
- not_checked     the lookup could not be completed (no contact email, timeout, rate limit, service error)

Never "fabricated" (B6). Only reference metadata leaves the server.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.checks.refs import lookup
from app.checks.refs.lookup import LookupFailed, normalise_doi
from app.checks.refs.match import Comparison, best_match, compare
from app.connectors.http import PoliteClient
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import ReferenceEntry
from app.models.refcheck import Candidate, ReferenceCheck, RefStatus, Retraction, Update

log = logging.getLogger(__name__)


def _retraction(rec: Candidate, refs_cfg: dict[str, Any]) -> Retraction | None:
    retract = set(refs_cfg.get("retraction_types") or [])
    concern = set(refs_cfg.get("concern_types") or [])
    correct = set(refs_cfg.get("correction_types") or [])
    notices = [u for u in rec.updates if u.type in retract | concern | correct]
    if rec.is_retracted and not any(u.type in retract for u in notices):
        notices.append(Update(type="retraction", label="Retracted", source="openalex"))
    if not notices:
        return None
    kinds = {u.type for u in notices}
    status: Literal["retracted", "expression_of_concern", "corrected"]
    if kinds & retract:
        status = "retracted"
    elif kinds & concern:
        status = "expression_of_concern"
    else:
        status = "corrected"
    return Retraction(status=status, notices=notices, source=rec.source)


def _classify(entry: ReferenceEntry, rec: Candidate, cmp: Comparison) -> RefStatus:
    if cmp.differences:
        return "minor_mismatch"
    if not entry.doi and rec.doi:
        return "doi_missing"
    return "verified"


class Verifier:
    """Looks up references one by one. Reuses cached answers (api_cache) for `cache_days`."""

    def __init__(self, client: PoliteClient, db: Session | None, config: ConfigBundle):
        self.client, self.db = client, db
        self.refs_cfg: dict[str, Any] = config.get("references", {}) or {}
        self.cfg: dict[str, Any] = self.refs_cfg.get("verification", {}) or {}
        self.max_age = timedelta(days=float(self.cfg.get("cache_days", 7)))
        self.rows = int(self.cfg.get("candidates", 5))

    def _result(self, entry: ReferenceEntry, rec: Candidate, cmp: Comparison, method: str, **extra: Any) -> ReferenceCheck:
        return ReferenceCheck(
            ref_index=entry.index,
            status=_classify(entry, rec, cmp),
            found_in=rec.source,  # type: ignore[arg-type]
            method=method,  # type: ignore[arg-type]
            match=rec,
            title_similarity=round(cmp.title, 1),
            differences=cmp.differences,
            retraction=_retraction(rec, self.refs_cfg),
            **extra,
        )

    def _search(self, entry: ReferenceEntry) -> tuple[Candidate | None, Comparison | None, Candidate | None]:
        found = lookup.crossref_search(self.client, self.db, entry, self.rows, self.max_age)
        rec, cmp, closest = best_match(entry, found, self.cfg)
        if rec is not None or not self.cfg.get("openalex_fallback", True):
            return rec, cmp, closest
        rec2, cmp2, closest2 = best_match(
            entry, lookup.openalex_search(self.client, self.db, entry, self.rows, self.max_age), self.cfg
        )
        return rec2, cmp2, closest or closest2

    def check(self, entry: ReferenceEntry) -> ReferenceCheck:
        """Verify one reference. Lookup failures give not_checked, never not_found."""
        try:
            return self._check(entry)
        except LookupFailed as exc:
            return ReferenceCheck(ref_index=entry.index, status="not_checked", reason=exc.reason)

    def _check(self, entry: ReferenceEntry) -> ReferenceCheck:
        doi = normalise_doi(entry.doi)
        doi_problem: Literal["not_registered", "different_work"] | None = None
        if doi:
            rec = lookup.crossref_by_doi(self.client, self.db, doi, self.max_age)
            if rec is None and self.cfg.get("openalex_fallback", True):
                rec = lookup.openalex_by_doi(self.client, self.db, doi, self.max_age)
            if rec is not None:
                cmp = compare(entry, rec, self.cfg, by_doi=True)
                if cmp.same_work:
                    return self._result(entry, rec, cmp, "doi")
                doi_problem = "different_work"
            else:
                doi_problem = "not_registered"
        if not entry.title and not entry.authors:
            return ReferenceCheck(ref_index=entry.index, status="not_checked", reason="unparsed", doi_problem=doi_problem)
        rec, cmp, closest = self._search(entry)
        if rec is not None and cmp is not None:
            return self._result(entry, rec, cmp, "search", doi_problem=doi_problem)
        return ReferenceCheck(ref_index=entry.index, status="not_found", closest=closest, doi_problem=doi_problem)


def verify_references(
    refs: list[ReferenceEntry],
    client: PoliteClient,
    db: Session | None,
    config: ConfigBundle,
    progress: Callable[[int, int], None] | None = None,
) -> list[ReferenceCheck]:
    """Verify up to `max_references` entries, reporting progress after each one."""
    v = Verifier(client, db, config)
    limit = int(v.cfg.get("max_references", 300))
    out: list[ReferenceCheck] = []
    todo = refs[:limit]
    for i, entry in enumerate(todo):
        out.append(v.check(entry))
        if progress:
            progress(i + 1, len(todo))
    for entry in refs[limit:]:
        out.append(ReferenceCheck(ref_index=entry.index, status="not_checked", reason="over_limit"))
    return out
