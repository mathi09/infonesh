"""Review runs: start, progress, report, JSON export, issue status."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.compliance import evaluate_compliance
from app.api.deps import api_error, current_user
from app.checks.registry import AI_STEPS, LATER_MODULES, REFERENCE_STEPS, RULE_MODULES
from app.core import ratelimit
from app.core.config import get_settings
from app.core.i18n import available_locales, t
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.orm import (
    IssueRecord,
    JournalProfileRecord,
    JournalProfileVersion,
    ManuscriptRecord,
    ModuleProgress,
    ReviewBatch,
    ReviewRun,
    RunTarget,
    User,
)
from app.models.profile import JournalProfile
from app.models.settings import ArticleType
from app.parsing.formats import file_type
from app.reports.builder import build_export, build_report, progress_rows
from app.reports.comparison import build_comparison
from app.reports.versions import previous_review
from app.scoring.scorer import score_issues
from app.workers.pipeline import record_to_issue
from app.workers.tasks import enqueue_run

router = APIRouter(prefix="/api/runs", tags=["runs"])


class RunIn(BaseModel):
    manuscript_id: str
    profile_ids: list[str]
    article_type: str
    report_language: str | None = None
    author_names: list[str] = Field(default_factory=list)
    notice_acknowledged: bool = False


class RerunIn(BaseModel):
    notice_acknowledged: bool = False


class IssueStatusIn(BaseModel):
    status: Literal["Open", "Fixed", "Ignored"]
    reason: str | None = None


def _owned_run(db: Session, user: User, run_id: str) -> ReviewRun:
    run = db.get(ReviewRun, run_id)
    if run is None or run.owner_id != user.id:
        raise api_error(404, "run.not_found")
    return run


def _run_summary(db: Session, run: ReviewRun) -> dict[str, Any]:
    targets = list(db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)))
    journals = []
    for tg in targets:
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        journals.append(
            {
                "target_id": tg.id,
                "journal_name": ver.data.get("journal_name") if ver else None,
                "profile_id": ver.profile_id if ver else None,
                "profile_version": ver.version_no if ver else None,
                "overall_score": tg.overall_score,
            }
        )
    lang = run.report_language
    progress = progress_rows(db, run.id, lang)
    ms_rec = db.get(ManuscriptRecord, run.manuscript_id)
    return {
        "id": run.id,
        "manuscript_id": run.manuscript_id,
        "status": run.status,
        "article_type": run.article_type,
        "report_language": run.report_language,
        "created_at": run.created_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "error": t(run.error_key, lang) if run.error_key else None,
        "journals": journals,
        "progress": progress,
        "content_purged": run.content_purged,
        "manuscript_file_type": file_type(ms_rec.filename) if ms_rec else "docx",
        "manuscript_version_no": ms_rec.version_no if ms_rec else None,
        "author_names": run.author_names or [],
        "previous_run_id": previous_review(db, run) if run.status == "done" else None,
        "batch": _batch_link(db, run),
    }


def _batch_link(db: Session, run: ReviewRun) -> dict[str, Any] | None:
    """Phase 7: the batch this run belongs to, for the link back to the batch comparison."""
    if not run.batch_id:
        return None
    batch = db.get(ReviewBatch, run.batch_id)
    if batch is None or batch.deleted_at is not None:
        return None
    return {"id": batch.id, "name": batch.name, "label": run.batch_label}


@router.post("")
def start_run(body: RunIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Start a review of one manuscript against one or more journal profiles."""
    settings = get_settings()
    if not body.notice_acknowledged:
        raise api_error(400, "run.notice_required")
    ratelimit.enforce("ai", user.id, settings.rate_limit_ai)
    check_article_type(body.article_type)
    ms = db.get(ManuscriptRecord, body.manuscript_id)
    if ms is None or ms.owner_id != user.id:
        raise api_error(404, "manuscript.not_found")
    if ms.deleted_at is not None:
        raise api_error(410, "manuscript.deleted")
    lang = body.report_language or ms.language
    if lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    versions = resolve_profile_versions(db, user, body.profile_ids)
    names = clean_author_names(body.author_names)
    return _create_run(db, user, ms, body.article_type, lang, names, versions)


