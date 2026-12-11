"""The reference verification part of the report: one row per reference with its Crossref or OpenAlex result.

Every database value carries its source (Crossref, OpenAlex, Retraction Watch through Crossref), the record link and
the retrieval date. Wording for references that were not found follows the integrity rules: never "fabricated".
"""

from __future__ import annotations

import html
import re
from collections import Counter
from typing import Any

from app.core.i18n import t
from app.models.orm import ReviewRun
from app.models.refcheck import Candidate, ReferenceCheck, ReferenceVerification, Update

STATUSES = ("verified", "minor_mismatch", "doi_missing", "not_found", "not_checked")
RETRACTION_STATUSES = ("retracted", "expression_of_concern", "corrected")
_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
SOURCE_NAMES = {"crossref": "Crossref", "openalex": "OpenAlex", "retraction-watch": "Retraction Watch"}


def _source_name(source: str | None) -> str | None:
    return SOURCE_NAMES.get(source or "", source) if source else None


def _doi_url(doi: str | None) -> str | None:
    return f"https://doi.org/{doi}" if doi else None


def _display(text: str | None) -> str | None:
    """Database text for display: markup such as <i> removed and entities decoded (Crossref sometimes double-encodes
    them, as in "&amp;amp;"). The stored record is not changed."""
    if not text:
        return text
    out = _TAG.sub("", text)
    for _ in range(3):
        decoded = html.unescape(out)
        if decoded == out:
            break
        out = decoded
    return " ".join(out.split())


def _record(rec: Candidate | None) -> dict[str, Any] | None:
    if rec is None:
        return None
    return {
        "source": rec.source,
        "source_label": _source_name(rec.source),
        "title": _display(rec.title),
        "authors": [_display(a) for a in rec.authors[:3]],
        "more_authors": len(rec.authors) > 3,
        "year": rec.year,
        "container": _display(rec.container),
        "doi": rec.doi,
        "doi_url": _doi_url(rec.doi),
        "record_url": rec.record_url,
        "retrieved_at": rec.retrieved_at,
    }


def _notice(n: Update, lang: str) -> dict[str, Any]:
    return {
        "type": n.type,
        "label": n.label or n.type,
        "date": (n.date or "")[:10] or None,
        "notice_doi": n.notice_doi,
        "notice_url": _doi_url(n.notice_doi),
        "source_label": _source_name(n.source),
    }


def _summary(c: ReferenceCheck, lang: str) -> str:
    """One line in the report language saying what was found."""
    if c.status == "not_found":
        return t("refcheck.not_found_label", lang)
    if c.status == "not_checked":
        return t(f"refcheck.reason.{c.reason or 'failed'}", lang)
    where = t("refcheck.found_in_source", lang, source=_source_name(c.found_in) or "")
    method = t(f"refcheck.method.{c.method}", lang) if c.method else ""
    return f"{where} {method}".strip()


def _row(c: ReferenceCheck, raw: str | None, lang: str) -> dict[str, Any]:
    r = c.retraction
    suggested = c.match.doi if c.match and (c.status == "doi_missing" or c.doi_problem == "different_work") else None
    return {
        "ref_index": c.ref_index,
        "number": c.ref_index + 1,
        "reference": raw,
        "status": c.status,
        "status_label": t(f"refcheck.status.{c.status}", lang),
        "summary": _summary(c, lang),
        "found_in": c.found_in,
        "record": _record(c.match),
        "closest": _record(c.closest) if c.status == "not_found" else None,
        "differences": [
            {
                "field": d.field,
                "field_label": t(f"refcheck.field.{d.field}", lang),
                "reference": d.reference,
                "database": d.database,
            }
            for d in c.differences
        ],
        "doi_problem": c.doi_problem,
        "doi_problem_label": t(f"refcheck.doi_problem.{c.doi_problem}", lang) if c.doi_problem else None,
        "suggested_doi": suggested,
        "suggested_doi_url": _doi_url(suggested),
        "retraction": None
        if r is None
        else {
            "status": r.status,
            "status_label": t(f"refcheck.retraction.{r.status}", lang),
            "source_label": _source_name(r.source),
            "notices": [_notice(n, lang) for n in r.notices],
        },
        "checked_at": c.checked_at,
    }


def reference_section(run: ReviewRun, lang: str) -> dict[str, Any]:
    """Counts by result, counts by retraction status, and one row per reference."""
    base: dict[str, Any] = {
        "title": t("refcheck.title", lang),
        "intro": t("refcheck.intro", lang),
        "not_found_label": t("refcheck.not_found_label", lang),
        "status_labels": {s: t(f"refcheck.status.{s}", lang) for s in STATUSES},
        "retraction_labels": {s: t(f"refcheck.retraction.{s}", lang) for s in RETRACTION_STATUSES},
    }
    if run.reference_checks is None:
        key = "refcheck.unavailable.purged" if run.content_purged else "refcheck.unavailable.not_run"
        return {**base, "available": False, "reason": t(key, lang), "counts": {}, "retractions": {}, "rows": []}
    v = ReferenceVerification.model_validate(run.reference_checks)
    if not v.available:
        reason = t(f"refcheck.reason.{v.reason or 'failed'}", lang)
        return {**base, "available": False, "reason": reason, "counts": {}, "retractions": {}, "rows": []}
    raw = {e.index: e.raw for e in v.entries}
    rows = [_row(c, raw.get(c.ref_index), lang) for c in sorted(v.checks, key=lambda c: c.ref_index)]
    counts = Counter(c.status for c in v.checks)
    retractions = Counter(c.retraction.status for c in v.checks if c.retraction)
    return {
        **base,
        "available": True,
        "reason": None,
        "checked_at": v.checked_at,
        "counts": {s: counts.get(s, 0) for s in STATUSES},
        "retractions": {s: retractions.get(s, 0) for s in RETRACTION_STATUSES},
        "rows": rows,
    }
