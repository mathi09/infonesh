"""OpenAlex Sources API (verified against help.openalex.org and the live API, Dec 2026).

No key is needed for casual use; a free key (OPENALEX_API_KEY, sent as `api_key`) raises the daily budget.
`is_suspected_hijacked: false` means "not flagged", never "checked and cleared" (OpenAlex documentation).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.connectors.cache import cached_api_get
from app.connectors.http import PoliteClient
from app.connectors.issn import normalise

BASE = "https://api.openalex.org/sources"


def _source(s: dict[str, Any]) -> dict[str, Any]:
    issns = [x for x in (normalise(i) for i in s.get("issn") or []) if x]
    return {
        "title": s.get("display_name"),
        "alternate_titles": s.get("alternate_titles") or [],
        "publisher": s.get("host_organization_name"),
        "issn_l": normalise(s.get("issn_l")),
        "issns": sorted(set(issns)),
        "homepage_url": s.get("homepage_url"),
        "is_oa": s.get("is_oa"),
        "is_in_doaj": s.get("is_in_doaj"),
        "is_ojs": s.get("is_ojs"),
        "is_suspected_hijacked": s.get("is_suspected_hijacked"),
        "listed_in": s.get("listed_in") or [],
        "apc_usd": s.get("apc_usd"),
        "openalex_id": (s.get("id") or "").rsplit("/", 1)[-1] or None,
        "type": s.get("type"),
        "source": "openalex",
    }


def search_sources(client: PoliteClient, db: Session | None, query: str, rows: int = 10) -> list[dict[str, Any]]:
    """Journals (sources of type journal) whose name matches the query."""
    status, body, _ = cached_api_get(db, client, BASE, {"search": query, "filter": "type:journal", "per_page": str(rows)})
    if status != 200 or not body:
        return []
    return [_source(s) for s in body.get("results") or []]


def source_by_issn(client: PoliteClient, db: Session | None, issn: str) -> dict[str, Any] | None:
    """One source by ISSN, or None."""
    status, body, retrieved = cached_api_get(db, client, f"{BASE}/issn:{issn}")
    if status != 200 or not body:
        return None
    out = _source(body)
    out["retrieved_at"] = retrieved.isoformat()
    return out
