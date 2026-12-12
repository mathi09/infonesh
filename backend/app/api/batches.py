"""Phase 7: batch review for supervisors. Review several manuscripts against the same journals and compare them.

Each manuscript gets an ordinary review run (its own full report), linked to the batch. Starting a batch counts
every manuscript against the hourly AI limit, and each run still respects the user's monthly AI limit.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.api.runs import check_article_type, clean_author_names, new_run, resolve_profile_versions
from app.core import ratelimit
from app.core.config import get_settings
from app.core.i18n import available_locales
from app.models.db import get_db
from app.models.orm import JournalProfileVersion, ManuscriptRecord, ReviewBatch, ReviewRun, RunTarget, User, utcnow
from app.reports.batch import batch_runs, batch_xlsx, build_batch_summary
from app.workers.retention import purge_manuscript
from app.workers.tasks import enqueue_runs

router = APIRouter(prefix="/api/batches", tags=["batches"])

MAX_TEXT = 120


class BatchItemIn(BaseModel):
    manuscript_id: str
    article_type: str
    label: str | None = None
    author_names: list[str] = Field(default_factory=list)


class BatchIn(BaseModel):
    name: str | None = None
    profile_ids: list[str]
    report_language: str | None = None
    items: list[BatchItemIn]
    notice_acknowledged: bool = False


def _owned_batch(db: Session, user: User, batch_id: str) -> ReviewBatch:
    batch = db.get(ReviewBatch, batch_id)
    if batch is None or batch.owner_id != user.id or batch.deleted_at is not None:
        raise api_error(404, "batch.not_found")
    return batch


def _lang(value: str | None, user: User) -> str:
    lang = value or (user.locale if user.locale in available_locales() else "en")
    if lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    return lang


def _text(value: str | None) -> str | None:
    text = " ".join((value or "").split())
    if len(text) > MAX_TEXT:
        raise api_error(422, "batch.text_too_long", max=MAX_TEXT)
    return text or None


@router.post("")
def start_batch(body: BatchIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Start one review per manuscript, all against the same journals, in one report language."""
    settings = get_settings()
    if not body.notice_acknowledged:
        raise api_error(400, "run.notice_required")
    n = len(body.items)
    if n == 0:
        raise api_error(422, "batch.empty")
    if n > settings.max_batch_size:
        raise api_error(422, "batch.too_many", max=settings.max_batch_size)
    hourly = ratelimit.limit_count(settings.rate_limit_ai)
    if hourly is not None and n > hourly:
        raise api_error(422, "batch.over_hourly_limit", n=n, max=hourly)
    ids = [i.manuscript_id for i in body.items]
    if len(set(ids)) != len(ids):
        raise api_error(422, "batch.duplicate_manuscript")
    lang = _lang(body.report_language, user)
    name = _text(body.name)
    labels = [_text(i.label) for i in body.items]
    manuscripts: list[ManuscriptRecord] = []
    for item in body.items:
        check_article_type(item.article_type)
        ms = db.get(ManuscriptRecord, item.manuscript_id)
        if ms is None or ms.owner_id != user.id:
            raise api_error(404, "manuscript.not_found")
        if ms.deleted_at is not None:
            raise api_error(410, "manuscript.deleted")
        manuscripts.append(ms)
    versions = resolve_profile_versions(db, user, body.profile_ids)
    # All or nothing: a refused batch uses none of the hourly allowance.
    ratelimit.enforce("ai", user.id, settings.rate_limit_ai, weight=n)

    batch = ReviewBatch(owner_id=user.id, name=name, report_language=lang)
    db.add(batch)
    db.flush()
    run_ids: list[str] = []
    for pos, (item, ms, label) in enumerate(zip(body.items, manuscripts, labels, strict=True)):
        run = new_run(
            db,
            user,
            ms,
            item.article_type,
            lang,
            clean_author_names(item.author_names),
            versions,
            batch_id=batch.id,
            batch_label=label,
            batch_position=pos,
        )
        run_ids.append(run.id)
    db.commit()
    enqueue_runs(run_ids)
    db.refresh(batch)
    return build_batch_summary(db, batch)


@router.get("")
def list_batches(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """The user's batches, newest first."""
    out = []
    batches = db.scalars(
        select(ReviewBatch)
        .where(ReviewBatch.owner_id == user.id, ReviewBatch.deleted_at.is_(None))
        .order_by(ReviewBatch.created_at.desc())
    )
    for b in batches:
        runs = batch_runs(db, b)
        journals: list[str] = []
        if runs:
            for tg in db.scalars(select(RunTarget).where(RunTarget.run_id == runs[0].id).order_by(RunTarget.position)):
                ver = db.get(JournalProfileVersion, tg.profile_version_id)
                journals.append((ver.data.get("journal_name") if ver else None) or "")
        out.append(
            {
                "id": b.id,
                "name": b.name,
                "created_at": b.created_at.isoformat(),
                "report_language": b.report_language,
                "total": len(runs),
                "finished": sum(1 for r in runs if r.status in ("done", "failed")),
                "journals": journals,
            }
        )
    return out


@router.get("/{batch_id}")
def get_batch(
    batch_id: str, lang: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    batch = _owned_batch(db, user, batch_id)
    if lang is not None and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    return build_batch_summary(db, batch, lang)


@router.get("/{batch_id}/export.xlsx")
def export_batch(
    batch_id: str, lang: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> Response:
    """The comparison as an Excel file: scores and counts only, no text from the manuscripts."""
    batch = _owned_batch(db, user, batch_id)
    if lang is not None and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    lang = lang or batch.report_language
    data = batch_xlsx(build_batch_summary(db, batch, lang), lang)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="batch-comparison.xlsx"'},
    )


@router.delete("/{batch_id}")
def delete_batch(batch_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Delete now for every manuscript in the batch, then remove the batch and its labels."""
    batch = _owned_batch(db, user, batch_id)
    runs = batch_runs(db, batch)
    purged = 0
    for ms_id in dict.fromkeys(r.manuscript_id for r in runs):
        ms = db.get(ManuscriptRecord, ms_id)
        if ms is not None and ms.owner_id == user.id and ms.deleted_at is None:
            purge_manuscript(db, ms)
            purged += 1
    for run in db.scalars(select(ReviewRun).where(ReviewRun.batch_id == batch.id)):
        run.batch_label = None
    batch.name = None
    batch.deleted_at = utcnow()
    db.commit()
    return {"deleted": True, "manuscripts_deleted": purged}
