"""A1 fallback: let the AI provider label headings when rule-based structure detection has low confidence.

Only short paragraphs (possible headings) are sent. The AI labels are used for this run only, after the user's own
corrections, which always win; the stored parse is not changed, so the user can confirm or correct the labels on
the manuscript page. Without a provider, over the monthly limit, or when the call fails, the rule-based structure
is kept and A01 reports the low confidence as before.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.base import AIError, AIProvider
from app.ai.providers import get_provider, load_prompt, record_usage
from app.core import storage
from app.core.logging import get_logger
from app.core.quotas import ai_quota_block
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.models.orm import ManuscriptRecord, ReviewRun
from app.parsing.parse import parse_manuscript
from app.parsing.structure import relabel_kinds

log = get_logger(__name__)
PROMPT = ("a01_structure", "v1")
MAX_CANDIDATES = 250
MAX_HEADING_WORDS = 14


class HeadingLabel(BaseModel):
    par_index: int = Field(description="The paragraph number exactly as given.")
    kind: str = Field(description="One kind from the list provided.")


class StructureOutput(BaseModel):
    headings: list[HeadingLabel]


def candidates(ms: Manuscript) -> list[tuple[int, str]]:
    """Short body paragraphs that could be headings."""
    out = []
    for p in ms.paragraphs:
        text = " ".join(p.text.split())
        if p.part == "body" and text and len(text.split()) <= MAX_HEADING_WORDS:
            out.append((p.index, text))
    return out[:MAX_CANDIDATES]


def needs_fallback(ms: Manuscript, config: ConfigBundle, user_overrides: list[dict[str, Any]] | None) -> bool:
    low = float(config.get_path("thresholds:structure.low_confidence", 0.6))
    return ms.structure_confidence < low and not user_overrides


def ai_structure_fallback(
    db: Session,
    run: ReviewRun,
    ms_rec: ManuscriptRecord,
    ms: Manuscript,
    config: ConfigBundle,
    provider_factory: Callable[[], AIProvider] | None = None,
) -> Manuscript:
    """The manuscript re-parsed with AI heading labels, or the same manuscript when the fallback does not apply."""
    if not needs_fallback(ms, config, ms_rec.section_overrides) or not ms_rec.storage_key:
        return ms
    try:
        provider = (provider_factory or get_provider)()
    except AIError:
        return ms
    if ai_quota_block(db, run.owner_id):
        return ms
    cands = candidates(ms)
    if not cands:
        return ms
    kinds = [k for k in relabel_kinds(config) if k != "none"]
    prompt = load_prompt(*PROMPT)
    system, user = prompt.render(kinds=", ".join(kinds), candidates="\n".join(f"{i}: {t}" for i, t in cands))
    try:
        result = provider.complete_json(system, user, StructureOutput)
    except AIError as exc:
        ev = record_usage(db, user_id=run.owner_id, module="A01", prompt=prompt, result=None, run_id=run.id)
        ev.error_key = exc.key
        db.commit()
        log.warning("AI structure fallback failed: %s", exc.key)
        return ms
    record_usage(db, user_id=run.owner_id, module="A01", prompt=prompt, result=result, run_id=run.id)
    db.commit()
    allowed = {i for i, _ in cands}
    labels = [
        {"par_index": h.par_index, "kind": h.kind, "by": "ai"}
        for h in result.data.headings
        if h.par_index in allowed and h.kind in kinds
    ]
    if not labels:
        return ms
    new = parse_manuscript(storage.load_decrypted(ms_rec.storage_key), config, overrides=labels, manuscript_id=ms_rec.id)
    log.info("AI structure fallback labelled %d headings (rule confidence %.2f)", len(labels), ms.structure_confidence)
    return new
