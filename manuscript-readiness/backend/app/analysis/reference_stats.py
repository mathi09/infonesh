"""Reference statistics (A7), shared by the A7 check and the report builder."""

from __future__ import annotations

from collections import Counter
from typing import Any

from rapidfuzz import fuzz

from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.refcheck import ReferenceCheck
from app.models.settings import CheckSettings
from app.parsing.text_utils import normalise

TYPE_GROUPS = {
    "journal": "journal_articles",
    "book": "books",
    "chapter": "books",
    "web": "web_sources",
    "preprint": "preprints",
    "conference": "other",
    "report": "other",
    "thesis": "other",
    "other": "other",
}


# Record types from Crossref and OpenAlex that map to one group without doubt. Other types (OpenAlex "article",
# which also covers conference papers; "dataset", "component", "other") keep the guess made from the reference text.
DATABASE_TYPE_GROUPS = {
    "crossref": {
        "journal-article": "journal_articles",
        "book": "books",
        "edited-book": "books",
        "monograph": "books",
        "reference-book": "books",
        "book-chapter": "books",
        "book-section": "books",
        "book-part": "books",
        "posted-content": "preprints",
        "proceedings-article": "other",
        "report": "other",
        "dissertation": "other",
    },
    "openalex": {
        "book": "books",
        "book-chapter": "books",
        "preprint": "preprints",
        "dissertation": "other",
        "report": "other",
    },
}
CONFIRMED = ("verified", "minor_mismatch", "doi_missing")


def database_type_group(check: ReferenceCheck | None) -> str | None:
    """The type group from the matched Crossref or OpenAlex record, when the match is confirmed and the type clear."""
    if check is None or check.status not in CONFIRMED or check.match is None or not check.match.type:
        return None
    return DATABASE_TYPE_GROUPS.get(check.match.source, {}).get(check.match.type)


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def is_self_citation(ref_authors: list[str], author_names: list[str]) -> bool:
    """True if a reference author matches one of the user's names (any token of the name)."""
    tokens = {t for name in author_names for t in normalise(name).split() if len(t) >= 3}
    fulls = {normalise(n) for n in author_names}
    for a in ref_authors:
        na = normalise(a)
        if na in fulls or na in tokens:
            return True
    return False


def compute_reference_stats(ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> dict[str, Any]:
    """Counts and shares. Windows are the N calendar years up to and including the current year."""
    refs = ms.references
    year_now = settings.current_year
    years = [int(r.year) for r in refs if r.year and r.year.isdigit()]
    windows = settings.config.get_path("thresholds:reference_stats.recent_windows", [5, 10])
    recent = {}
    for n in windows:
        start = year_now - int(n) + 1
        recent[str(n)] = {
            "from_year": start,
            "to_year": year_now,
            "count": sum(1 for y in years if start <= y <= year_now),
            "pct": _pct(sum(1 for y in years if start <= y <= year_now), len(years)),
        }
    verification = settings.reference_verification
    types: Counter[str] = Counter()
    from_database = 0
    for r in refs:
        group = database_type_group(verification.for_ref(r.index) if verification and verification.available else None)
        from_database += group is not None
        types[group or TYPE_GROUPS[r.type_guess]] += 1
    shares = {
        k: {"count": types.get(k, 0), "pct": _pct(types.get(k, 0), len(refs))}
        for k in ("journal_articles", "books", "web_sources", "preprints", "other")
    }
    self_count = (
        sum(1 for r in refs if is_self_citation(r.authors, settings.author_names)) if settings.author_names else None
    )
    target = None
    if profile and profile.journal_name:
        name = normalise(profile.journal_name)
        target = sum(1 for r in refs if r.source and fuzz.token_set_ratio(normalise(r.source), name) >= 90)
    return {
        "total": len(refs),
        "with_year": len(years),
        "recent": recent,
        "types": shares,
        "self_citations": None if self_count is None else {"count": self_count, "pct": _pct(self_count, len(refs))},
        "target_journal_references": target,
        "year_histogram": dict(sorted(Counter(years).items())),
        "type_source": {"database": from_database, "reference_text": len(refs) - from_database},
        "current_year": year_now,
    }
