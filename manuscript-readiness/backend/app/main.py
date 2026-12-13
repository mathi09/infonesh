"""FastAPI application."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import admin, auth, batches, exports, journals, manuscripts, meta, prior_papers, profiles, runs, versions
from app.core import crypto, runtime_settings
from app.core.config import Settings, get_settings
from app.core.i18n import available_locales, t
from app.core.logging import configure_logging

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _allowed_origins(settings: Settings) -> set[str]:
    return {o.rstrip("/").lower() for o in [*settings.cors_origins, settings.public_base_url] if o}


def _refuse_unsafe_production(settings: Settings) -> None:
    """Stop at start-up rather than run production with development shortcuts."""
    if settings.is_production and settings.dev_user_login:
        raise RuntimeError("DEV_USER_LOGIN must be off in production (APP_ENV=production).")
    if settings.is_production and not settings.encryption_key:
        raise RuntimeError("ENCRYPTION_KEY must be set in production.")
    if settings.encryption_key:
        # A malformed key would otherwise surface only at the first upload or saved setting.
        crypto.check_key(settings.encryption_key)


def _forbidden_origin() -> JSONResponse:
    key = "auth.bad_origin"
    return JSONResponse(
        status_code=403,
        content={"detail": {"message_key": key, "params": {}, "message": {loc: t(key, loc) for loc in available_locales()}}},
    )


def create_app() -> FastAPI:
    """Build the API application."""
    configure_logging()
    settings = get_settings()
    _refuse_unsafe_production(settings)
    app = FastAPI(
        title=settings.app_name,
        version="0.6.0",
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Cross-site request check, admin settings refresh and security headers."""
        if request.method in UNSAFE_METHODS:
            # Browsers send Origin on every cross-site POST; a request from another site is refused, so a page
            # elsewhere cannot use a signed-in person's cookie. Requests without Origin (scripts, tests) pass.
            origin = (request.headers.get("origin") or "").rstrip("/").lower()
            if (origin and origin != "null" and origin not in _allowed_origins(get_settings())) or (
                request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return _forbidden_origin()
            if origin == "null":
                return _forbidden_origin()
        runtime_settings.maybe_refresh()
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    for module in (auth, admin, meta, manuscripts, profiles, runs, batches, exports, versions, prior_papers, journals):
        app.include_router(module.router)
    return app


app = create_app()
