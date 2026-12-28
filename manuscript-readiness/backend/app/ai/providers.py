"""Choosing the configured AI provider, prompt templates, and usage logging."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.ai.base import AIProvider, AIResult, AIUnavailable
from app.core.config import Settings, get_settings
from app.models.orm import UsageEvent

T = TypeVar("T", bound=BaseModel)
PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


class NotImplementedProvider:
    """OpenAI and Google Gemini: planned, not available yet. Calls fail clearly instead of pretending to work."""

    def __init__(self, name: str, settings: Settings):
        self.name = name
        self.model = settings.ai_model

    def complete_json(self, system: str, user: str, schema: type[T], cached_prefix: str | None = None) -> AIResult[T]:
        raise AIUnavailable("ai.provider_not_available", f"The {self.name} provider is not available yet")


def get_provider(settings: Settings | None = None) -> AIProvider:
    """The configured provider. Raises AIUnavailable when AI is switched off or not configured."""
    settings = settings or get_settings()
    name = (settings.ai_provider or "none").lower()
    if name == "none":
        raise AIUnavailable("ai.not_configured", "AI_PROVIDER is none")
    if name == "anthropic":
        from app.ai.anthropic_provider import AnthropicProvider

        return AnthropicProvider(settings)
    if name in ("openai", "gemini"):
        return NotImplementedProvider(name, settings)
    raise AIUnavailable("ai.not_configured", f"Unknown AI_PROVIDER {name!r}")


def ai_status(settings: Settings | None = None) -> dict[str, object]:
    """For the interface: is AI available, which provider and model (no keys)."""
    settings = settings or get_settings()
    try:
        provider = get_provider(settings)
    except AIUnavailable as exc:
        return {"available": False, "provider": settings.ai_provider, "model": settings.ai_model or None, "reason": exc.key}
    available = not isinstance(provider, NotImplementedProvider)
    return {
        "available": available,
        "provider": provider.name,
        "model": provider.model,
        "reason": None if available else "ai.provider_not_available",
    }


@dataclass
class Prompt:
    """A versioned prompt template from /prompts/<name>/<version>.md."""

    name: str
    version: str
    system: str
    user: str

    @property
    def id(self) -> str:
        return f"{self.name}/{self.version}"

    def render(self, **values: str) -> tuple[str, str]:
        def fill(text: str) -> str:
            return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], text)

        return fill(self.system), fill(self.user)


def load_prompt(name: str, version: str) -> Prompt:
    """Read a prompt file. It holds a '## System' part and a '## User' part; {{name}} marks a value."""
    text = (PROMPTS_DIR / name / f"{version}.md").read_text(encoding="utf-8")
    parts = re.split(r"^## (System|User)\s*$", text, flags=re.MULTILINE)
    sections = {parts[i].lower(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    if "system" not in sections or "user" not in sections:
        raise ValueError(f"Prompt {name}/{version} needs '## System' and '## User' parts")
    return Prompt(name, version, sections["system"], sections["user"])


def estimated_cost(
    settings: Settings, tokens_in: int, tokens_out: int, cache_read: int = 0, cache_write: int = 0
) -> float | None:
    """Cost in USD from the configured prices; None when prices are not set (never a guess).

    Cached input is priced with AI_PRICE_CACHE_READ_PER_MTOK_USD and AI_PRICE_CACHE_WRITE_PER_MTOK_USD; when those
    are not set it is priced as ordinary input, which overstates the cost rather than understating it.
    """
    pin, pout = settings.ai_price_input_per_mtok_usd, settings.ai_price_output_per_mtok_usd
    if pin is None or pout is None:
        return None
    p_read = settings.ai_price_cache_read_per_mtok_usd if settings.ai_price_cache_read_per_mtok_usd is not None else pin
    p_write = settings.ai_price_cache_write_per_mtok_usd if settings.ai_price_cache_write_per_mtok_usd is not None else pin
    total = tokens_in * pin + tokens_out * pout + cache_read * p_read + cache_write * p_write
    return round(total / 1e6, 6)


def record_usage(
    db: Session,
    *,
    user_id: str,
    module: str,
    prompt: Prompt,
    result: AIResult[T] | None,
    run_id: str | None = None,
    settings: Settings | None = None,
) -> UsageEvent:
    """Log tokens and estimated cost for one AI call (metadata only, never content)."""
    settings = settings or get_settings()
    tin = result.tokens_in if result else 0
    tout = result.tokens_out if result else 0
    cread = result.cache_read_tokens if result else 0
    cwrite = result.cache_write_tokens if result else 0
    ev = UsageEvent(
        user_id=user_id,
        run_id=run_id,
        kind="ai_call",
        module=module,
        model=result.model if result else settings.ai_model,
        prompt_version=prompt.id,
        tokens_in=tin + cread + cwrite,
        tokens_out=tout,
        ai_cost_usd=estimated_cost(settings, tin, tout, cread, cwrite),
    )
    db.add(ev)
    return ev