def clean_author_names(names: list[str]) -> list[str]:
    return [" ".join(n.split()) for n in names if n.strip()]


def resolve_profile_versions(db: Session, user: User, profile_ids: list[str]) -> list[str]:
    """The current version of each chosen profile the user may use (their own or shared), in the order given."""
    settings = get_settings()
    ids = list(dict.fromkeys(profile_ids))
    if not ids:
        raise api_error(422, "run.no_journals")
    if len(ids) > settings.max_journals_per_run:
        raise api_error(422, "run.too_many_journals", max=settings.max_journals_per_run)
    versions: list[str] = []
    for pid in ids:
        rec = db.get(JournalProfileRecord, pid)
        if (
            rec is None
            or rec.deleted_at is not None
            or rec.current_version_id is None
            or (rec.owner_id != user.id and rec.visibility != "shared")
        ):
            raise api_error(404, "profile.not_found")
        versions.append(rec.current_version_id)
    return versions


def check_article_type(value: str) -> None:
    try:
        ArticleType(value)
    except ValueError as exc:
        raise api_error(422, "run.unknown_article_type", value=value) from exc


def new_run(
    db: Session,
    user: User,
    ms: ManuscriptRecord,
    article_type: str,
    lang: str,
    names: list[str],
    versions: list[str],
    *,
    batch_id: str | None = None,
    batch_label: str | None = None,
    batch_position: int | None = None,
) -> ReviewRun:
    """Add a queued run with its journals and module rows to the session (no commit, not yet dispatched)."""
    run = ReviewRun(
        owner_id=user.id,
        manuscript_id=ms.id,
        article_type=article_type,
        report_language=lang,
        manuscript_language=ms.language,
        author_names=names,
        batch_id=batch_id,
        batch_label=batch_label,
        batch_position=batch_position,
    )
    db.add(run)
    db.flush()
    for pos, vid in enumerate(versions):
        db.add(RunTarget(run_id=run.id, profile_version_id=vid, position=pos))
    for m in RULE_MODULES:
        db.add(ModuleProgress(run_id=run.id, module_code=m.code, status="queued"))
    for code in REFERENCE_STEPS:
        db.add(ModuleProgress(run_id=run.id, module_code=code, status="queued"))
    for code in AI_STEPS:
        db.add(ModuleProgress(run_id=run.id, module_code=code, status="queued"))
    for code, _phase in LATER_MODULES:
        db.add(ModuleProgress(run_id=run.id, module_code=code, status="not_available"))
    return run


def _create_run(
    db: Session, user: User, ms: ManuscriptRecord, article_type: str, lang: str, names: list[str], versions: list[str]
) -> dict[str, Any]:
    run = new_run(db, user, ms, article_type, lang, names, versions)
    db.commit()
    enqueue_run(run.id)
    db.refresh(run)
    return _run_summary(db, run)


