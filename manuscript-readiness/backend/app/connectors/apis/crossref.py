"""Crossref REST API, /journals endpoint (verified against the live API and Crossref's documentation, Dec 2026).

Etiquette: the client adds `mailto=<contact email>` (Crossref's "polite" pool). Public and polite limits for
queries are 1 and 3 requests per second; the connector sends at most one per second per host.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.connectors.cache import cached_api_get
from app.connectors.http import PoliteClient
from app.connectors.issn import normalise

BASE = "https://api.crossref.org/journals"


def _journal(item: dict[str, Any]) -> dict[str, Any]:
    issns = item.get("issn-type") or [{"type": None, "value": v} for v in item.get("ISSN") or []]
    printed = next((normalise(i.get("value")) for i in issns if i.get("type") == "print"), None)
    online = next((normalise(i.get("value")) for i in issns if i.get("type") == "electronic"), None)
    others = [normalise(i.get("value")) for i in issns if i.get("type") not in ("print", "electronic")]
    return {
        "title": item.get("title"),
        "publisher": item.get("publisher"),
        "issn_print": printed,
        "issn_online": online if online != printed else None,
        "issns": sorted({x for x in [printed, online, *others] if x}),
        "source": "crossref",
    }


def search_journals(client: PoliteClient, db: Session | None, query: str, rows: int = 10) -> list[dict[str, Any]]:
    """Journals whose title matches the query."""
    status, body, _ = cached_api_get(db, client, BASE, {"query": query, "rows": str(rows)})
    if status != 200 or not body:
        return []
    return [_journal(i) for i in (body.get("message") or {}).get("items") or []]


def journal_by_issn(client: PoliteClient, db: Session | None, issn: str) -> dict[str, Any] | None:
    """One journal by ISSN, or None when Crossref does not know it."""
    status, body, retrieved = cached_api_get(db, client, f"{BASE}/{issn}")
    if status != 200 or not body:
        return None
    out = _journal(body.get("message") or {})
    out["retrieved_at"] = retrieved.isoformat()
    return out
