"""Application settings, read from environment variables or the .env file.

Nothing here is hardcoded per deployment: every value can be overridden in .env.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings. See .env.example for documentation of each value."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", BACKEND_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,  # "KEY=" in .env means "use the default", so optional numbers can be left blank
    )

    app_name: str = "Manuscript Readiness Checker (working name)"
    app_env: str = Field(default="development", description="development | test | production")

    database_url: str = f"sqlite:///{BACKEND_DIR / 'dev.db'}"
    redis_url: str = "redis://localhost:6379/0"
    job_backend: str = Field(default="celery", description="celery | thread (in-process, no Redis) | sync (tests)")

    storage_dir: Path = BACKEND_DIR / "storage"
    config_dir: Path = BACKEND_DIR / "config"

    # 32-byte key, base64 encoded. Generate with: python -m app.core.crypto --new-key
    encryption_key: str = ""

    retention_days: int = 30
    max_upload_mb: int = 20
    max_pdf_pages: int = 300
    # Optional GROBID service for PDF reference parsing (your own container, e.g. http://localhost:8070). Empty: off.
    grobid_url: str = ""
    grobid_timeout_seconds: float = 60.0
    max_journals_per_run: int = 5
    # Phase 7: most manuscripts in one batch review. Each manuscript also counts against RATE_LIMIT_AI.
    max_batch_size: int = 10
    cors_origins: list[str] = ["http://localhost:3000"]

    # Development and tests only: requests without a session act as this user (a Master Admin). Refused in
    # production. Leave it off to use the sign-in pages in development too.
    dev_user_login: bool = False
    dev_user_email: str = "dev-user@localhost"

    # Sign-in (Phase 6)
    public_base_url: str = "http://localhost:3000"  # used for links in emails and the CSRF origin check
    session_days: int = 14
    session_cookie_name: str = "mr_session"
    password_min_length: int = 10
    require_email_verification: bool = True
    verify_token_hours: int = 48
    reset_token_minutes: int = 60

    # Email. With no SMTP_HOST, messages are written to STORAGE_DIR/outbox as .eml files (development).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    smtp_ssl: bool = False
    mail_from: str = ""

    # Rate limits: "<count>/<seconds>". memory works for one API process; redis is shared by every process.
    rate_limit_backend: str = "memory"  # memory | redis
    rate_limit_login: str = "10/900"  # per IP address and per email
    rate_limit_register: str = "5/3600"  # per IP address
    rate_limit_email: str = "5/3600"  # verification and reset emails, per IP address and per email
    rate_limit_upload: str = "20/3600"  # per user
    rate_limit_ai: str = "10/3600"  # review runs (each can call the AI), per user

    # Journal connector (Phase 2). The contact email goes in the User-Agent and in Crossref's mailto parameter.
    # Empty means the connector refuses to contact any outside service.
    contact_email: str = ""
    user_agent_name: str = "ManuscriptReadinessChecker"
    app_version: str = "0.6"
    connector_min_interval_seconds: float = 1.0  # at most one request per second per domain
    connector_timeout_seconds: float = 20.0
    connector_max_bytes: int = 15 * 1024 * 1024
    render_js_pages: bool = True  # headless Chromium, only for pages that need JavaScript
    chromium_executable: str = ""  # optional path; empty lets Playwright find its own browser
    profile_refresh_days: int = 30
    change_notice_days: int = 90

    # Optional keys for licensed or rate-limited services. Missing keys show "Not checked", never a guess.
    openalex_api_key: str = ""
    elsevier_api_key: str = ""
    elsevier_insttoken: str = ""
    clarivate_api_key: str = ""

    # AI provider (Phase 2 uses it only for requirement extraction). Nothing here is hardcoded in the code.
    ai_provider: str = "anthropic"  # anthropic | openai | gemini | none
    ai_model: str = ""
    # Sampling temperature. Current Claude models and API version 2026-10-21 reject it, so the Claude provider
    # does not send it; it is kept for providers that accept it.
    ai_temperature: float | None = None
    ai_effort: str = ""  # low | medium | high | xhigh | max; empty: the model's default
    ai_fallbacks: str = "default"  # server-side refusal fallback on Claude; empty switches it off
    ai_max_tokens: int = 16000
    ai_timeout_seconds: float = 120.0
    anthropic_api_key: str = ""
    # Explicit, so the SDK never picks up an unrelated ANTHROPIC_BASE_URL from the environment.
    anthropic_base_url: str = "https://api.anthropic.com"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    # Prices per million tokens, from the provider's current price list. Empty: tokens are logged, cost is "Not provided".
    ai_price_input_per_mtok_usd: float | None = None
    ai_price_output_per_mtok_usd: float | None = None
    ai_price_cache_read_per_mtok_usd: float | None = None
    ai_price_cache_write_per_mtok_usd: float | None = None

    @property
    def secure_cookies(self) -> bool:
        """Session cookies are sent over HTTPS only when the public address is HTTPS."""
        return self.public_base_url.lower().startswith("https://")

    @property
    def is_production(self) -> bool:
        """True when running in production, where the development user is disabled."""
        return self.app_env.lower() == "production"

    @property
    def user_agent(self) -> str:
        """Honest User-Agent naming the system and giving a contact email."""
        return (
            f"{self.user_agent_name}/{self.app_version} (+mailto:{self.contact_email}; "
            "pre-submission manuscript checker; reads public author guidelines on demand)"
        )


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings object."""
    return Settings()
