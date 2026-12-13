"""Elsevier Scopus Serial Title API (optional; needs ELSEVIER_API_KEY with an approved entitlement).

Verified from dev.elsevier.com (Dec 2026): endpoint content/serial/title/issn/{issn}, key in the X-ELS-APIKey
header, optional X-ELS-Insttoken; 20,000 requests a week, 6 per second. New keys have no data access until
Elsevier verifies an entitlement.

⚠ VERIFY before switching this on: Elsevier's API policy says journal metrics must link to the title's Scopus
page, must be used non-commercially, and that the website use case expects calls from the user's browser.
The university library should confirm that this system's use is allowed.

⚠ VERIFY: the response field names below (citeScoreYearInfoList, SJRList, SNIPList, subject-area, link) could
not be checked without an entitled key. Anything missing is reported as "Not checked", never guessed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.connectors.http import PoliteClient
from app.core.config import Settings

BASE = "https://api.elsevier.com/content/serial/title/issn/"


def configured(settings: Settings) -> bool:
    return bool(settings.elsevier_api_key.strip())


def _latest(items: Any, key: str) -> tuple[str | None, int | None]:
    rows = items.get(key) if isinstance(items, dict) else None
    if isinstance(rows, dict):
        rows = [rows]
    best: tuple[str | None, int | None] = (None, None)
    for r in rows or []:
        try:
            year = int(r.get("@year"))
        except (TypeError, ValueError):
            continue
        if best[1] is None or year > best[1]:
            best = (str(r.get("$")), year)
    return best


def serial_title(client: PoliteClient, settings: Settings, issn: str) -> dict[str, Any]:
    """Coverage and metrics for one ISSN. Returns {'status': 'not_checked'|'listed'|'not_listed'|'error', ...}."""
    if not configured(settings):
        return {"status": "not_checked", "reason": "no_key"}
    headers = {"X-ELS-APIKey": settings.elsevier_api_key, "Accept": "application/json"}
    if settings.elsevier_insttoken:
        headers["X-ELS-Insttoken"] = settings.elsevier_insttoken
    res = client.get_api(BASE + issn, params={"view": "ENHANCED"}, headers=headers)
    now = datetime.now(UTC).isoformat()
    if res.http_status == 404:
        return {"status": "not_listed", "retrieved_at": now}
    if not res.ok:
        return {"status": "error", "reason": res.reason or str(res.http_status), "retrieved_at": now}
    try:
        entry = (res.json().get("serial-metadata-response") or {}).get("entry") or []
    except ValueError:
        return {"status": "error", "reason": "bad_json", "retrieved_at": now}
    if not entry:
        return {"status": "not_listed", "retrieved_at": now}
    e = entry[0]
    links = {lk.get("@ref"): lk.get("@href") for lk in e.get("link") or [] if isinstance(lk, dict)}
    metrics: list[dict[str, Any]] = []
    cs = e.get("citeScoreYearInfoList") or {}
    if cs.get("citeScoreCurrentMetric"):
        year = cs.get("citeScoreCurrentMetricYear")
        metrics.append(
            {"name": "CiteScore", "value": str(cs["citeScoreCurrentMetric"]), "year": int(year) if year else None}
        )
    for name, key, sub in (("SJR", "SJRList", "SJR"), ("SNIP", "SNIPList", "SNIP")):
        value, year = _latest(e.get(key) or {}, sub)
        if value:
            metrics.append({"name": name, "value": value, "year": year})
    subjects = [s.get("$") for s in e.get("subject-area") or [] if isinstance(s, dict) and s.get("$")]
    return {
        "status": "listed",
        "title": e.get("dc:title"),
        "publisher": e.get("dc:publisher"),
        "scopus_url": links.get("scopus-source"),
        "homepage_url": links.get("homepage"),
        "metrics": metrics,
        "subject_areas": subjects,
        "retrieved_at": now,
    }
