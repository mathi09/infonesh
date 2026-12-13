"""Issue model shared by every check module."""

from __future__ import annotations

import hashlib
import re
import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator

MAX_QUOTE_WORDS = 30


class EvidenceType(str, Enum):
    RULE = "Rule"
    DATABASE = "Database"
    AI = "AI"


class Severity(str, Enum):
    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"
    SUGGESTION = "Suggestion"


class Certainty(str, Enum):
    """Confirmed: firm finding. Check: the requirement or the detection is uncertain, verify it.
    Unverified: AI finding whose quote could not be located (Phase 4)."""

    CONFIRMED = "Confirmed"
    CHECK = "Check"
    UNVERIFIED = "Unverified"


class IssueStatus(str, Enum):
    OPEN = "Open"
    FIXED = "Fixed"
    IGNORED = "Ignored"


class Location(BaseModel):
    """Where the issue is. The quote is an exact excerpt of at most 30 words."""

    section: str | None = None
    paragraph_index: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    quote: str | None = None
    page: int | None = None  # PDF input: the page the paragraph starts on

    @model_validator(mode="after")
    def _limit_quote(self) -> Location:
        if self.quote:
            words = self.quote.split()
            if len(words) > MAX_QUOTE_WORDS:
                self.quote = " ".join(words[:MAX_QUOTE_WORDS])
        return self


class Issue(BaseModel):
    """A single finding. Text fields are message keys rendered in the report language."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    module: str
    rule_code: str
    evidence_type: EvidenceType = EvidenceType.RULE
    severity: Severity
    certainty: Certainty = Certainty.CONFIRMED
    category: str | None = None
    location: Location = Field(default_factory=Location)
    message_key: str
    params: dict[str, Any] = Field(default_factory=dict)
    status: IssueStatus = IssueStatus.OPEN
    ignore_reason: str | None = None
    profile_field: str | None = None
    profile_provenance: dict[str, Any] | None = None
    prompt_version: str | None = None
    fingerprint: str = ""

    @model_validator(mode="after")
    def _fingerprint(self) -> Issue:
        if not self.fingerprint:
            quote = re.sub(r"\W+", " ", (self.location.quote or "").lower()).strip()
            key = f"{self.rule_code}|{quote}|{sorted((k, str(v)) for k, v in self.params.items() if k != 'locations')}"
            self.fingerprint = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        return self
