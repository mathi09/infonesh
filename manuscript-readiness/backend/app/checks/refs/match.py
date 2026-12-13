"""Comparing a parsed reference with database records: same work or not, and what differs."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from pydantic import BaseModel
from rapidfuzz import fuzz

from app.checks.refs.lookup import normalise_doi
from app.models.manuscript import ReferenceEntry
from app.models.refcheck import Candidate, Difference


def fold(text: str | None) -> str:
    """Lower case, accents removed, punctuation to spaces, single spaces."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"<[^>]+>", " ", t)  # Crossref titles can carry <i>...</i>
    t = re.sub(r"[^\w\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _no_article(text: str) -> str:
    """Drop a leading article: some records store "The processes of ..." as "processes of ..."."""
    return re.sub(r"^(the|a|an) ", "", text)


def title_similarity(ref_title: str | None, rec_title: str | None) -> float:
    """0-100. A reference that gives only the main title (subtitle left out) still counts as a match."""
    a, b = _no_article(fold(ref_title)), _no_article(fold(rec_title))
    if not a or not b:
        return 0.0
    score = fuzz.ratio(a, b)
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short.split()) >= 3 and long_.startswith(short + " "):
        score = max(score, 95.0)
    # "retracted ..." prefixes on retracted records
    if b.startswith("retracted ") and fuzz.ratio(a, b[len("retracted ") :]) > score:
        score = fuzz.ratio(a, b[len("retracted ") :])
    return float(score)


def same_author(ref_name: str, rec_names: list[str], positions: int = 1) -> bool:
    """The reference's first author appears among the record's first `positions` authors."""
    r = fold(ref_name)
    if not r:
        return False
    for name in rec_names[:positions]:
        n = fold(name)
        if n and (n == r or n.split()[-1] == r.split()[-1] or fuzz.ratio(n, r) >= 90):
            return True
    return False


def year_gap(ref_year: str | None, rec_years: list[int]) -> int | None:
    """Smallest difference between the reference year and any date on the record; None when unknown."""
    if not ref_year or not ref_year.isdigit() or not rec_years:
        return None
    return min(abs(int(ref_year) - y) for y in rec_years)


def container_matches(ref_source: str | None, rec_container: str | None) -> bool | None:
    """True when the journal names agree, allowing standard abbreviations (MIS Q, Acad Manage Rev)."""
    a, b = fold(ref_source), fold(rec_container)
    if not a or not b:
        return None
    if fuzz.ratio(a, b) >= 80 or a in b or b in a:
        return True
    stop = {"of", "and", "the", "for", "in", "on", "de", "la", "dan"}
    abbrev = [w for w in a.split() if w not in stop]
    full = [w for w in b.split() if w not in stop]
    i = 0
    for word in full:
        if i < len(abbrev) and word.startswith(abbrev[i][: max(1, len(abbrev[i]))]):
            i += 1
    if i == len(abbrev) and abbrev:
        return True
    initials = "".join(w[0] for w in full)
    return a.replace(" ", "") == initials


def _first_page(pages: str | None) -> str | None:
    if not pages:
        return None
    m = re.match(r"\s*([A-Za-z]?\d+)", pages)
    return m.group(1).lower() if m else None


class Comparison(BaseModel):
    title: float
    first_author: bool | None  # None when the reference or the record has no authors
    author_listed: bool
    year_gap: int | None
    same_work: bool
    differences: list[Difference]


def compare(entry: ReferenceEntry, rec: Candidate, cfg: dict[str, Any], by_doi: bool) -> Comparison:
    """Decide whether the record is the cited work, and list the differences."""
    t = title_similarity(entry.title, rec.title)
    ref_first = entry.authors[0] if entry.authors else ""
    first = same_author(ref_first, rec.authors, 1) if ref_first and rec.authors else None
    listed = same_author(ref_first, rec.authors, 5) if ref_first and rec.authors else False
    gap = year_gap(entry.year, rec.years)
    tol = int(cfg.get("year_tolerance", 1))
    if by_doi:
        same = t >= float(cfg.get("title_doi_record", 70)) or (bool(first) and gap == 0)
    else:
        strong = t >= float(cfg.get("title_match", 90))
        author_ok = bool(first or listed) or (first is None and not entry.authors)
        year_ok = gap is None or gap <= tol
        same = strong and author_ok and year_ok
    diffs: list[Difference] = []
    if same:
        if t < float(cfg.get("title_same", 95)) and entry.title and rec.title:
            diffs.append(Difference(field="title", reference=entry.title, database=rec.title))
        year_differs = gap is not None and gap > 0 and entry.year and int(entry.year) not in rec.years
        if year_differs and (gap > tol or rec.source == "crossref"):  # type: ignore[operator]
            diffs.append(Difference(field="year", reference=entry.year, database=", ".join(str(y) for y in rec.years)))
        if first is False and rec.authors:
            diffs.append(Difference(field="first_author", reference=ref_first, database=rec.authors[0]))
        if container_matches(entry.source, rec.container) is False:
            diffs.append(Difference(field="source", reference=entry.source, database=rec.container))
        if entry.volume and rec.volume and entry.volume.strip() != rec.volume.strip():
            diffs.append(Difference(field="volume", reference=entry.volume, database=rec.volume))
        if entry.issue and rec.issue and fold(entry.issue) != fold(rec.issue):
            diffs.append(Difference(field="issue", reference=entry.issue, database=rec.issue))
        fp_ref, fp_rec = _first_page(entry.pages), _first_page(rec.pages)
        if fp_ref and fp_rec and fp_ref != fp_rec:
            diffs.append(Difference(field="first_page", reference=entry.pages, database=rec.pages))
        if entry.doi and rec.doi and normalise_doi(entry.doi) != rec.doi:
            diffs.append(Difference(field="doi", reference=entry.doi, database=rec.doi))
    return Comparison(title=t, first_author=first, author_listed=listed, year_gap=gap, same_work=same, differences=diffs)


def best_match(
    entry: ReferenceEntry, candidates: list[Candidate], cfg: dict[str, Any]
) -> tuple[Candidate | None, Comparison | None, Candidate | None]:
    """(matching record, its comparison, closest non-matching record for information)."""
    scored = [(c, compare(entry, c, cfg, by_doi=False)) for c in candidates]
    matches = [(c, cmp) for c, cmp in scored if cmp.same_work]
    if matches:
        c, cmp = max(matches, key=lambda x: (x[1].title, -len(x[1].differences)))
        return c, cmp, None
    closest = max(scored, key=lambda x: x[1].title, default=(None, None))[0]
    if closest is not None and compare(entry, closest, cfg, by_doi=False).title < 60:
        closest = None
    return None, None, closest
