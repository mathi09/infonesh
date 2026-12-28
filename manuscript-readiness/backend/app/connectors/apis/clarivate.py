"""Clarivate Web of Science Journals API (optional; needs CLARIVATE_API_KEY with a paid entitlement).

Read from developer.clarivate.com and the published OpenAPI spec (Dec 2026):
- base URL https://api.clarivate.com/apis/wos-journals/v1, key in the X-ApiKey header;
- GET /journals?q=... searches journal name, JCR abbreviation, publisher, ISSN and eISSN (at least three
  characters); the hits carry id, name, categories[].edition and matches[], but no ISSN;
- GET /journals/{id} returns issn, eIssn, previousIssn, publisher and categories[] with edition
  (SCIE, SSCI, AHCI, ESCI);
- the Journals API plan allows at most 5 requests a second.

A journal counts as covered only when a record's issn or eIssn equals one of the journal's ISSNs. A match on
a similar name never counts, so a clone journal with a borrowed title is not reported as covered.

⚠ VERIFY before switching this on:
- access needs a paid licence (an add-on to JCR or InCites) and approval from Clarivate; the university
  library should confirm that the licence allows showing coverage to other users of this system;
- the field names below come from the published spec and could not be checked without an entitled key;
- whether the API still returns titles that were dropped from Web of Science coverage. The record has no
  active or discontinued field; the yearly reports carry "delisted" and "onHold" flags, which this client
  does not read.
Anything missing is reported as "Not checked" or "Could not check", never guessed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.connectors.http import PoliteClient
from app.core.config import Settings

BASE = "https://api.clarivate.com/apis/wos-journals/v1"
SOURCE = "Clarivate Web of Science Journals API"
EDITION_ORDER = ["SCIE", "SSCI", "AHCI", "ESCI"]
MAX_RECORDS = 3  # records fetched per ISSN to confirm the match


def configured(settings: Settings) -> bool:
    return bool(settings.clarivate_api_key.strip())


def _norm(issn: Any) -> str:
    return str(issn or "").replace("-", "").strip().upper()


def editions(record: dict[str, Any]) -> list[str]:
    """Editions in a fixed order (SCIE, SSCI, AHCI, ESCI), then any other value the API gives."""
    found = {
        str(c.get("edition")).strip().upper()
        for c in record.get("categories") or []
        if isinstance(c, dict) and c.get("edition")
    }
    return [e for e in EDITION_ORDER if e in found] + sorted(found - set(EDITION_ORDER))


def _error(res: Any, now: str) -> dict[str, Any]:
    if res.http_status in (401, 403):
        reason = "key_rejected"
    elif res.http_status == 429:
        reason = "rate_limited"
    else:
        reason = res.reason or (str(res.http_status) if res.http_status else "error")
    return {"status": "error", "reason": reason, "retrieved_at": now}


def _ordered_hits(hits: list[Any], issn: str) -> list[dict[str, Any]]:
    """Hits whose matched value is this ISSN first, then the rest in the API's relevance order."""
    rows = [h for h in hits if isinstance(h, dict) and h.get("id")]

    def matched(h: dict[str, Any]) -> bool:
        return any(_norm(m.get("value")) == issn for m in h.get("matches") or [] if isinstance(m, dict))

    return [h for h in rows if matched(h)] + [h for h in rows if not matched(h)]


def journal_coverage(client: PoliteClient, settings: Settings, issn: str) -> dict[str, Any]:
    """Web of Science coverage for one ISSN: {'status': 'not_checked'|'listed'|'not_listed'|'error', ...}."""
    if not configured(settings):
        return {"status": "not_checked", "reason": "no_key"}
    headers = {"X-ApiKey": settings.clarivate_api_key.strip()}
    wanted = _norm(issn)
    now = datetime.now(UTC).isoformat()
    res = client.get_api(f"{BASE}/journals", params={"q": issn, "limit": "10"}, headers=headers)
    if not res.ok:
        return _error(res, now)
    try:
        hits = res.json().get("hits") or []
    except (ValueError, AttributeError):
        return {"status": "error", "reason": "bad_json", "retrieved_at": now}
    for hit in _ordered_hits(hits, wanted)[:MAX_RECORDS]:
        rec_res = client.get_api(f"{BASE}/journals/{hit['id']}", headers=headers)
        if rec_res.http_status == 404:
            continue
        if not rec_res.ok:
            return _error(rec_res, now)
        try:
            rec = rec_res.json()
        except ValueError:
            return {"status": "error", "reason": "bad_json", "retrieved_at": now}
        if not isinstance(rec, dict) or wanted not in {_norm(rec.get("issn")), _norm(rec.get("eIssn"))}:
            continue
        publisher = rec.get("publisher")
        return {
            "status": "listed",
            "journal_id": rec.get("id") or hit["id"],
            "title": rec.get("name") or hit.get("name"),
            "publisher": publisher.get("name") if isinstance(publisher, dict) else None,
            "editions": editions(rec) or editions(hit),
            "matched_issn": issn,
            "retrieved_at": now,
        }
    return {"status": "not_listed", "retrieved_at": now}
