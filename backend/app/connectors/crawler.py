"""Generic crawler and linked documents (Section 6.3, steps 3 and 4).

Starting from the official homepage, it follows links on the same site whose text (or URL) matches the
editable term lists in config/connector.yaml. Depth 2 at most. Every page fetched for a journal, by any
step, counts towards one budget (15 by default), so a journal can never cause a crawl of a whole site.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.connectors.extract import Link
from app.core.yaml_config import ConfigBundle

DOC_EXT = re.compile(r"\.(pdf|docx)(\?|$)", re.IGNORECASE)
SKIP_EXT = re.compile(r"\.(jpe?g|png|gif|svg|zip|rar|xlsx?|pptx?|mp4|mp3|css|js|xml|rss|ics)(\?|$)", re.IGNORECASE)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower().replace("&amp;", "&")).strip()


def site_key(url: str) -> str:
    """Host without a leading 'www.', used to keep the crawler on one site."""
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.")


@dataclass
class LinkTerms:
    guideline: list[str]
    aims: list[str]
    policy: list[str]
    url_words: list[str]

    @classmethod
    def from_config(cls, config: ConfigBundle) -> LinkTerms:
        def both(key: str) -> list[str]:
            raw = config.get_path(f"connector:{key}", {}) or {}
            return [_norm(t) for lang in ("en", "ms") for t in raw.get(lang, [])]

        return cls(
            both("guideline_link_terms"),
            both("aims_link_terms"),
            both("policy_link_terms"),
            [w.lower() for w in config.get_path("connector:guideline_url_words", []) or []],
        )

    def classify(self, link: Link) -> str | None:
        """Page type a link probably leads to, or None when it is not of interest."""
        text = _norm(link.text)
        path = urlparse(link.url).path.lower() + "?" + urlparse(link.url).query.lower()

        def has(terms: list[str]) -> bool:
            return any(re.search(rf"(^|\W){re.escape(t)}(\W|$)", text) for t in terms if t)

        if has(self.guideline) or any(w in path for w in self.url_words):
            return "author_guidelines"
        if has(self.aims):
            return "aims_scope"
        if has(self.policy):
            return "policy"
        return None


@dataclass
class PageBudget:
    """Pages fetched for one journal (all steps together)."""

    max_pages: int
    used: int = 0
    seen: set[str] = field(default_factory=set)

    def take(self, url: str) -> bool:
        key = url.rstrip("/")
        if key in self.seen or self.used >= self.max_pages:
            return False
        self.seen.add(key)
        self.used += 1
        return True

    @property
    def left(self) -> int:
        return self.max_pages - self.used


@dataclass
class CrawlCandidate:
    url: str
    page_type: str
    depth: int
    is_document: bool


def candidate_links(
    links: list[Link], start_url: str, terms: LinkTerms, depth: int, allowed_sites: set[str]
) -> list[CrawlCandidate]:
    """Links worth following from one page, guideline pages first."""
    out: dict[str, CrawlCandidate] = {}
    for link in links:
        if (
            site_key(link.url) not in allowed_sites
            or SKIP_EXT.search(link.url)
            or link.url.rstrip("/") == start_url.rstrip("/")
        ):
            continue
        kind = terms.classify(link)
        is_doc = bool(DOC_EXT.search(link.url))
        if kind is None and not (is_doc and terms.classify(Link(link.url, link.text + " template")) is not None):
            continue
        if kind is None:
            kind = "author_guidelines"
        out.setdefault(link.url, CrawlCandidate(link.url, "linked_document" if is_doc else kind, depth, is_doc))
    rank = {"author_guidelines": 0, "linked_document": 1, "aims_scope": 2, "policy": 3}
    return sorted(out.values(), key=lambda c: rank.get(c.page_type, 9))


@dataclass
class CrawlStep:
    """What the crawler asks the caller to fetch and what it got back."""

    url: str
    page_type: str
    depth: int


def crawl(
    start_urls: list[str],
    fetch: Callable[[CrawlStep], tuple[bool, list[Link]]],
    terms: LinkTerms,
    budget: PageBudget,
    max_depth: int,
    max_documents: int,
    allowed_sites: set[str] | None = None,
    stop: Callable[[], bool] = lambda: False,
) -> dict[str, Any]:
    """Breadth-first search for guideline pages.

    fetch(step) fetches and records one page, taking it from the budget, and returns (ok, links).
    stop() lets the caller end the crawl at once (for example after a bot challenge on the site).
    """
    sites = allowed_sites or {site_key(u) for u in start_urls}
    frontier: list[CrawlCandidate] = [CrawlCandidate(u, "homepage", 0, False) for u in start_urls]
    documents = 0
    found: dict[str, int] = {}
    while frontier and budget.left > 0 and not stop():
        cand = frontier.pop(0)
        if cand.url.rstrip("/") in budget.seen or (cand.is_document and documents >= max_documents):
            continue
        documents += int(cand.is_document)
        ok, links = fetch(CrawlStep(cand.url, cand.page_type, cand.depth))
        if ok:
            found[cand.page_type] = found.get(cand.page_type, 0) + 1
        if ok and cand.depth < max_depth and not cand.is_document:
            known = {c.url.rstrip("/") for c in frontier} | budget.seen
            for nxt in candidate_links(links, cand.url, terms, cand.depth + 1, sites):
                if nxt.url.rstrip("/") not in known:
                    frontier.append(nxt)
            frontier.sort(key=lambda c: (c.depth, {"author_guidelines": 0, "linked_document": 1}.get(c.page_type, 2)))
    return {"pages_used": budget.used, "found": found, "documents": documents}
