"""`check-adapters` (Section 10): test each publisher adapter against its example journal on the live web.

One adapter costs a few requests (robots.txt, sometimes a homepage, then the expected guideline page),
sent through the same polite client as the connector: honest User-Agent, robots.txt, one request per
second per domain, and no retry after a refusal. Never run this from the unit tests.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.connectors.adapters.engine import Adapter, JournalIdentity, load_adapters
from app.connectors.browser import browser_available, render_page
from app.connectors.extract import extract
from app.connectors.http import AccessStatus, FetchResult, PoliteClient
from app.core.yaml_config import ConfigBundle

THIN_PAGE_WORDS = 120


@dataclass
class AdapterCheck:
    adapter: str
    name: str
    journal: str
    result: str  # works | broke | not_checked
    why: str | None  # layout_change | blocked | bot_challenge | captcha | login_wall | robots_disallowed | timeout | ...
    detail: str | None
    resolved_url: str | None
    expected_url: str | None
    final_url: str | None
    http_status: int | None


def _why(res: FetchResult) -> str:
    if res.status == AccessStatus.NOT_FOUND:
        return "layout_change"
    return res.status.value


def check_adapter(adapter: Adapter, client: PoliteClient) -> AdapterCheck:
    """Resolve the example journal, fetch its guideline page and look for the expected text."""
    ex: dict[str, Any] = adapter.spec.get("example") or {}
    base = {
        "adapter": adapter.id,
        "name": adapter.name,
        "journal": ex.get("journal") or "",
        "expected_url": ex.get("expected_url"),
    }
    if not ex.get("expected_url") or not ex.get("expected_text"):
        return AdapterCheck(**base, result="not_checked", why="no_example", detail=None, resolved_url=None,
                            final_url=None, http_status=None)  # fmt: skip
    ident = JournalIdentity(
        title=ex.get("journal") or "",
        publisher=adapter.name,
        issn_print=ex.get("issn"),
        homepage_url=ex.get("homepage"),
        is_ojs=True if adapter.spec.get("ojs") else None,
    )
    values, fetched = adapter.resolve(ident, client)
    blocked = next((r for r in fetched if r.status.stops_journal), None)
    if blocked is not None:
        return AdapterCheck(**base, result="broke", why=_why(blocked), detail=blocked.reason, resolved_url=None,
                            final_url=blocked.final_url, http_status=blocked.http_status)  # fmt: skip
    if values is None:
        last = fetched[-1] if fetched else None
        return AdapterCheck(**base, result="broke", why="layout_change", detail="journal_code_not_found",
                            resolved_url=None, final_url=last.final_url if last else None,
                            http_status=last.http_status if last else None)  # fmt: skip
    refs = adapter.pages(values)
    ref = next((r for r in refs if r.url == ex["expected_url"]), None) or next(
        (r for r in refs if r.page_type == "author_guidelines"), refs[0] if refs else None
    )
    if ref is None:
        return AdapterCheck(**base, result="broke", why="layout_change", detail="no_page_pattern", resolved_url=None,
                            final_url=None, http_status=None)  # fmt: skip
    url_note = None if ref.url == ex["expected_url"] else "resolved_url_differs_from_expected"

    use_browser = browser_available(client)
    if ref.js_required and not use_browser:
        return AdapterCheck(**base, result="not_checked", why="browser_not_available", detail="page_needs_javascript",
                            resolved_url=ref.url, final_url=None, http_status=None)  # fmt: skip
    res = render_page(client, ref.url) if ref.js_required else client.get_page(ref.url)
    page = extract(res.body, res.content_type, res.final_url) if res.ok else None
    if res.ok and page is not None and page.word_count < THIN_PAGE_WORDS and use_browser and not ref.js_required:
        rendered = render_page(client, ref.url)
        if rendered.ok:
            res, page = rendered, extract(rendered.body, rendered.content_type, rendered.final_url)
    common = {"resolved_url": ref.url, "final_url": res.final_url, "http_status": res.http_status}
    if not res.ok:
        return AdapterCheck(**base, result="broke", why=_why(res), detail=res.reason or url_note, **common)
    text = (page.title + "\n" + page.text) if page else ""
    if str(ex["expected_text"]).lower() not in text.lower():
        return AdapterCheck(**base, result="broke", why="layout_change", detail="expected_text_not_found", **common)
    return AdapterCheck(**base, result="works", why=None, detail=url_note, **common)


def check_adapters(client: PoliteClient, config: ConfigBundle, only: list[str] | None = None) -> list[dict[str, Any]]:
    """Check every adapter (or the ones named), in the order of config/publishers.yaml."""
    out = []
    for adapter in load_adapters(config.get_path("publishers", {}) or {}):
        if only and adapter.id not in only:
            continue
        try:
            out.append(asdict(check_adapter(adapter, client)))
        except Exception as exc:  # noqa: BLE001 - one adapter must not stop the report
            out.append(
                asdict(
                    AdapterCheck(adapter.id, adapter.name, "", "broke", "error", type(exc).__name__, None, None, None, None)
                )
            )
    return out
