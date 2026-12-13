"""Publisher adapters driven by config/publishers.yaml (Section 6.3, step 2).

An adapter matches a journal by publisher name or homepage host, finds the journal's code from its homepage
(or by fetching a page and reading where it redirects), and fills in the page URL patterns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from app.connectors.extract import extract_links
from app.connectors.http import FetchResult, PoliteClient
from app.connectors.search import norm_title


@dataclass
class JournalIdentity:
    """What the connector knows about a journal before it reads any guideline page."""

    title: str
    publisher: str | None = None
    issn_print: str | None = None
    issn_online: str | None = None
    issn_l: str | None = None
    homepage_url: str | None = None
    official_homepages: dict[str, str] = field(default_factory=dict)  # source -> homepage URL
    is_ojs: bool | None = None
    openalex_id: str | None = None

    @property
    def issns(self) -> list[str]:
        return [i for i in dict.fromkeys([self.issn_print, self.issn_online, self.issn_l]) if i]


@dataclass
class PageRef:
    url: str
    page_type: str  # author_guidelines | aims_scope | homepage | policy | linked_document
    found_by: str
    js_required: bool = False


def _host(url: str | None) -> str:
    return (urlparse(url or "").hostname or "").lower()


def _host_matches(host: str, patterns: list[str]) -> bool:
    return any(host == p or host.endswith("." + p) for p in patterns)


def slug(title: str) -> str:
    return re.sub(r"\s+", "-", norm_title(title).replace(" and ", " "))


class Adapter:
    """One publisher's URL patterns."""

    def __init__(self, adapter_id: str, spec: dict[str, Any]):
        self.id, self.spec = adapter_id, spec
        self.name: str = spec.get("name", adapter_id)
        self.js_required = bool(spec.get("js_required"))

    def matches(self, ident: JournalIdentity) -> bool:
        pub = (ident.publisher or "").lower()
        if any(w in pub for w in self.spec.get("publisher_words") or []):
            return True
        hosts = self.spec.get("hosts") or []
        return any(_host_matches(_host(u), hosts) for u in [ident.homepage_url, *ident.official_homepages.values()] if u)

    def _code_from(self, text: str | None) -> str | None:
        for pat in self.spec.get("code_patterns") or []:
            m = re.search(pat, text or "")
            if m:
                return m.group("code")
        return None

    def resolve(
        self, ident: JournalIdentity, client: PoliteClient | None
    ) -> tuple[dict[str, str] | None, list[FetchResult]]:
        """Template values for this journal, plus any pages fetched to find them."""
        homepages = [u for u in [ident.homepage_url, *ident.official_homepages.values()] if u]
        fetched: list[FetchResult] = []
        code = next((c for c in (self._code_from(u) for u in homepages) if c), None)
        if code is None and client is not None:
            for tmpl in self.spec.get("resolve_by_fetching") or []:
                for hp in homepages[:1]:
                    p = urlparse(hp)
                    url = tmpl.format(origin=f"{p.scheme or 'https'}://{p.netloc}", homepage=hp)
                    res = client.get_page(url)
                    fetched.append(res)
                    if res.status.stops_journal:
                        return None, fetched
                    code = self._code_from(res.final_url) or (
                        next(
                            (c for c in (self._code_from(lk.url) for lk in extract_links(res.text, res.final_url)) if c),
                            None,
                        )
                        if res.ok
                        else None
                    )
                    if code:
                        break
                if code:
                    break
        if code is None and self.spec.get("code_from_title") == "slug" and ident.title:
            code = slug(ident.title)
        if code is None:
            return None, fetched
        origin = ""
        if homepages:
            p = urlparse(homepages[0])
            origin = f"{p.scheme or 'https'}://{p.netloc}"
        return {"code": code, "CODE": code.upper(), "issn": (ident.issns or [""])[0], "origin": origin}, fetched

    def pages(self, values: dict[str, str]) -> list[PageRef]:
        return [
            PageRef(tmpl.format(**values), page_type, f"adapter:{self.id}", self.js_required)
            for page_type, tmpl in (self.spec.get("pages") or {}).items()
        ]


OJS_GENERATOR = re.compile(r'<meta[^>]+name="generator"[^>]+content="Open Journal Systems', re.IGNORECASE)


class OjsAdapter(Adapter):
    """Open Journal Systems sites: {base}/about/submissions holds the author guidelines."""

    def matches(self, ident: JournalIdentity) -> bool:
        if ident.is_ojs:
            return True
        return any("/index.php/" in (u or "") for u in [ident.homepage_url, *ident.official_homepages.values()])

    @staticmethod
    def base_from_url(url: str) -> str | None:
        m = re.match(r"(https?://[^/]+(?:/[^/?#]+)*?/index\.php/[^/?#]+)", url)
        return m.group(1) if m else None

    def resolve(
        self, ident: JournalIdentity, client: PoliteClient | None
    ) -> tuple[dict[str, str] | None, list[FetchResult]]:
        homepages = [u for u in [ident.homepage_url, *ident.official_homepages.values()] if u]
        fetched: list[FetchResult] = []
        base = next((b for b in (self.base_from_url(u) for u in homepages) if b), None)
        if base is None and client is not None and homepages:
            res = client.get_page(homepages[0])
            fetched.append(res)
            if res.ok:
                base = self.base_from_url(res.final_url)
                if base is None:
                    links = extract_links(res.text, res.final_url)
                    about = next((lk.url for lk in links if re.search(r"/about/submissions/?$", lk.url)), None)
                    if about:
                        base = about.rsplit("/about/submissions", 1)[0]
                    elif OJS_GENERATOR.search(res.text):
                        base = res.final_url.rstrip("/")
        if base is None:
            return None, fetched
        return {"ojs_base": base.rstrip("/"), "code": "", "CODE": "", "issn": "", "origin": ""}, fetched


def load_adapters(publishers_cfg: dict[str, Any]) -> list[Adapter]:
    """Adapters in file order; OJS is tried after the named publishers."""
    named: list[Adapter] = []
    ojs: list[Adapter] = []
    for adapter_id, spec in (publishers_cfg.get("publishers") or {}).items():
        (ojs if spec.get("ojs") else named).append(
            OjsAdapter(adapter_id, spec) if spec.get("ojs") else Adapter(adapter_id, spec)
        )
    return named + ojs


def find_adapter(adapters: list[Adapter], ident: JournalIdentity) -> Adapter | None:
    return next((a for a in adapters if a.matches(ident)), None)
