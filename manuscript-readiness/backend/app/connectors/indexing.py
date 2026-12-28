"""Indexing, metrics and legitimacy checks (Section 6.2).

Each check reports one of: listed, not_listed, not_checked (source not configured) or error, with the source
and retrieval date. Nothing is inferred: a source that is not configured gives "Not checked".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.connectors.adapters.engine import JournalIdentity, find_adapter, load_adapters
from app.connectors.apis import clarivate, scopus
from app.connectors.http import PoliteClient
from app.connectors.lists import lookup
from app.core.config import Settings
from app.core.yaml_config import ConfigBundle

TWO_LEVEL_SUFFIXES = {
    "com.my", "edu.my", "gov.my", "org.my", "net.my", "ac.uk", "co.uk", "org.uk", "com.au", "edu.au", "ac.id",
    "co.id", "or.id", "ac.in", "co.in", "ac.jp", "co.jp", "edu.sg", "com.sg", "ac.nz", "co.nz", "ac.za", "co.za",
    "com.br", "edu.pk", "edu.ng", "ac.ir", "ac.th", "edu.ph", "com.cn", "edu.cn", "ac.kr", "edu.tr", "com.tr",
}  # fmt: skip


def registrable_domain(url_or_host: str | None) -> str | None:
    """'https://www.e-journal.uum.edu.my/x' -> 'uum.edu.my'. Good enough to compare journal sites."""
    if not url_or_host:
        return None
    host = (urlparse(url_or_host).hostname if "//" in url_or_host else url_or_host) or ""
    labels = host.lower().strip(".").split(".")
    if len(labels) < 2:
        return host or None
    keep = 3 if ".".join(labels[-2:]) in TWO_LEVEL_SUFFIXES and len(labels) >= 3 else 2
    return ".".join(labels[-keep:])


@dataclass
class IndexingReport:
    checks: list[dict[str, Any]] = field(default_factory=list)
    metrics: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    official_homepages: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "checks": self.checks,
            "metrics": self.metrics,
            "warnings": self.warnings,
            "official_homepages": self.official_homepages,
        }

    def profile_indexing(self) -> list[dict[str, Any]]:
        """IndexingEntry rows for the journal profile."""
        return [
            {
                "index": c["label"],
                "status": c["status"],
                "evidence_source": c.get("source"),
                "date_checked": (c.get("retrieved_at") or "")[:10] or None,
            }
            for c in self.checks
        ]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _web_of_science(db: Session, client: PoliteClient | None, settings: Settings, issns: list[str]) -> dict[str, Any]:
    """Web of Science coverage: the Clarivate API when a key is set, else the Master Journal List file.

    When the API answers with an error and a list file is loaded, the file is used and the API's reason is
    kept, so the user sees why the file was used.
    """
    wos: dict[str, Any] = {"index": "wos", "label": "Web of Science"}
    api_error: str | None = None
    if clarivate.configured(settings) and client is not None and issns:
        res: dict[str, Any] = {"status": "not_listed"}
        for issn in issns:
            res = clarivate.journal_coverage(client, settings, issn)
            if res["status"] in ("listed", "error"):
                break
        if res["status"] != "error":
            found = res.get("editions") or []
            return wos | {
                "status": res["status"],
                "source": f"{clarivate.SOURCE}: {', '.join(found)}" if found else clarivate.SOURCE,
                "retrieved_at": res.get("retrieved_at"),
                "editions": found,
                "details": {k: res.get(k) for k in ("journal_id", "title", "publisher", "matched_issn")}
                if res["status"] == "listed"
                else None,
            }
        api_error = res.get("reason") or "error"
    lst, entry = lookup(db, "wos_mjl", issns)
    if lst is None:
        if api_error:
            return wos | {"status": "error", "reason": api_error, "source": clarivate.SOURCE,
                          "retrieved_at": _now()}  # fmt: skip
        return wos | {"status": "not_checked", "reason": "no_list_file"}
    return wos | {
        "status": "listed" if entry else "not_listed",
        "reason": "clarivate_api_failed" if api_error else None,
        "api_reason": api_error,
        "source": f"Master Journal List file {lst.file_name}",
        "retrieved_at": (lst.file_date.isoformat() if lst.file_date else lst.loaded_at.isoformat()),
        "details": entry.data if entry else None,
    }


def run_indexing_checks(
    db: Session,
    client: PoliteClient | None,
    settings: Settings,
    config: ConfigBundle,
    ident: JournalIdentity,
    openalex: dict[str, Any] | None,
    doaj: dict[str, Any] | None,
    user_homepage: str | None = None,
) -> IndexingReport:
    """All indexing and legitimacy checks that are configured, for one journal."""
    rep = IndexingReport()
    rep.official_homepages.update({k: v for k, v in ident.official_homepages.items() if v})
    issns = ident.issns

    # Scopus (API key)
    if not scopus.configured(settings) or client is None:
        rep.checks.append({"index": "scopus", "label": "Scopus", "status": "not_checked", "reason": "no_api_key"})
    else:
        sc: dict[str, Any] = {"status": "not_listed"}
        for issn in issns:
            sc = scopus.serial_title(client, settings, issn)
            if sc["status"] in ("listed", "error"):
                break
        rep.checks.append(
            {
                "index": "scopus",
                "label": "Scopus",
                "status": sc["status"],
                "reason": sc.get("reason"),
                "source": "Elsevier Scopus Serial Title API",
                "url": sc.get("scopus_url"),
                "retrieved_at": sc.get("retrieved_at"),
                "subject_areas": sc.get("subject_areas"),
            }
        )
        for m in sc.get("metrics") or []:
            rep.metrics.append(
                {
                    **m,
                    "source": "Elsevier Scopus Serial Title API",
                    "url": sc.get("scopus_url"),
                    "retrieved_at": sc.get("retrieved_at"),
                }
            )
        if sc.get("homepage_url"):
            rep.official_homepages["scopus"] = sc["homepage_url"]

    rep.checks.append(_web_of_science(db, client, settings, issns))

    # SJR quartile (SCImago file)
    lst, entry = lookup(db, "sjr", issns)
    if lst is None:
        rep.checks.append({"index": "sjr", "label": "SCImago (SJR)", "status": "not_checked", "reason": "no_list_file"})
    else:
        when = lst.file_date.isoformat() if lst.file_date else lst.loaded_at.isoformat()
        src = f"SCImago file {lst.file_name}"
        rep.checks.append(
            {
                "index": "sjr",
                "label": "SCImago (SJR)",
                "status": "listed" if entry else "not_listed",
                "source": src,
                "retrieved_at": when,
            }
        )
        if entry:
            data = {k.lower(): v for k, v in (entry.data or {}).items()}
            year = lst.file_date.year if lst.file_date else None
            if data.get("sjr best quartile"):
                rep.metrics.append(
                    {
                        "name": "quartile",
                        "value": data["sjr best quartile"],
                        "year": year,
                        "source": src,
                        "retrieved_at": when,
                    }
                )
            if data.get("sjr"):
                rep.metrics.append({"name": "SJR", "value": data["sjr"], "year": year, "source": src, "retrieved_at": when})

    # DOAJ (API, looked up during retrieval)
    rep.checks.append(
        {
            "index": "doaj",
            "label": "DOAJ",
            "status": "listed" if doaj else "not_listed",
            "source": "DOAJ API",
            "url": (doaj or {}).get("record_url"),
            "retrieved_at": (doaj or {}).get("retrieved_at") or _now(),
        }
    )
    if doaj and doaj.get("homepage_url"):
        rep.official_homepages["doaj"] = doaj["homepage_url"]
    if openalex and openalex.get("homepage_url"):
        rep.official_homepages["openalex"] = openalex["homepage_url"]

    # Scopus discontinued titles (file)
    lst, entry = lookup(db, "scopus_discontinued", issns)
    if lst is None:
        rep.checks.append(
            {
                "index": "scopus_discontinued",
                "label": "Scopus discontinued titles",
                "status": "not_checked",
                "reason": "no_list_file",
            }
        )
    else:
        when = lst.file_date.isoformat() if lst.file_date else lst.loaded_at.isoformat()
        rep.checks.append(
            {
                "index": "scopus_discontinued",
                "label": "Scopus discontinued titles",
                "status": "listed" if entry else "not_listed",
                "source": f"File {lst.file_name}",
                "retrieved_at": when,
                "details": entry.data if entry else None,
            }
        )
        if entry:
            rep.warnings.append(
                {"key": "legit.scopus_discontinued", "source": f"File {lst.file_name}", "retrieved_at": when}
            )

    # Hijacked journals: OpenAlex flag, Retraction Watch list, homepage domain comparison
    if openalex and openalex.get("is_suspected_hijacked"):
        rep.warnings.append({"key": "legit.openalex_suspected_hijacked", "source": "OpenAlex", "retrieved_at": _now()})
    lst, entry = lookup(db, "rw_hijacked", issns)
    if lst is not None:
        when = lst.file_date.isoformat() if lst.file_date else lst.loaded_at.isoformat()
        rep.checks.append(
            {
                "index": "rw_hijacked",
                "label": "Retraction Watch Hijacked Journal Checker",
                "status": "listed" if entry else "not_listed",
                "source": f"File {lst.file_name}",
                "retrieved_at": when,
                "details": entry.data if entry else None,
            }
        )
        if entry:
            rep.warnings.append(
                {
                    "key": "legit.rw_hijacked",
                    "params": {"details": entry.data},
                    "source": f"File {lst.file_name}",
                    "retrieved_at": when,
                }
            )
    if user_homepage:
        mismatch = homepage_mismatch(user_homepage, rep.official_homepages, config, ident)
        if mismatch:
            rep.warnings.append(
                {
                    "key": "legit.homepage_mismatch",
                    "params": {"reached": registrable_domain(user_homepage), "official": mismatch},
                    "source": ", ".join(sorted(rep.official_homepages)),
                    "retrieved_at": _now(),
                }
            )
    return rep


def homepage_mismatch(
    reached: str, official: dict[str, str], config: ConfigBundle, ident: JournalIdentity
) -> list[str] | None:
    """Official domains when the site the user reached is not one of them; None when it matches or nothing to compare."""
    domains = {registrable_domain(u) for u in official.values() if u} - {None}
    if not domains:
        return None
    reached_domain = registrable_domain(reached)
    adapter = find_adapter(load_adapters(config.get("publishers") or {}), ident)
    if adapter:  # a publisher's own sites count as one (for example emerald.com and emeraldinsight.com)
        publisher_domains = {registrable_domain(h) for h in adapter.spec.get("hosts") or []}
        if domains & publisher_domains:
            domains |= publisher_domains
    if reached_domain in domains:
        return None
    return sorted(d for d in domains if d)
