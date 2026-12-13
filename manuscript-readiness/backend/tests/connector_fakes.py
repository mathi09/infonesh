"""A fake web for connector tests: saved API answers and guideline pages, served through httpx.MockTransport.

Nothing here reaches the network. Each request is recorded so tests can check etiquette (User-Agent,
mailto, robots.txt) and that the connector stops after a refusal.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from app.ai.base import AIResult
from app.connectors.http import PoliteClient
from app.core.config import Settings
from app.core.yaml_config import ConfigBundle

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "connector"
API = FIXTURES / "api"
PAGES = FIXTURES / "pages"
CONTACT = "connector-tests@example.org"

OJS_HOME = (
    "<html><head><title>Malaysian Journal of Library &amp; Information Science</title>"
    '<meta name="generator" content="Open Journal Systems 3.3.0.13"></head><body>'
    '<a href="https://mjlis.um.edu.my/index.php/MJLIS/about/submissions">Submissions</a></body></html>'
)
OJS_ABOUT = (
    "<html><head><title>About the Journal</title></head><body><main><h1>About the Journal</h1>"
    "<p>The Malaysian Journal of Library and Information Science publishes research on library and information "
    "science, information management and related fields.</p></main></body></html>"
)


def page(name: str) -> bytes:
    return (PAGES / name).read_bytes()


@dataclass
class Reply:
    status: int = 200
    body: bytes | str = b""
    content_type: str = "text/html; charset=utf-8"
    location: str | None = None


@dataclass
class FakeWeb:
    """Routes keyed by (host, path). Unknown pages answer 404. robots.txt allows everything unless set."""

    routes: dict[tuple[str, str], Reply | Callable[[httpx.Request], Reply]] = field(default_factory=dict)
    robots: dict[str, str] = field(default_factory=dict)
    requests: list[httpx.Request] = field(default_factory=list)

    def add(self, url: str, reply: Reply | Callable[[httpx.Request], Reply]) -> None:
        u = httpx.URL(url)
        self.routes[(u.host, u.path)] = reply

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        host, path = request.url.host, request.url.path
        if path == "/robots.txt":
            return httpx.Response(200, text=self.robots.get(host, "User-agent: *\nAllow: /\n"))
        reply = self.routes.get((host, path))
        if callable(reply):
            reply = reply(request)
        if reply is None:
            return httpx.Response(404, text="Not found", headers={"content-type": "text/plain"})
        headers = {"content-type": reply.content_type}
        if reply.location:
            headers["location"] = reply.location
        body = reply.body.encode() if isinstance(reply.body, str) else reply.body
        return httpx.Response(reply.status, content=body, headers=headers)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)

    def hits(self, host: str, path_prefix: str = "") -> list[httpx.Request]:
        return [r for r in self.requests if r.url.host == host and r.url.path.startswith(path_prefix)]


def _json_file(name: str) -> Reply:
    return Reply(200, (API / name).read_bytes(), "application/json")


def _crossref(request: httpx.Request) -> Reply:
    m = re.match(r"/journals/(\d{4}-\d{3}[\dX])$", request.url.path)
    if m:
        f = API / f"crossref_journal_{m.group(1)}.json"
        return _json_file(f.name) if f.exists() else Reply(404, "Resource not found.", "text/plain")
    return _json_file("crossref_journals_query_technology_management.json")


def _openalex(request: httpx.Request) -> Reply:
    m = re.match(r"/sources/issn:(\d{4}-\d{3}[\dX])$", request.url.path)
    if m:
        f = API / f"openalex_source_{m.group(1)}.json"
        return _json_file(f.name) if f.exists() else Reply(404, '{"error": "not found"}', "application/json")
    return _json_file("openalex_sources_search_technovation.json")


def _doaj(request: httpx.Request) -> Reply:
    if request.url.path.endswith("issn:1932-6203"):
        return _json_file("doaj_issn_1932-6203.json")
    return _json_file("doaj_issn_2071-1050_empty.json")


def standard_web() -> FakeWeb:
    """APIs plus the publisher pages saved on 10 December 2026."""
    web = FakeWeb()
    web.routes[("api.crossref.org", "/journals")] = _crossref
    for issn in ("0921-898X", "0166-4972", "1462-6004", "2071-1050", "1394-6234", "0953-7325", "0018-9391",
                 "0143-2095", "0266-2426", "2192-5372", "9999-9999"):  # fmt: skip
        web.routes[("api.crossref.org", f"/journals/{issn}")] = _crossref
        web.routes[("api.openalex.org", f"/sources/issn:{issn}")] = _openalex
        web.routes[("doaj.org", f"/api/search/journals/issn:{issn}")] = _doaj
    web.routes[("api.openalex.org", "/sources")] = _openalex
    web.routes[("doaj.org", "/api/search/journals/issn:1932-6203")] = _doaj
    # Springer Nature
    web.add(
        "https://link.springer.com/journal/11187/submission-guidelines",
        Reply(body=page("springer_11187_submission_guidelines.html")),
    )
    web.add("https://link.springer.com/journal/11187/aims-and-scope", Reply(body=page("springer_11187_aims_and_scope.html")))
    # MDPI
    web.add(
        "https://www.mdpi.com/journal/sustainability/instructions", Reply(body=page("mdpi_sustainability_instructions.html"))
    )
    web.add("https://www.mdpi.com/journal/sustainability/about", Reply(body=page("mdpi_sustainability_about.html")))
    # OJS (MJLIS): the bare homepage redirects to the journal's OJS base
    web.add("http://mjlis.um.edu.my/", Reply(301, location="https://mjlis.um.edu.my/index.php/MJLIS"))
    web.add("https://mjlis.um.edu.my/index.php/MJLIS", Reply(body=OJS_HOME))
    web.add(
        "https://mjlis.um.edu.my/index.php/MJLIS/about/submissions", Reply(body=page("ojs_mjlis_about_submissions.html"))
    )
    web.add("https://mjlis.um.edu.my/index.php/MJLIS/about", Reply(body=OJS_ABOUT))
    # Emerald: the old homepage redirects to emerald.com, which answers with a bot challenge
    web.add("http://www.emeraldinsight.com/1462-6004.htm",
            Reply(301, location="https://www.emerald.com/insight/publication/issn/1462-6004"))  # fmt: skip
    challenge = Reply(403, page("challenge_emerald_403.html"))
    web.add("https://www.emerald.com/insight/publication/issn/1462-6004", challenge)
    web.add("https://www.emeraldgrouppublishing.com/journal/jsbed", challenge)
    # Wiley: bot challenge
    wiley = Reply(403, page("challenge_wiley_403.html"))
    web.add("https://onlinelibrary.wiley.com/page/journal/10970266/homepage/forauthors.html", wiley)
    web.add("https://onlinelibrary.wiley.com/journal/10970266", wiley)
    # Taylor & Francis: robots.txt disallows the instructions page
    web.robots["www.tandfonline.com"] = "User-agent: *\nDisallow: /action/authorSubmission\n"
    # IEEE: the page loads but its content is drawn by JavaScript
    web.add("https://ieeexplore.ieee.org/xpl/aboutJournal.jsp", Reply(body=page("ieee_xplore_about_journal_js_only.html")))
    return web


def fake_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {"contact_email": CONTACT, "render_js_pages": False, "_env_file": None}
    values.update(overrides)
    return Settings(**values)


def make_client(web: FakeWeb, config: ConfigBundle, settings: Settings | None = None) -> PoliteClient:
    return PoliteClient(settings or fake_settings(), config, transport=web.transport(), sleep=lambda _s: None)


class FakeProvider:
    """Stands in for the AI provider: returns a fixed structured answer, or raises a given error."""

    def __init__(self, answer: Callable[[str], Any] | Any = None, error: Exception | None = None):
        self.answer, self.error = answer, error
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system: str, user: str, schema: type) -> AIResult:
        self.calls.append((system, user))
        if self.error is not None:
            raise self.error
        data = self.answer(user) if callable(self.answer) else self.answer
        return AIResult(data=schema.model_validate(data), model="fake-model", tokens_in=1000, tokens_out=200, attempts=1)


def dump(obj: Any) -> str:
    return json.dumps(obj, indent=1, default=str)
