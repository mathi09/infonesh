"""Provider-agnostic AI interface (Section 9).

Every AI call returns JSON validated against a Pydantic schema. Model name and output limits come from
environment variables. Callers record tokens and cost per module with record_usage().
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class AIError(RuntimeError):
    """Base class. `key` is an i18n message key shown to the user; each subclass has a default."""

    key = "ai.error"

    def __init__(self, key: str | None = None, detail: str | None = None):
        if key:
            self.key = key
        super().__init__(detail or self.key)


class AIUnavailable(AIError):
    """The provider is not configured, not implemented, or could not be reached."""

    key = "ai.unavailable"


class AIRefused(AIError):
    """The model declined the request (stop reason 'refusal')."""

    key = "ai.refused"


class AIInvalidOutput(AIError):
    """The output did not match the schema, or was cut off, after the retry."""

    key = "ai.invalid_output"


@dataclass
class AIResult(Generic[T]):
    data: T
    model: str
    tokens_in: int
    tokens_out: int
    attempts: int = 1
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


class AIProvider(Protocol):
    """What every provider offers."""

    name: str
    model: str

    def complete_json(self, system: str, user: str, schema: type[T], cached_prefix: str | None = None) -> AIResult[T]:
        """Send one request and return the response parsed into `schema`.

        `cached_prefix` is text sent before `system` that is identical across several requests of one run (the
        shared review rules and the manuscript). Providers that support prompt caching mark it for caching;
        others simply put it in front of the system text.
        """
        ...
