"""Requests to Crossref and OpenAlex for one reference, and the trimmed records they return.

Verified against the live APIs and their documentation on 11 December 2026:
- Crossref REST API: GET /works/{doi} for one DOI; GET /works?query.bibliographic=... for a reference without a
  DOI. Retractions, withdrawals, corrections and expressions of concern appear on the cited work's record in
  `updated-by` (type: retraction, partial_retraction, withdrawal, removal, expression_of_concern, correction, ...;
  source: "retraction-watch" or "publisher"). The client adds `mailto` (Crossref's polite pool).
- OpenAlex: GET /works/doi:{doi} costs nothing; a title search (filter=title.search:...) costs $0.001.
  Without a key the free allowance is $0.10 a day per IP address; a free key (OPENALEX_API_KEY) raises it to $1.
  `is_retracted` flags retracted works.

Only reference metadata is sent: first author, year, title, source and DOI. Never manuscript text.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.connectors.cache import cached_api_get
from app.connectors.http import PoliteClient
from app.models.manuscript import ReferenceEntry
from app.models.refcheck import Candidate, Update

CROSSREF = "https://api.crossref.org/works"
OPENALEX = "https://api.openalex.org/works"
CR_SELECT = (
    "DOI,title,author,issued,published-print,published-online,container-title,type,volume,issue,page,"
    "publisher,updated-by,score"
)
OA_SELECT = "id,doi,title,publication_year,authorships,primary_location,type,biblio,is_retracted"


def normalise_doi(doi: str | None) -> str | None:
    """Lower-case DOI without resolver prefix or trailing punctuation."""
    if not doi:
        return None
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi.strip(), flags=re.IGNORECASE)
    return d.rstrip(".,;").lower() or None


def _first(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _years(*dates: Any) -> list[int]:
    out: set[int] = set()
    for d in dates:
        parts = (d or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            out.add(int(parts[0][0]))
    return sorted(out)


def crossref_candidate(item: dict[str, Any], retrieved_at: str | None) -> Candidate:
    """Trim one Crossref work record."""
    doi = normalise_doi(item.get("DOI"))
    authors = [a.get("family") or a.get("name") or "" for a in item.get("author") or []]
    updates = [
        Update(
            type=u.get("type") or "",
            label=u.get("label"),
            source=u.get("source"),
            date=((u.get("updated") or {}).get("date-time") or "")[:10] or None,
            notice_doi=normalise_doi(u.get("DOI")),
        )
        for u in item.get("updated-by") or []
    ]
    return Candidate(
        source="crossref",
        doi=doi,
        title=_first(item.get("title")),
        authors=[a for a in authors if a],
        years=_years(item.get("issued"), item.get("published-print"), item.get("published-online")),
        container=_first(item.get("container-title")),
        volume=item.get("volume"),
        issue=item.get("issue"),
        pages=item.get("page"),
        type=item.get("type"),
        record_url=f"https://doi.org/{doi}" if doi else None,
        updates=updates,
        retrieved_at=retrieved_at,
    )


def _family(display_name: str) -> str:
    parts = display_name.replace(",", " ").split()
    return parts[-1] if parts else ""


def openalex_candidate(work: dict[str, Any], retrieved_at: str | None) -> Candidate:
    """Trim one OpenAlex work record."""
    biblio = work.get("biblio") or {}
    first, last = biblio.get("first_page"), biblio.get("last_page")
    pages = f"{first}-{last}" if first and last and first != last else first
    src = ((work.get("primary_location") or {}).get("source") or {}).get("display_name")
    authors = [_family((a.get("author") or {}).get("display_name") or "") for a in work.get("authorships") or []]
    year = work.get("publication_year")
    return Candidate(
        source="openalex",
        doi=normalise_doi(work.get("doi")),
        title=work.get("title"),
        authors=[a for a in authors if a],
        years=[int(year)] if year else [],
        container=src,
        volume=biblio.get("volume"),
        issue=biblio.get("issue"),
        pages=pages,
        type=work.get("type"),
        record_url=work.get("id"),
        is_retracted=work.get("is_retracted"),
        retrieved_at=retrieved_at,
    )


# Request builders (also used by tests/fixtures/refs/capture.py, so fixtures match real requests) ---------------
def crossref_doi_url(doi: str) -> str:
    return f"{CROSSREF}/{quote(doi, safe='/')}"


def crossref_query_params(entry: ReferenceEntry, rows: int = 5) -> dict[str, str]:
    """query.bibliographic from parsed fields; the raw reference only when nothing was parsed."""
    parts = [
        entry.authors[0] if entry.authors else "",
        entry.year or "",
        entry.title or "",
        entry.source or "",
    ]
    query = " ".join(p for p in parts if p).strip()
    if not entry.title:
        query = re.sub(r"https?://\S+", "", entry.raw).strip()
    return {"query.bibliographic": query[:400], "rows": str(rows), "select": CR_SELECT}


def openalex_doi_url(doi: str) -> str:
    return f"{OPENALEX}/doi:{quote(doi, safe='/')}"


def openalex_title_params(entry: ReferenceEntry, rows: int = 5) -> dict[str, str] | None:
    """Title search (filter syntax: commas, colons and pipes would split the filter, so they are removed)."""
    if not entry.title:
        return None
    title = re.sub(r"[,:|\"“”'‘’()\[\]]", " ", entry.title)
    title = re.sub(r"\s+", " ", title).strip()
    if len(title) < 8:
        return None
    return {"filter": f"title.search:{title[:250]}", "per_page": str(rows), "select": OA_SELECT}


# Calls (cached in api_cache; only trimmed records are stored) --------------------------------------------------
def _trim_crossref_work(body: Any) -> Any:
    return {"message": _strip_crossref((body or {}).get("message") or {})}


def _trim_crossref_list(body: Any) -> Any:
    items = ((body or {}).get("message") or {}).get("items") or []
    return {"message": {"items": [_strip_crossref(i) for i in items]}}


_CR_KEEP = set(CR_SELECT.split(","))


def _strip_crossref(item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k in _CR_KEEP}


class LookupFailed(RuntimeError):
    """A lookup could not be completed (timeout, rate limit, service error)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _status(status: int | None, source: str) -> None:
    if status is None:
        raise LookupFailed(f"{source}_unreachable")
    if status == 429:
        raise LookupFailed(f"{source}_rate_limited")
    if status >= 500 or (status >= 400 and status != 404):
        raise LookupFailed(f"{source}_error")


