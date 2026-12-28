"""B1 AI fallback: entries the rule-based parser could not read are split into fields by the AI provider.

Only those entries are sent. Every returned value is checked against the entry text; a value that does not appear in
the entry is dropped (never invented). The prompt version is stored on each entry the AI parsed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel
from rapidfuzz import fuzz

from app.ai.base import AIError, AIProvider, AIResult
from app.ai.providers import Prompt, load_prompt
from app.checks.refs.match import fold
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import ReferenceEntry
from app.parsing.references import confidence

log = get_logger(__name__)
PROMPT_NAME, PROMPT_VERSION = "reference_parsing", "v1"
RefType = Literal["journal", "book", "chapter", "web", "preprint", "report", "thesis", "conference", "other"]


class AIParsedReference(BaseModel):
    number: int
    authors: list[str]
    year: str | None
    title: str | None
    source: str | None
    volume: str | None
    issue: str | None
    pages: str | None
    doi: str | None
    publisher: str | None
    type: RefType


class AIParsedReferences(BaseModel):
    references: list[AIParsedReference]


@dataclass
class AIParseOutcome:
    """What the fallback did, for progress and usage logging (counts only, no content)."""

    sent: int = 0
    improved: int = 0
    dropped_values: int = 0
    error_key: str | None = None
    results: list[AIResult[AIParsedReferences]] = field(default_factory=list)
    prompt: Prompt | None = None


def needs_ai(entry: ReferenceEntry, threshold: float) -> bool:
    return entry.parse_confidence < threshold or not entry.title or not (entry.authors or entry.source)


def _appears(value: str, raw: str, threshold: float) -> bool:
    """A value counts only if the entry contains it: exact for short tokens, fuzzy for titles and names."""
    v, r = fold(value), fold(raw)
    if not v:
        return False
    if len(v) <= 6 or v.replace(" ", "").isdigit():
        return re.search(rf"(?<!\w){re.escape(v)}(?!\w)", r) is not None
    return v in r or fuzz.partial_ratio(v, r) >= threshold


def _first_page(pages: str) -> str:
    m = re.match(r"\s*([A-Za-z]?\d+)", pages)
    return m.group(1) if m else pages


def merge(
    entry: ReferenceEntry,
    parsed: AIParsedReference,
    threshold: float,
    prompt_id: str | None,
    parsed_by: Literal["ai", "grobid"] = "ai",
) -> int:
    """Copy the verified values onto the entry. Returns how many values were dropped as not found in the entry.

    Used for the AI fallback and for GROBID results: either way a value is kept only if the entry contains it.
    """
    raw, dropped = entry.raw, 0
    authors = [a for a in parsed.authors if a and _appears(a, raw, threshold)]
    dropped += len(parsed.authors) - len(authors)
    values: dict[str, Any] = {}
    for name in ("title", "source", "volume", "issue", "publisher"):
        val = getattr(parsed, name)
        if val:
            if _appears(val, raw, threshold):
                values[name] = val.strip()
            else:
                dropped += 1
    if parsed.year:
        if re.fullmatch(r"(1[5-9]|20)\d\d", parsed.year) and parsed.year in raw:
            values["year"] = parsed.year
        else:
            dropped += 1
    if parsed.pages:
        if _appears(_first_page(parsed.pages), raw, threshold):
            values["pages"] = parsed.pages.replace("–", "-").strip()
        else:
            dropped += 1
    if parsed.doi:
        doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", parsed.doi.strip(), flags=re.IGNORECASE)
        if doi.lower() in raw.lower():
            values["doi"] = doi
        else:
            dropped += 1
    if authors:
        entry.authors = authors
    for k, v in values.items():
        setattr(entry, k, v)
    if values.get("title") or authors:
        entry.type_guess = parsed.type
        entry.parsed_by, entry.prompt_version = parsed_by, prompt_id
    entry.parse_confidence = confidence(entry)
    return dropped


def improve_references(refs: list[ReferenceEntry], provider: AIProvider, config: ConfigBundle) -> AIParseOutcome:
    """Send low-confidence entries to the AI in batches and merge what can be verified."""
    cfg = (config.get("references") or {}).get("parsing") or {}
    threshold = float(cfg.get("ai_fallback_below", 0.6))
    match = float(cfg.get("ai_field_match", 90))
    batch_size = int(cfg.get("ai_batch_size", 20))
    todo = [r for r in refs if needs_ai(r, threshold)]
    out = AIParseOutcome(prompt=load_prompt(PROMPT_NAME, PROMPT_VERSION))
    if not todo:
        return out
    assert out.prompt is not None
    for start in range(0, len(todo), batch_size):
        batch = todo[start : start + batch_size]
        listing = "\n".join(f"[{i + 1}] {r.raw}" for i, r in enumerate(batch))
        system, user = out.prompt.render(references=listing)
        out.sent += len(batch)
        try:
            result = provider.complete_json(system, user, AIParsedReferences)
        except AIError as exc:
            out.error_key = exc.key
            log.warning("reference parsing fallback stopped: %s", exc.key)
            break
        out.results.append(result)
        by_number = {p.number: p for p in result.data.references}
        for i, entry in enumerate(batch):
            parsed = by_number.get(i + 1)
            if parsed is None:
                continue
            before = entry.parsed_by
            out.dropped_values += merge(entry, parsed, match, out.prompt.id)
            out.improved += entry.parsed_by == "ai" and before != "ai"
    if out.dropped_values:
        log.info("reference parsing fallback: %d values dropped (not found in the entry)", out.dropped_values)
    return out
