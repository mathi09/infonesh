"""DOAJ API v4 (verified against doaj.org/api/docs and the live API, Dec 2026).

Search by ISSN: https://doaj.org/api/search/journals/issn:XXXX-XXXX. No key is needed to read.
Stated limit: two requests per second; the connector sends at most one per second.
Journal records carry links to the author instructions and aims and scope pages (bibjson.ref).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.connectors.cache import cached_api_get
from app.connectors.http import PoliteClient
from app.connectors.issn import normalise

BASE = "https://doaj.org/api/search/journals/"

REVIEW_MAP = {
    "double anonymous peer review": "double-blind",
    "double blind peer review": "double-blind",
    "single anonymous peer review": "single-blind",
    "blind peer review": None,  # DOAJ's own wording does not say single or double
    "open peer review": "open",
}


def journal_by_issn(client: PoliteClient, db: Session | None, issn: str) -> dict[str, Any] | None:
    """The DOAJ record for an ISSN, or None when the journal is not in DOAJ."""
    status, body, retrieved = cached_api_get(db, client, BASE + quote(f"issn:{issn}"))
    if status != 200 or not body or not body.get("results"):
        return None
    rec = body["results"][0]
    b = rec.get("bibjson") or {}
    ref = b.get("ref") or {}
    review = [r for r in (b.get("editorial") or {}).get("review_process") or [] if r]
    apc = b.get("apc") or {}
    return {
        "doaj_id": rec.get("id"),
        "title": b.get("title"),
        "publisher": (b.get("publisher") or {}).get("name"),
        "issn_print": normalise(b.get("pissn")),
        "issn_online": normalise(b.get("eissn")),
        "homepage_url": ref.get("journal"),
        "author_instructions_url": ref.get("author_instructions"),
        "aims_scope_url": ref.get("aims_scope"),
        "review_process": review,
        "peer_review_type": next((REVIEW_MAP.get(r.lower()) for r in review if REVIEW_MAP.get(r.lower())), None),
        "has_apc": apc.get("has_apc"),
        "apc_max": apc.get("max") or [],
        "apc_url": apc.get("url"),
        "record_url": f"https://doaj.org/toc/{normalise(b.get('eissn') or b.get('pissn')) or issn}",
        "retrieved_at": retrieved.isoformat(),
        "source": "doaj",
    }
