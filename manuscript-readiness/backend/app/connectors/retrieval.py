"""Guideline retrieval for one journal (Section 6.3): DOAJ, publisher adapter, crawler, linked documents.

Every page fetched is stored as a FetchedPage with its URL, retrieval date, content hash and access status.
When a site refuses (403, bot challenge, CAPTCHA, login wall, robots.txt), nothing more is requested from
that site. When no guideline text could be read, the journal is marked "Could not access automatically"
and the user is offered the manual route (paste the text or upload the page saved as PDF).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.connectors import browser
from app.connectors.adapters.engine import JournalIdentity, PageRef, find_adapter, load_adapters
from app.connectors.apis import doaj
from app.connectors.cache import record_page
from app.connectors.crawler import LinkTerms, PageBudget, candidate_links, crawl, site_key
from app.connectors.extract import ExtractedPage, Link, extract
from app.connectors.http import AccessStatus, FetchResult, PoliteClient
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle
from app.models.orm import FetchedPage

log = get_logger(__name__)

THIN_PAGE_WORDS = 120  # fewer words than this in an HTML page: try the headless browser (if allowed)
StepLogger = Callable[..., None]


@dataclass
class RetrievedPage:
    row: FetchedPage
    extracted: ExtractedPage | None

    @property
    def ok(self) -> bool:
        return self.row.access_status == AccessStatus.OK.value and bool(self.extracted and self.extracted.text.strip())


@dataclass
class RetrievalResult:
    pages: list[RetrievedPage] = field(default_factory=list)
    doaj_record: dict[str, Any] | None = None
    adapter_id: str | None = None
    blocked_sites: dict[str, str] = field(default_factory=dict)  # site -> access status
    outcome: str = "not_accessible"  # connected | partial | not_accessible

    @property
    def usable(self) -> list[RetrievedPage]:
        return [p for p in self.pages if p.ok]

    def has(self, page_type: str) -> bool:
        return any(p.row.page_type == page_type for p in self.usable)


def _noop(*_: Any, **__: Any) -> None:
    return None


class Retriever:
    """Runs the retrieval steps for one journal within one page budget."""

    def __init__(
        self,
        db: Session,
        client: PoliteClient,
        config: ConfigBundle,
        profile_id: str | None,
        job_id: str | None,
        log_step: StepLogger = _noop,
    ):
        self.db, self.client, self.config = db, client, config
        self.profile_id, self.job_id, self.log_step = profile_id, job_id, log_step
        crawler_cfg = config.get_path("connector:crawler", {}) or {}
        self.max_depth = int(crawler_cfg.get("max_depth", 2))
        self.max_documents = int(crawler_cfg.get("max_linked_documents", 4))
        self.budget = PageBudget(int(crawler_cfg.get("max_pages", 15)))
        self.terms = LinkTerms.from_config(config)
        self.result = RetrievalResult()
        self.use_browser = browser.browser_available(client)

    # one page ----------------------------------------------------------------------------------
    def _blocked(self, url: str) -> bool:
        return site_key(url) in self.result.blocked_sites

    def fetch(self, url: str, page_type: str, found_by: str, js_required: bool = False) -> RetrievedPage | None:
        """Fetch, store and extract one page. Returns None when the budget or a refusal prevents it."""
        if self._blocked(url) or not self.budget.take(url):
            return None
        res: FetchResult
        if js_required and self.use_browser:
            res = browser.render_page(self.client, url)
            found_by = f"{found_by}+browser"
        else:
            res = self.client.get_page(url)
        extracted = self._extract(res)
        if (
            res.ok
            and not js_required
            and self.use_browser
            and extracted is not None
            and extracted.kind == "html"
            and extracted.word_count < THIN_PAGE_WORDS
        ):
            rendered = browser.render_page(self.client, url)
            if rendered.ok:
                res, extracted, found_by = rendered, self._extract(rendered), f"{found_by}+browser"
            elif rendered.status.stops_journal:
                res, extracted = rendered, None
        if res.status.stops_journal:
            self.result.blocked_sites[site_key(res.final_url or url)] = res.status.value
            self.result.blocked_sites.setdefault(site_key(url), res.status.value)
        row = record_page(self.db, res, page_type, found_by, self.profile_id, self.job_id, extracted)
        page = RetrievedPage(row, extracted)
        self.result.pages.append(page)
        self.log_step(
            "fetch",
            "ok" if page.ok else res.status.value,
            url=url,
            page_type=page_type,
            found_by=found_by,
            words=extracted.word_count if extracted else 0,
        )
        return page

    @staticmethod
    def _extract(res: FetchResult) -> ExtractedPage | None:
        if not res.ok or not res.body:
            return None
        try:
            return extract(res.body, res.content_type, res.final_url)
        except Exception:
            log.warning("could not extract page", extra={"url": res.final_url}, exc_info=True)
            return None

    # steps -------------------------------------------------------------------------------------
    def step_doaj(self, ident: JournalIdentity) -> list[PageRef]:
        refs: list[PageRef] = []
        for issn in ident.issns:
            rec = doaj.journal_by_issn(self.client, self.db, issn)
            if rec:
                self.result.doaj_record = rec
                if rec.get("author_instructions_url"):
                    refs.append(PageRef(rec["author_instructions_url"], "author_guidelines", "doaj"))
                if rec.get("aims_scope_url"):
                    refs.append(PageRef(rec["aims_scope_url"], "aims_scope", "doaj"))
                if rec.get("homepage_url"):
                    ident.official_homepages.setdefault("doaj", rec["homepage_url"])
                break
        self.log_step("doaj", "found" if self.result.doaj_record else "not_listed", pages=len(refs))
        return refs

    def step_adapter(self, ident: JournalIdentity) -> list[PageRef]:
        adapters = load_adapters(self.config.get("publishers") or {})
        adapter = find_adapter(adapters, ident)
        if adapter is None:
            self.log_step("adapter", "none")
            return []
        self.result.adapter_id = adapter.id
        values, fetched = adapter.resolve(ident, self.client if self.budget.left > 0 else None)
        for res in fetched:  # pages read while resolving count towards the budget
            self.budget.take(res.url)
            if res.status.stops_journal:
                self.result.blocked_sites[site_key(res.final_url or res.url)] = res.status.value
            row = record_page(
                self.db, res, "homepage", f"adapter:{adapter.id}", self.profile_id, self.job_id, self._extract(res)
            )
            self.result.pages.append(RetrievedPage(row, None))
        if values is None:
            self.log_step("adapter", "unresolved", adapter=adapter.id)
            return []
        refs = adapter.pages(values)
        self.log_step("adapter", "matched", adapter=adapter.id, pages=len(refs))
        return refs

    def follow_linked(self, sources: list[RetrievedPage]) -> None:
        """Step 4: documents and policy pages that a guideline page links to on the same site."""
        documents = 0
        for src in sources:
            if not src.extracted:
                continue
            sites = {site_key(src.row.final_url or src.row.url)}
            for cand in candidate_links(src.extracted.links, src.row.final_url or src.row.url, self.terms, 1, sites):
                if self.budget.left <= 0:
                    return
                if cand.is_document:
                    if documents >= self.max_documents:
                        continue
                    documents += 1
                elif cand.page_type not in ("policy", "author_guidelines"):
                    continue
                self.fetch(cand.url, cand.page_type, "linked")

    def run_crawler(self, ident: JournalIdentity) -> None:
        starts = [
            u for u in dict.fromkeys([ident.homepage_url, *ident.official_homepages.values()]) if u and not self._blocked(u)
        ]
        if not starts:
            self.log_step("crawler", "no_homepage")
            return
        starts = starts[:2]

        def fetch(step: Any) -> tuple[bool, list[Link]]:
            page = self.fetch(step.url, step.page_type, "crawler")
            return (bool(page and page.ok), page.extracted.links if page and page.extracted else [])

        summary = crawl(
            starts,
            fetch,
            self.terms,
            self.budget,
            self.max_depth,
            self.max_documents,
            stop=lambda: all(site_key(u) in self.result.blocked_sites for u in starts),
        )
        self.log_step("crawler", "done", **summary)

    # whole run ---------------------------------------------------------------------------------
    def run(self, ident: JournalIdentity) -> RetrievalResult:
        refs = self.step_doaj(ident) + self.step_adapter(ident)
        adapter_js = {r.url for r in refs if r.js_required}
        for ref in refs:
            if self.result.has(ref.page_type) and ref.page_type == "aims_scope":
                continue
            self.fetch(ref.url, ref.page_type, ref.found_by, js_required=ref.url in adapter_js)
        if not self.result.has("author_guidelines"):
            self.run_crawler(ident)
        guideline_pages = [p for p in self.result.usable if p.row.page_type == "author_guidelines"]
        self.follow_linked(guideline_pages)
        self.result.outcome = self._outcome()
        self.log_step(
            "retrieval", self.result.outcome, pages=len(self.result.usable), blocked=sorted(self.result.blocked_sites)
        )
        return self.result

    def _outcome(self) -> str:
        if self.result.has("author_guidelines") or self.result.has("linked_document"):
            return "partial" if self.result.blocked_sites else "connected"
        if self.result.usable:
            return "partial"
        return "not_accessible"


def retrieve(
    db: Session,
    client: PoliteClient,
    config: ConfigBundle,
    ident: JournalIdentity,
    profile_id: str | None,
    job_id: str | None,
    log_step: StepLogger = _noop,
) -> RetrievalResult:
    """Retrieve a journal's guideline pages (see module docstring)."""
    return Retriever(db, client, config, profile_id, job_id, log_step).run(ident)
