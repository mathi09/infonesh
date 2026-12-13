"""Optional GROBID step for PDF manuscripts: reference entries the rules could not read are parsed by GROBID.

GROBID (Apache-2.0) runs as your own Docker service; set GROBID_URL to use it (empty: the step is skipped).
Only the text of the weak reference entries is sent, to /api/processCitationList, with consolidation off so
GROBID adds nothing from outside the entry. As with the AI fallback, a value is kept only if the entry
contains it.

Request and response follow the GROBID service documentation and source (version 0.9.1):
POST form fields `citations` (repeated), `consolidateCitations`, `includeRawCitations`; the answer is a TEI
document whose <listBibl> holds one <biblStruct> per citation, in order, empty when GROBID could not parse it.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx
from lxml import etree

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import ReferenceEntry
from app.parsing.references_ai import AIParsedReference, RefType, _appears, merge, needs_ai

log = get_logger(__name__)
BATCH = 50
RETRIES_ON_BUSY = 3
_SAFE = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


@dataclass
class GrobidOutcome:
    """Counts only, for progress display."""

    sent: int = 0
    improved: int = 0
    dropped_values: int = 0
    error_key: str | None = None


def _local(el: Any, path: str) -> list[Any]:
    return el.xpath(path)


def _text(el: Any, path: str) -> str | None:
    found = _local(el, path)
    if not found:
        return None
    node = found[0]
    value = node if isinstance(node, str) else "".join(node.itertext())
    value = " ".join(str(value).split())
    return value or None


def _authors(parent: Any, raw: str, threshold: float) -> list[str]:
    """Names written the way the entry writes them (surname with initials, initials first, or surname only)."""
    names = []
    for pers in _local(parent, "./*[local-name()='author']/*[local-name()='persName']"):
        surname = _text(pers, "./*[local-name()='surname']")
        if not surname:
            continue
        forenames = [" ".join("".join(f.itertext()).split()) for f in _local(pers, "./*[local-name()='forename']")]
        initials = " ".join(f"{p[0]}." for f in forenames for p in f.replace(".", " ").split() if p)
        options = [f"{surname}, {initials}", f"{initials} {surname}", surname] if initials else [surname]
        names.append(next((o for o in options if _appears(o, raw, threshold)), options[0]))
    return names


def _ref_type(bibl: Any) -> RefType:
    analytic = bool(_local(bibl, "./*[local-name()='analytic']"))
    journal = bool(_local(bibl, "./*[local-name()='monogr']/*[local-name()='title'][@level='j']"))
    book = bool(_local(bibl, "./*[local-name()='monogr']/*[local-name()='title'][@level='m']"))
    meeting = bool(_local(bibl, ".//*[local-name()='meeting']"))
    if meeting:
        return "conference"
    if analytic and journal:
        return "journal"
    if analytic and book:
        return "chapter"
    if book:
        return "book"
    return "other"


def parse_tei(data: bytes, raws: list[str], threshold: float) -> list[AIParsedReference | None]:
    """One parsed reference (or None when GROBID returned an empty entry) per citation sent, in order."""
    root = etree.fromstring(data, parser=_SAFE)
    out: list[AIParsedReference | None] = []
    bibls = _local(root, "//*[local-name()='listBibl']/*[local-name()='biblStruct']")
    for n, (bibl, raw) in enumerate(zip(bibls, raws, strict=True), start=1):
        if not len(bibl):
            out.append(None)
            continue
        analytic = _local(bibl, "./*[local-name()='analytic']")
        monogr = _local(bibl, "./*[local-name()='monogr']")[0] if _local(bibl, "./*[local-name()='monogr']") else bibl
        imprint = ".//*[local-name()='imprint']"
        title = (
            _text(analytic[0], "./*[local-name()='title'][@type='main']") or _text(analytic[0], "./*[local-name()='title']")
            if analytic
            else _text(monogr, "./*[local-name()='title'][@level='m']")
        )
        source = _text(monogr, "./*[local-name()='title'][@level='j'][not(@type='abbrev')]") or (
            _text(monogr, "./*[local-name()='title'][@level='m']") if analytic else None
        )
        when = _text(monogr, f"{imprint}/*[local-name()='date'][@type='published']/@when")
        page_from = _text(monogr, f"{imprint}/*[local-name()='biblScope'][@unit='page']/@from")
        page_to = _text(monogr, f"{imprint}/*[local-name()='biblScope'][@unit='page']/@to")
        pages = (
            f"{page_from}-{page_to}"
            if page_from and page_to
            else page_from or _text(monogr, f"{imprint}/*[local-name()='biblScope'][@unit='page']")
        )
        out.append(
            AIParsedReference(
                number=n,
                authors=_authors(analytic[0] if analytic else monogr, raw, threshold),
                year=when[:4] if when else None,
                title=title,
                source=source,
                volume=_text(monogr, f"{imprint}/*[local-name()='biblScope'][@unit='volume']"),
                issue=_text(monogr, f"{imprint}/*[local-name()='biblScope'][@unit='issue']"),
                pages=pages,
                doi=_text(bibl, ".//*[local-name()='idno'][@type='DOI']"),
                publisher=_text(monogr, f"{imprint}/*[local-name()='publisher']"),
                type=_ref_type(bibl),
            )
        )
    return out


def _post(client: httpx.Client, base_url: str, raws: list[str]) -> httpx.Response:
    for attempt in range(RETRIES_ON_BUSY + 1):
        response = client.post(
            f"{base_url.rstrip('/')}/api/processCitationList",
            data={"citations": raws, "consolidateCitations": "0", "includeRawCitations": "0"},
            headers={"Accept": "application/xml"},
        )
        if response.status_code != 503 or attempt == RETRIES_ON_BUSY:
            return response
        time.sleep(1.0 + attempt)  # the documentation suggests about one second for this service
    return response


def improve_with_grobid(
    refs: list[ReferenceEntry], config: ConfigBundle, client: httpx.Client | None = None
) -> GrobidOutcome:
    """Send the weak entries to GROBID and merge the values that appear in each entry."""
    settings = get_settings()
    cfg = (config.get("references") or {}).get("parsing") or {}
    threshold = float(cfg.get("ai_fallback_below", 0.6))
    match = float(cfg.get("ai_field_match", 90))
    weak = [r for r in refs if needs_ai(r, threshold)]
    outcome = GrobidOutcome()
    if not weak or not settings.grobid_url:
        return outcome
    own = client is None
    http = client or httpx.Client(timeout=settings.grobid_timeout_seconds)
    try:
        for start in range(0, len(weak), BATCH):
            batch = weak[start : start + BATCH]
            raws = [r.raw for r in batch]
            outcome.sent += len(batch)
            try:
                response = _post(http, settings.grobid_url, raws)
            except httpx.HTTPError as exc:
                log.warning("GROBID unreachable: %s", type(exc).__name__)
                outcome.error_key = "refcheck.grobid_unreachable"
                break
            if response.status_code == 204:
                continue
            if response.status_code != 200:
                log.warning("GROBID answered %s", response.status_code)
                outcome.error_key = "refcheck.grobid_error"
                break
            try:
                parsed = parse_tei(response.content, raws, match)
            except (etree.XMLSyntaxError, ValueError) as exc:
                log.warning("GROBID answer not usable: %s", type(exc).__name__)
                outcome.error_key = "refcheck.grobid_error"
                break
            for entry, item in zip(batch, parsed, strict=True):
                if item is None:
                    continue
                before = entry.parse_confidence
                outcome.dropped_values += merge(entry, item, match, prompt_id=None, parsed_by="grobid")
                outcome.improved += entry.parse_confidence > before
    finally:
        if own:
            http.close()
    return outcome
