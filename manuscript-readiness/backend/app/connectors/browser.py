"""Headless Chromium for guideline pages that need JavaScript to show their text (Section 6.3).

Used only when a page fetched with httpx has almost no visible text, or when an adapter says the site
needs JavaScript. The same rules apply as for plain requests:
- the honest User-Agent (no disguise, no stealth plugins, no fingerprint changes);
- robots.txt is checked before the page is opened;
- every request the page makes goes through the per-domain rate limiter (images, fonts, media and
  style sheets are not loaded at all, to keep the number of requests low);
- a 403, bot challenge, CAPTCHA or login wall ends the attempt.
"""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlparse

from app.connectors.http import AccessStatus, FetchResult, PoliteClient, classify_response
from app.core.logging import get_logger

log = get_logger(__name__)

SKIPPED_RESOURCES = {"image", "font", "media", "stylesheet"}


def browser_available(client: PoliteClient) -> bool:
    """True when rendering is switched on and Playwright can be imported."""
    if not client.settings.render_js_pages:
        return False
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        return False
    return True


def render_page(client: PoliteClient, url: str, timeout_s: float = 60.0) -> FetchResult:
    """Open a page in headless Chromium and return the rendered HTML as a FetchResult."""
    if not client.robots_allows(url):
        return FetchResult(url, url, AccessStatus.ROBOTS_DISALLOWED, reason="robots_txt")
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    def throttle(route) -> None:  # type: ignore[no-untyped-def]
        req = route.request
        if req.resource_type in SKIPPED_RESOURCES:
            route.abort()
            return
        client.limiter.wait((urlparse(req.url).hostname or "").lower())
        route.continue_()

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, executable_path=client.settings.chromium_executable or None)
            try:
                context = browser.new_context(user_agent=client.user_agent, java_script_enabled=True)
                page = context.new_page()
                page.route("**/*", throttle)
                response = page.goto(url, wait_until="networkidle", timeout=timeout_s * 1000)
                html = page.content()
                final_url = page.url
                http_status = response.status if response else 0
                ctype = (response.headers.get("content-type", "") if response else "").split(";")[0].strip() or "text/html"
            finally:
                browser.close()
    except PlaywrightError as exc:
        reason = "timeout" if "Timeout" in str(exc) else "browser_error"
        log.info("browser render failed", extra={"url": url, "reason": reason})
        return FetchResult(url, url, AccessStatus.TIMEOUT if reason == "timeout" else AccessStatus.ERROR, reason=reason)

    body = html.encode("utf-8")
    status, reason = classify_response(http_status or 200, final_url, ctype, body, client.markers)
    return FetchResult(
        url,
        final_url,
        status,
        http_status,
        ctype,
        body if status == AccessStatus.OK else b"",
        reason,
        datetime.now(UTC),
    )
