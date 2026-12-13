"""Claude through the official Anthropic Python SDK.

- Structured outputs (`messages.parse` with a Pydantic schema), so the reply is JSON of the right shape.
  It is validated again with Pydantic; one more attempt is made when it does not validate.
- Model, effort and max tokens come from the environment (AI_MODEL, AI_EFFORT, AI_MAX_TOKENS).
- Sampling temperature is not sent: current Claude models and the API version this SDK sends reject it.
- A server-side refusal fallback is requested unless AI_FALLBACKS is empty.
- The key and base URL are passed explicitly, so the SDK never picks up other credentials on the machine.
- A `cached_prefix` (shared rules and manuscript text, the same for several modules of one run) is sent as the first
  system block with `cache_control`, so later modules read it from Anthropic's prompt cache.
"""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.base import AIInvalidOutput, AIRefused, AIResult, AIUnavailable
from app.core.config import Settings
from app.core.logging import get_logger

log = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    """AIProvider implementation for Claude."""

    name = "anthropic"

    def __init__(self, settings: Settings, client: Any | None = None):
        if not settings.ai_model:
            raise AIUnavailable("ai.not_configured", "AI_MODEL is not set")
        if client is None:
            if not settings.anthropic_api_key:
                raise AIUnavailable("ai.not_configured", "ANTHROPIC_API_KEY is not set")
            import anthropic

            client = anthropic.Anthropic(
                api_key=settings.anthropic_api_key,
                base_url=settings.anthropic_base_url,
                timeout=settings.ai_timeout_seconds,
                max_retries=2,
            )
        self.client = client
        self.settings = settings
        self.model = settings.ai_model

    def _request(self, system: str, user: str, schema: type[T], cached_prefix: str | None = None) -> Any:
        system_param: Any = system
        if cached_prefix:
            system_param = [
                {"type": "text", "text": cached_prefix, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": system},
            ]
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.settings.ai_max_tokens,
            "system": system_param,
            "messages": [{"role": "user", "content": user}],
            "output_format": schema,
        }
        if self.settings.ai_effort:
            kwargs["output_config"] = {"effort": self.settings.ai_effort}
        if self.settings.ai_fallbacks:
            return self.client.beta.messages.parse(betas=[FALLBACK_BETA], fallbacks=self.settings.ai_fallbacks, **kwargs)
        return self.client.messages.parse(**kwargs)

    def complete_json(self, system: str, user: str, schema: type[T], cached_prefix: str | None = None) -> AIResult[T]:
        import anthropic

        tokens_in = tokens_out = cache_read = cache_write = 0
        for attempt in (1, 2):
            try:
                response = self._request(system, user, schema, cached_prefix)
            except anthropic.AuthenticationError as exc:
                raise AIUnavailable("ai.auth_failed", str(exc)) from exc
            except anthropic.PermissionDeniedError as exc:
                raise AIUnavailable("ai.auth_failed", str(exc)) from exc
            except anthropic.NotFoundError as exc:
                raise AIUnavailable("ai.model_not_found", str(exc)) from exc
            except anthropic.RateLimitError as exc:
                raise AIUnavailable("ai.rate_limited", str(exc)) from exc
            except anthropic.BadRequestError as exc:
                raise AIUnavailable("ai.bad_request", str(exc)) from exc
            except anthropic.APIStatusError as exc:
                raise AIUnavailable("ai.unavailable", f"HTTP {exc.status_code}") from exc
            except anthropic.APIConnectionError as exc:
                raise AIUnavailable("ai.unavailable", str(exc)) from exc
            except ValidationError:
                log.warning("AI output did not match the schema", extra={"attempt": attempt})
                if attempt == 2:
                    raise AIInvalidOutput("ai.invalid_output") from None
                continue

            usage = getattr(response, "usage", None)
            tokens_in += int(getattr(usage, "input_tokens", 0) or 0)
            tokens_out += int(getattr(usage, "output_tokens", 0) or 0)
            cache_read += int(getattr(usage, "cache_read_input_tokens", 0) or 0)
            cache_write += int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
            if response.stop_reason == "refusal":
                raise AIRefused("ai.refused")
            if response.stop_reason == "max_tokens":
                log.warning("AI output cut off at max_tokens", extra={"attempt": attempt})
                if attempt == 2:
                    raise AIInvalidOutput("ai.output_truncated")
                continue
            parsed = getattr(response, "parsed_output", None)
            if parsed is None:
                if attempt == 2:
                    raise AIInvalidOutput("ai.invalid_output")
                continue
            try:
                data = schema.model_validate(parsed.model_dump() if isinstance(parsed, BaseModel) else parsed)
            except ValidationError:
                if attempt == 2:
                    raise AIInvalidOutput("ai.invalid_output") from None
                continue
            return AIResult(
                data, str(getattr(response, "model", self.model)), tokens_in, tokens_out, attempt, cache_read, cache_write
            )
        raise AIInvalidOutput("ai.invalid_output")
