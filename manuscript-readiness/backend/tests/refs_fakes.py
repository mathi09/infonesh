"""A fake Crossref and OpenAlex for reference-verification tests, built from the answers saved on 11 December 2026.

A request is answered from the saved file with the same URL and parameters (mailto and api_key ignored).
Anything not saved answers as the live service would for an unknown work: 404 for a DOI, an empty list for a search.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

from app.checks.refs.verify import verify_references
from app.connectors.http import PoliteClient
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.models.refcheck import ReferenceVerification
from tests.connector_fakes import fake_settings

REFS = Path(__file__).resolve().parent / "fixtures" / "refs"
IGNORED = {"mailto", "api_key"}


def _key(url: str, params: dict[str, str]) -> tuple[str, tuple[tuple[str, str], ...]]:
    """DOIs are case-insensitive, so the path is compared in lower case and without percent-encoding."""
    return unquote(url).rstrip("/").lower(), tuple(sorted((k, v) for k, v in params.items() if k not in IGNORED))


def _load() -> dict[tuple[str, tuple[tuple[str, str], ...]], tuple[int, Any]]:
    index: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[int, Any]] = {}
    for f in sorted(REFS.glob("*/*.json")):
        w = json.loads(f.read_text())
        index[_key(w["request"]["url"], w["request"]["params"])] = (int(w["status"]), w["body"])
    return index


_INDEX: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[int, Any]] | None = None


@dataclass
class FakeBibliographicWeb:
    """Serves the saved answers. `overrides` replaces answers by URL path (e.g. to simulate a 429 or 503)."""

    overrides: dict[str, tuple[int, Any, dict[str, str]]] = field(default_factory=dict)
    requests: list[httpx.Request] = field(default_factory=list)
    down: set[str] = field(default_factory=set)  # hosts that time out

    def handler(self, request: httpx.Request) -> httpx.Response:
        global _INDEX
        if _INDEX is None:
            _INDEX = _load()
        self.requests.append(request)
        host = request.url.host
        if host in self.down:
            raise httpx.ConnectTimeout("simulated timeout", request=request)
        path = request.url.path
        if path in self.overrides:
            status, body, headers = self.overrides[path]
            return (
                httpx.Response(status, json=body, headers=headers)
                if not isinstance(body, str)
                else httpx.Response(status, text=body, headers=headers)
            )
        params = dict(request.url.params)
        hit = _INDEX.get(_key(str(request.url.copy_with(query=None)), params))
        if hit is not None:
            status, body = hit
            if isinstance(body, str):
                return httpx.Response(status, text=body, headers={"content-type": "text/plain"})
            return httpx.Response(status, json=body)
        if path.rstrip("/") == "/works":  # a search nobody saved: no results
            if host == "api.crossref.org":
                return httpx.Response(200, json={"status": "ok", "message": {"items": [], "total-results": 0}})
            return httpx.Response(200, json={"meta": {"count": 0}, "results": []})
        if host == "api.crossref.org":
            return httpx.Response(404, text="Resource not found.", headers={"content-type": "text/plain"})
        return httpx.Response(404, json={"error": "not found"})

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handler)

    def hits(self, host: str) -> list[httpx.Request]:
        return [r for r in self.requests if r.url.host == host]


def make_refs_client(web: FakeBibliographicWeb, config: ConfigBundle, **settings: Any) -> PoliteClient:
    return PoliteClient(fake_settings(**settings), config, transport=web.transport(), sleep=lambda _s: None)


def fake_verification(ms: Manuscript, config: ConfigBundle) -> ReferenceVerification:
    """Verify a manuscript's references against the saved answers (no network, no database cache)."""
    web = FakeBibliographicWeb()
    with make_refs_client(web, config) as client:
        return ReferenceVerification(checks=verify_references(ms.references, client, None, config))
