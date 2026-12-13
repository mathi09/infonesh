"""Polite HTTP access to public pages and bibliographic APIs (Section 4, rule 8).

- Honest User-Agent with the system name and a contact email. No contact email: nothing is sent.
- robots.txt is read and obeyed for web pages (RFC 9309: 4xx means no rules, 5xx or no answer means stay away).
- At most one request per second per domain, shared between processes when Redis is in use.
- A 403, bot challenge, CAPTCHA or login wall stops the request. There are no retries, proxies,
  CAPTCHA solving or browser disguises. The caller marks the journal "Could not access automatically".
- Redirects are followed by hand so every hop passes the same robots.txt and rate checks.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
import urllib.robotparser
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from enum import Enum
from html import unescape
from typing import Any, Protocol
from urllib.parse import urlencode, urljoin, urlparse, urlunparse

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle, load_config

log = get_logger(__name__)

MAX_REDIRECTS = 5
API_HOSTS = {"api.crossref.org", "api.openalex.org", "doaj.org", "api.elsevier.com"}


class AccessStatus(str, Enum):
    """Outcome of one request, as stored with every source page."""

    OK = "ok"
    BLOCKED = "blocked"  # HTTP 403 or similar refusal
    BOT_CHALLENGE = "bot_challenge"
    CAPTCHA = "captcha"
    LOGIN_WALL = "login_wall"
    ROBOTS_DISALLOWED = "robots_disallowed"
    RATE_LIMITED = "rate_limited"
    NOT_FOUND = "not_found"
    TIMEOUT = "timeout"
    ERROR = "error"
    TOO_LARGE = "too_large"

    @property
    def stops_journal(self) -> bool:
        """Statuses that mean the site does not want automated access: stop and offer the manual route."""
        return self in {
            AccessStatus.BLOCKED,
            AccessStatus.BOT_CHALLENGE,
            AccessStatus.CAPTCHA,
            AccessStatus.LOGIN_WALL,
            AccessStatus.ROBOTS_DISALLOWED,
            AccessStatus.RATE_LIMITED,
        }


class ConnectorNotConfigured(RuntimeError):
    """Raised when the contact email is missing, so no outside service may be contacted."""


@dataclass
class FetchResult:
    """One fetched URL. Body is empty unless the status is OK."""

    url: str
    final_url: str
    status: AccessStatus
    http_status: int | None = None
    content_type: str | None = None
    body: bytes = b""
    reason: str | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    retry_after: float | None = None  # seconds, from a Retry-After header on 429 or 503

    @property
    def ok(self) -> bool:
        return self.status == AccessStatus.OK

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    @property
    def content_hash(self) -> str | None:
        return hashlib.sha256(self.body).hexdigest() if self.body else None

    def json(self) -> Any:
        import json

        return json.loads(self.body)


class RateLimiter(Protocol):
    def wait(self, host: str) -> None: ...


class LocalRateLimiter:
    """Per-process limiter: one request per `interval` seconds per host."""

    def __init__(
        self, interval: float, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep
    ):
        self.interval, self.clock, self.sleep = interval, clock, sleep
        self._next: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str) -> None:
        with self._lock:
            now = self.clock()
            start = max(now, self._next.get(host, 0.0))
            self._next[host] = start + self.interval
        if start > now:
            self.sleep(start - now)


class RedisRateLimiter:
    """Limiter shared by the API and all workers through Redis (used when jobs run on Celery)."""

    def __init__(self, url: str, interval: float):
        import redis

        self.r = redis.Redis.from_url(url)
        self.ms = max(1, int(interval * 1000))

    def wait(self, host: str) -> None:
        key = f"mr:rate:{host}"
        while not self.r.set(key, "1", nx=True, px=self.ms):
            ttl = self.r.pttl(key)
            time.sleep(max(ttl, 50) / 1000)


_shared_limiter: RateLimiter | None = None
_limiter_lock = threading.Lock()


def shared_limiter(settings: Settings) -> RateLimiter:
    """The process-wide limiter (Redis-backed when jobs run on Celery)."""
    global _shared_limiter
    with _limiter_lock:
        if _shared_limiter is None:
            if settings.job_backend == "celery":
                try:
                    _shared_limiter = RedisRateLimiter(settings.redis_url, settings.connector_min_interval_seconds)
                except Exception:  # noqa: BLE001 - fall back to a local limiter rather than failing the request
                    _shared_limiter = LocalRateLimiter(settings.connector_min_interval_seconds)
            else:
                _shared_limiter = LocalRateLimiter(settings.connector_min_interval_seconds)
        return _shared_limiter


def visible_text(html: str) -> str:
    """Rough visible text of an HTML page (used only to tell a real page from a challenge page)."""
    body = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", body))).strip()


def classify_response(
    http_status: int, final_url: str, content_type: str | None, body: bytes, markers: dict[str, Any]
) -> tuple[AccessStatus, str | None]:
    """Decide whether a response is usable or a refusal (403, challenge, CAPTCHA, login wall)."""
    is_html = content_type is None or "html" in content_type or "xml" in content_type
    html = body[:400_000].decode("utf-8", errors="ignore") if is_html else ""
    low = html.lower()
    title_m = re.search(r"<title[^>]*>(.*?)</title>", low, re.DOTALL)
    title = unescape(title_m.group(1)).strip() if title_m else ""
    challenge = any(t in title for t in markers.get("challenge_titles", [])) or any(
        m in low for m in markers.get("challenge_html", [])
    )
    captcha = any(m in low for m in markers.get("captcha_html", []))
    path = urlparse(final_url).path.lower()
    login_url = any(re.search(rf"(^|/){re.escape(w)}(/|$|\.)", path) for w in markers.get("login_url_words", []))
    password = any(m in low for m in markers.get("login_html", []))
    real_page = len(visible_text(html)) >= int(markers.get("min_visible_text_for_real_page", 2500)) if html else True

    if http_status == 401:
        return AccessStatus.LOGIN_WALL, "http_401"
    if http_status in (403, 429, 503) or http_status >= 400:
        if captcha:
            return AccessStatus.CAPTCHA, f"http_{http_status}"
        if challenge:
            return AccessStatus.BOT_CHALLENGE, f"http_{http_status}"
        if http_status == 403:
            return AccessStatus.BLOCKED, "http_403"
        if http_status == 429:
            return AccessStatus.RATE_LIMITED, "http_429"
        if http_status in (404, 410):
            return AccessStatus.NOT_FOUND, f"http_{http_status}"
        return AccessStatus.ERROR, f"http_{http_status}"
    if html and not real_page:
        if captcha:
            return AccessStatus.CAPTCHA, "captcha_page"
        if challenge:
            return AccessStatus.BOT_CHALLENGE, "challenge_page"
    if html and (login_url or (password and not real_page)):
        return AccessStatus.LOGIN_WALL, "login_page"
    return AccessStatus.OK, None


def parse_retry_after(value: str | None) -> float | None:
    """Seconds to wait from a Retry-After header (delta-seconds or HTTP date); None when absent or unreadable."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _with_query(url: str, extra: dict[str, str]) -> str:
    p = urlparse(url)
    q = (p.query + "&" if p.query else "") + urlencode(extra)
    return urlunparse(p._replace(query=q))


