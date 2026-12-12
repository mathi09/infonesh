"""Retention: delete manuscript content after the retention period, or immediately on "Delete now".

Kept after deletion (metadata only): run dates, scores, rule codes, severities, word counts.
Removed: the file, the parsed text, quotes and parameters inside issues, author names, statistics.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.connectors.cache import purge_api_cache
from app.core import storage
from app.core.logging import get_logger
from app.core.yaml_config import load_config
from app.models.db import new_session
from app.models.orm import IssueRecord, ManuscriptParse, ManuscriptRecord, ReviewBatch, ReviewRun, RunTarget, utcnow

log = get_logger(__name__)


def purge_manuscript(db: Session, rec: ManuscriptRecord) -> None:
    """Remove all content derived from one manuscript."""
    storage.delete(rec.storage_key)
    rec.storage_key = None
    rec.deleted_at = rec.deleted_at or utcnow()
    rec.section_overrides = None
    parse = db.get(ManuscriptParse, rec.id)
    if parse is not None:
        db.delete(parse)
    run_ids = list(db.scalars(select(ReviewRun.id).where(ReviewRun.manuscript_id == rec.id)))
    if run_ids:
        db.execute(
            update(IssueRecord).where(IssueRecord.run_id.in_(run_ids)).values(quote=None, params=None, ignore_reason=None)
        )
        db.execute(
            update(RunTarget).where(RunTarget.run_id.in_(run_ids)).values(reference_stats=None, structure_summary=None)
        )
        db.execute(
            update(ReviewRun)
            .where(ReviewRun.id.in_(run_ids))
            .values(author_names=None, reference_checks=None, content_purged=True, batch_label=None)
        )
        # AI output quotes and paraphrases the manuscript: keep only labels that carry no manuscript text.
        for run in db.scalars(select(ReviewRun).where(ReviewRun.id.in_(run_ids))):
            if run.ai_review:
                keep = ("available", "reason", "provider", "model", "modules", "unlocated_quote_mode")
                run.ai_review = {k: run.ai_review.get(k) for k in keep if k in run.ai_review}
        for tg in db.scalars(select(RunTarget).where(RunTarget.run_id.in_(run_ids))):
            if tg.journal_fit:
                keep = ("status", "reason", "fit", "journal_name", "scope_phrases_matched", "scope_source")
                tg.journal_fit = {k: tg.journal_fit.get(k) for k in keep if k in tg.journal_fit}
            if tg.checklist:
                tg.checklist = strip_checklist_text(tg.checklist)
            if tg.checklist_state:
                tg.checklist_state = {k: {"done": bool((v or {}).get("done"))} for k, v in tg.checklist_state.items()}
        _clear_batch_names(db, run_ids)
    db.commit()


def _clear_batch_names(db: Session, run_ids: list[str]) -> None:
    """A batch name can name a class or a student: drop it once none of the batch's manuscripts is left."""
    batch_ids = {b for b in db.scalars(select(ReviewRun.batch_id).where(ReviewRun.id.in_(run_ids))) if b}
    for batch_id in batch_ids:
        live = db.scalar(
            select(ManuscriptRecord.id)
            .join(ReviewRun, ReviewRun.manuscript_id == ManuscriptRecord.id)
            .where(ReviewRun.batch_id == batch_id, ManuscriptRecord.deleted_at.is_(None))
            .limit(1)
        )
        if live is None:
            batch = db.get(ReviewBatch, batch_id)
            if batch is not None:
                batch.name = None


def strip_checklist_text(checklist: dict) -> dict:  # type: ignore[type-arg]
    """The checklist without quotes from the manuscript: only found or not found, and counts."""
    items = {}
    for key, item in (checklist.get("items") or {}).items():
        kept = {k: v for k, v in (item or {}).items() if k not in ("quote", "items")}
        if key == "figure_permissions":
            kept["reused_count"] = len((item or {}).get("items") or []) + int((item or {}).get("more") or 0)
        items[key] = kept
    return {**checklist, "items": items}


def purge_expired() -> int:
    """Purge every manuscript whose retention period has ended. Returns how many were purged."""
    db = new_session()
    try:
        now = utcnow()
        expired = list(
            db.scalars(
                select(ManuscriptRecord).where(ManuscriptRecord.deleted_at.is_(None), ManuscriptRecord.expires_at < now)
            )
        )
        for rec in expired:
            purge_manuscript(db, rec)
        days = int(load_config().get_path("references:cache.purge_after_days", 30))
        cached = purge_api_cache(db, timedelta(days=days))
        log.info("retention purge: %d manuscripts, %d cached API answers", len(expired), cached)
        return len(expired)
    finally:
        db.close()