def crossref_by_doi(client: PoliteClient, db: Session | None, doi: str, max_age: timedelta) -> Candidate | None:
    status, body, retrieved = cached_api_get(
        db, client, crossref_doi_url(doi), max_age=max_age, transform=_trim_crossref_work
    )
    _status(status, "crossref")
    if status != 200 or not body:
        return None
    return crossref_candidate(body.get("message") or {}, retrieved.isoformat())


def crossref_search(
    client: PoliteClient, db: Session | None, entry: ReferenceEntry, rows: int, max_age: timedelta
) -> list[Candidate]:
    status, body, retrieved = cached_api_get(
        db, client, CROSSREF, crossref_query_params(entry, rows), max_age=max_age, transform=_trim_crossref_list
    )
    _status(status, "crossref")
    if status != 200 or not body:
        return []
    return [crossref_candidate(i, retrieved.isoformat()) for i in (body.get("message") or {}).get("items") or []]


def openalex_by_doi(client: PoliteClient, db: Session | None, doi: str, max_age: timedelta) -> Candidate | None:
    status, body, retrieved = cached_api_get(db, client, openalex_doi_url(doi), {"select": OA_SELECT}, max_age=max_age)
    _status(status, "openalex")
    if status != 200 or not body:
        return None
    return openalex_candidate(body, retrieved.isoformat())


def openalex_search(
    client: PoliteClient, db: Session | None, entry: ReferenceEntry, rows: int, max_age: timedelta
) -> list[Candidate]:
    params = openalex_title_params(entry, rows)
    if params is None:
        return []
    status, body, retrieved = cached_api_get(db, client, OPENALEX, params, max_age=max_age)
    _status(status, "openalex")
    if status != 200 or not body:
        return []
    return [openalex_candidate(w, retrieved.isoformat()) for w in body.get("results") or []]