@router.post("/{run_id}/rerun")
def rerun(run_id: str, body: RerunIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Run the same review again with each journal's newest profile version (after its guidelines changed)."""
    if not body.notice_acknowledged:
        raise api_error(400, "run.notice_required")
    old = _owned_run(db, user, run_id)
    ratelimit.enforce("ai", user.id, get_settings().rate_limit_ai)
    ms = db.get(ManuscriptRecord, old.manuscript_id)
    if ms is None or ms.deleted_at is not None:
        raise api_error(410, "manuscript.deleted")
    versions: list[str] = []
    for tg in db.scalars(select(RunTarget).where(RunTarget.run_id == old.id).order_by(RunTarget.position)):
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        rec = db.get(JournalProfileRecord, ver.profile_id) if ver else None
        if rec is None or rec.deleted_at is not None or rec.current_version_id is None:
            continue
        if rec.owner_id != user.id and rec.visibility != "shared":
            continue
        versions.append(rec.current_version_id)
    if not versions:
        raise api_error(404, "profile.not_found")
    return _create_run(db, user, ms, old.article_type, old.report_language, old.author_names or [], versions)


@router.get("/{run_id}/comparison")
def get_comparison(
    run_id: str, lang: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Side-by-side comparison of the run's journals, fewest changes first (preparation effort, not acceptance)."""
    run = _owned_run(db, user, run_id)
    if run.status != "done":
        raise api_error(409, "run.not_finished")
    if lang and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    return build_comparison(db, run, lang or run.report_language)


@router.get("")
def list_runs(
    manuscript_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> list[dict[str, Any]]:
    """The user's runs, newest first."""
    q = select(ReviewRun).where(ReviewRun.owner_id == user.id).order_by(ReviewRun.created_at.desc())
    if manuscript_id:
        q = q.where(ReviewRun.manuscript_id == manuscript_id)
    return [_run_summary(db, r) for r in db.scalars(q)]


@router.get("/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Run status and progress per module."""
    return _run_summary(db, _owned_run(db, user, run_id))


def _target(db: Session, run: ReviewRun, target_id: str | None) -> RunTarget:
    q = select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)
    targets = list(db.scalars(q))
    if target_id:
        targets = [tg for tg in targets if tg.id == target_id]
    if not targets:
        raise api_error(404, "run.target_not_found")
    return targets[0]


@router.get("/{run_id}/report")
def get_report(
    run_id: str,
    target_id: str | None = None,
    lang: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    """The Readiness Report for one journal of the run (the first one by default)."""
    run = _owned_run(db, user, run_id)
    if run.status != "done":
        raise api_error(409, "run.not_finished")
    if lang and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    return build_report(db, run, _target(db, run, target_id), lang)


@router.get("/{run_id}/export.json")
def export_json(
    run_id: str, lang: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> JSONResponse:
    """JSON export of every journal's report, as a download."""
    run = _owned_run(db, user, run_id)
    if run.status != "done":
        raise api_error(409, "run.not_finished")
    return JSONResponse(
        build_export(db, run, lang),
        headers={"Content-Disposition": f'attachment; filename="readiness-report-{run.id[:8]}.json"'},
    )


@router.patch("/{run_id}/issues/{issue_id}")
def set_issue_status(
    run_id: str, issue_id: str, body: IssueStatusIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Mark an issue Open, Fixed or Ignored (with a reason). Score and compliance are recalculated."""
    run = _owned_run(db, user, run_id)
    rec = db.get(IssueRecord, issue_id)
    if rec is None or rec.run_id != run.id:
        raise api_error(404, "run.issue_not_found")
    if body.status == "Ignored" and not (body.reason or "").strip():
        raise api_error(422, "run.ignore_reason_required")
    rec.status = body.status
    rec.ignore_reason = (body.reason or "").strip() or None if body.status == "Ignored" else None
    db.flush()
    target = db.get(RunTarget, rec.target_id) if rec.target_id else None
    if target is not None:
        issues = [record_to_issue(r) for r in db.scalars(select(IssueRecord).where(IssueRecord.target_id == target.id))]
        config = load_config()
        ver = db.get(JournalProfileVersion, target.profile_version_id)
        profile = JournalProfile.model_validate(ver.data) if ver else None
        scored = score_issues(issues, config)
        target.overall_score, target.category_scores = scored["overall"], scored
        if profile is not None:
            target.compliance = evaluate_compliance(profile, issues, config)
    db.commit()
    return {
        "id": rec.id,
        "status": rec.status,
        "ignore_reason": rec.ignore_reason,
        "overall_score": target.overall_score if target else None,
    }
