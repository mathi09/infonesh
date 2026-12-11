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

    def complete_json(self, system: str, user: str, schema: type[T]) -> AIResult[T]:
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


def estimated_cost(settings: Settings, tokens_in: int, tokens_out: int) -> float | None:
    """Cost in USD from the configured prices; None when prices are not set (never a guess)."""
    if settings.ai_price_input_per_mtok_usd is None or settings.ai_price_output_per_mtok_usd is None:
        return None
    return round(
        tokens_in / 1e6 * settings.ai_price_input_per_mtok_usd + tokens_out / 1e6 * settings.ai_price_output_per_mtok_usd, 6
    )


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
    ev = UsageEvent(
        user_id=user_id,
        run_id=run_id,
        kind="ai_call",
        module=module,
        model=result.model if result else settings.ai_model,
        prompt_version=prompt.id,
        tokens_in=tin,
        tokens_out=tout,
        ai_cost_usd=estimated_cost(settings, tin, tout),
    )
    db.add(ev)
    return ev