class PoliteClient:
    """The only way the connector talks to the outside world."""

    def __init__(
        self,
        settings: Settings | None = None,
        config: ConfigBundle | None = None,
        transport: httpx.BaseTransport | None = None,
        limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.settings = settings or get_settings()
        if not self.settings.contact_email.strip():
            raise ConnectorNotConfigured("CONTACT_EMAIL is not set")
        cfg = config or load_config()
        self.markers: dict[str, Any] = cfg.get_path("connector:block_markers", {})
        self.robots_ttl = float(cfg.get_path("connector:robots_cache_hours", 24)) * 3600
        self.limiter = limiter or (shared_limiter(self.settings) if transport is None else LocalRateLimiter(0.0))
        self.sleep = sleep
        self.client = httpx.Client(
            transport=transport,
            timeout=self.settings.connector_timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": self.settings.user_agent, "Accept-Language": "en, ms;q=0.8"},
        )
        self._robots: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None, bool]] = {}

    @property
    def user_agent(self) -> str:
        return self.settings.user_agent

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> PoliteClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # robots.txt --------------------------------------------------------------------------------
    def robots_allows(self, url: str) -> bool:
        """True when robots.txt allows our User-Agent to fetch the URL."""
        p = urlparse(url)
        origin = f"{p.scheme}://{p.netloc}"
        cached = self._robots.get(origin)
        if cached is None or time.time() - cached[0] > self.robots_ttl:
            rp: urllib.robotparser.RobotFileParser | None = None
            deny_all = False
            self.limiter.wait(_host(url))
            try:
                r = self.client.get(origin + "/robots.txt", follow_redirects=True)
                if r.status_code < 300:
                    rp = urllib.robotparser.RobotFileParser()
                    rp.parse(r.text.splitlines())
                elif r.status_code >= 500:
                    deny_all = True
            except httpx.HTTPError:
                deny_all = True
            cached = (time.time(), rp, deny_all)
            self._robots[origin] = cached
        _, rp, deny_all = cached
        if deny_all:
            return False
        return True if rp is None else rp.can_fetch(self.settings.user_agent_name, url)

    # requests ------------------------------------------------------------------------------------
    def get_page(self, url: str, accept: str = "text/html,application/pdf,*/*;q=0.5") -> FetchResult:
        """Fetch a public web page. robots.txt applies; refusals stop without retrying."""
        return self._get(url, is_api=False, accept=accept, params=None, headers=None)

    def get_api(
        self, url: str, params: dict[str, str] | None = None, headers: dict[str, str] | None = None, retries: int = 3
    ) -> FetchResult:
        """Call a bibliographic API, following its etiquette. Retries 429 and 5xx with backoff."""
        params = dict(params or {})
        host = _host(url)
        if host == "api.crossref.org":
            params.setdefault("mailto", self.settings.contact_email)
        if host == "api.openalex.org" and self.settings.openalex_api_key:
            params.setdefault("api_key", self.settings.openalex_api_key)
        attempt = 0
        while True:
            res = self._get(url, is_api=True, accept="application/json", params=params, headers=headers)
            retryable = res.http_status in (429, 500, 502, 503, 504) or res.status == AccessStatus.TIMEOUT
            if not retryable or attempt >= retries:
                return res
            attempt += 1
            wait = 2.0**attempt
            if res.retry_after is not None:
                wait = max(wait, res.retry_after)
            self.sleep(min(60.0, wait))

    def _get(
        self, url: str, is_api: bool, accept: str, params: dict[str, str] | None, headers: dict[str, str] | None
    ) -> FetchResult:
        current = _with_query(url, params) if params else url
        for _ in range(MAX_REDIRECTS + 1):
            if urlparse(current).scheme not in ("http", "https"):
                return FetchResult(url, current, AccessStatus.ERROR, reason="unsupported_scheme")
            if not is_api and not self.robots_allows(current):
                return FetchResult(url, current, AccessStatus.ROBOTS_DISALLOWED, reason="robots_txt")
            self.limiter.wait(_host(current))
            try:
                with self.client.stream("GET", current, headers={"Accept": accept, **(headers or {})}) as r:
                    if r.is_redirect and r.headers.get("location"):
                        current = urljoin(current, r.headers["location"])
                        continue
                    chunks: list[bytes] = []
                    size = 0
                    for chunk in r.iter_bytes():
                        size += len(chunk)
                        if size > self.settings.connector_max_bytes:
                            return FetchResult(url, str(r.url), AccessStatus.TOO_LARGE, r.status_code, reason="too_large")
                        chunks.append(chunk)
                    body = b"".join(chunks)
                    ctype = r.headers.get("content-type", "").split(";")[0].strip().lower() or None
                    status, reason = classify_response(r.status_code, str(r.url), ctype, body, self.markers)
                    if is_api and status in (AccessStatus.BOT_CHALLENGE, AccessStatus.LOGIN_WALL) and r.status_code < 400:
                        status, reason = AccessStatus.OK, None  # JSON APIs: the HTML markers do not apply
                    log.info("GET %s -> %s %s", _host(current), r.status_code, status.value)
                    return FetchResult(
                        url,
                        str(r.url),
                        status,
                        r.status_code,
                        ctype,
                        body if status == AccessStatus.OK else b"",
                        reason,
                        retry_after=parse_retry_after(r.headers.get("retry-after")),
                    )
            except httpx.TimeoutException:
                return FetchResult(url, current, AccessStatus.TIMEOUT, reason="timeout")
            except httpx.HTTPError as exc:
                return FetchResult(url, current, AccessStatus.ERROR, reason=type(exc).__name__)
        return FetchResult(url, current, AccessStatus.ERROR, reason="too_many_redirects")
