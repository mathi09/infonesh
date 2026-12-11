"""Reference statistics (A7), shared by the A7 check and the report builder."""

from __future__ import annotations

from collections import Counter
from typing import Any

from rapidfuzz import fuzz

from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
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
    types = Counter(TYPE_GROUPS[r.type_guess] for r in refs)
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
        "type_method": "rule-based guess from the reference text (Phase 3 improves this)",
    }
