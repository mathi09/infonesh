"""Journal search and identification (Section 6.1).

Searches Crossref and OpenAlex by title or ISSN, merges records that share an ISSN, and marks
look-alike titles so the user must choose by publisher and ISSN (protection against clone and hijacked journals).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.connectors.apis import crossref, openalex
from app.connectors.http import PoliteClient
from app.connectors.issn import find_issn

SIMILAR_TITLE_THRESHOLD = 88


def norm_title(title: str | None) -> str:
    """Lower case, no accents, '&' as 'and', no punctuation, no leading 'the'."""
    t = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    t = t.replace("&", " and ")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    t = re.sub(r"^\s*the\s+", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _merge(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group records from different sources that share any ISSN."""
    groups: list[dict[str, Any]] = []
    for rec in records:
        issns = set(rec.get("issns") or [])
        target = next((g for g in groups if issns and issns & set(g["issns"])), None)
        if target is None:
            target = {"issns": [], "sources": [], "records": {}}
            groups.append(target)
        target["issns"] = sorted(set(target["issns"]) | issns)
        target["sources"].append(rec["source"])
        target["records"].setdefault(rec["source"], rec)
    out = []
    for g in groups:
        oa = g["records"].get("openalex") or {}
        cr = g["records"].get("crossref") or {}
        out.append(
            {
                "title": oa.get("title") or cr.get("title"),
                "publisher": oa.get("publisher") or cr.get("publisher"),
                "issn_print": cr.get("issn_print"),
                "issn_online": cr.get("issn_online"),
                "issn_l": oa.get("issn_l"),
                "issns": g["issns"],
                "homepage_url": oa.get("homepage_url"),
                "is_oa": oa.get("is_oa"),
                "is_in_doaj": oa.get("is_in_doaj"),
                "is_ojs": oa.get("is_ojs"),
                "suspected_hijacked": oa.get("is_suspected_hijacked"),
                "openalex_id": oa.get("openalex_id"),
                "sources": sorted(set(g["sources"])),
                "crossref_publisher": cr.get("publisher"),
                "warnings": [],
            }
        )
    return out


def _flag(candidates: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Warnings: similar names, no ISSN, OpenAlex hijack flag, publisher names that disagree."""
    titles = [norm_title(c["title"]) for c in candidates]
    for i, c in enumerate(candidates):
        if not c["issns"]:
            c["warnings"].append("no_issn")
        if c.get("suspected_hijacked"):
            c["warnings"].append("suspected_hijacked")
        if any(j != i and fuzz.ratio(titles[i], titles[j]) >= SIMILAR_TITLE_THRESHOLD for j in range(len(titles))):
            c["warnings"].append("similar_names")
        c["exact_title"] = titles[i] == norm_title(query)
    return candidates


def search(client: PoliteClient, db: Session | None, query: str, rows: int = 10) -> dict[str, Any]:
    """Candidates for a title or ISSN query. Never picks one for the user when names are similar."""
    query = query.strip()
    issn = find_issn(query)
    records: list[dict[str, Any]] = []
    if issn:
        for rec in (openalex.source_by_issn(client, db, issn), crossref.journal_by_issn(client, db, issn)):
            if rec:
                records.append(rec)
    else:
        records.extend(openalex.search_sources(client, db, query, rows))
        records.extend(crossref.search_journals(client, db, query, rows))
    candidates = _flag(_merge(records), query)
    candidates.sort(key=lambda c: (not c["exact_title"], "similar_names" in c["warnings"], c["title"] or ""))
    return {
        "query": query,
        "issn_query": issn,
        "candidates": candidates[: rows * 2],
        "must_choose": sum(1 for c in candidates if "similar_names" in c["warnings"]) > 1,
    }
