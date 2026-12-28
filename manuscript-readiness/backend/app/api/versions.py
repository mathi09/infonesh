"""Version comparison: list the user's manuscripts with their versions and reviews, and compare two reviews."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.api.runs import _owned_run
from app.core.i18n import available_locales
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.orm import JournalProfileVersion, ManuscriptRecord, ReviewRun, RunTarget, User
from app.reports.versions import compare_runs

router = APIRouter(prefix="/api/versions", tags=["versions"])


def _journals(db: Session, run: ReviewRun) -> list[dict[str, Any]]:
    out = []
    for tg in db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)):
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        out.append(
            {
                "profile_id": ver.profile_id if ver else None,
                "journal_name": ver.data.get("journal_name") if ver else None,
                "overall_score": tg.overall_score,
            }
        )
    return out


@router.get("")
def list_versions(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """The user's manuscripts grouped by version, each version with its finished reviews (newest group first)."""
    recs = list(
        db.scalars(
            select(ManuscriptRecord)
            .where(ManuscriptRecord.owner_id == user.id)
            .order_by(ManuscriptRecord.version_group_id, ManuscriptRecord.version_no)
        )
    )
    groups: dict[str, dict[str, Any]] = {}
    for rec in recs:
        runs = db.scalars(
            select(ReviewRun)
            .where(ReviewRun.manuscript_id == rec.id, ReviewRun.status == "done")
            .order_by(ReviewRun.created_at)
        )
        g = groups.setdefault(rec.version_group_id, {"version_group_id": rec.version_group_id, "versions": []})
        g["versions"].append(
            {
                "manuscript_id": rec.id,
                "version_no": rec.version_no,
                "filename": rec.filename,
                "uploaded_at": rec.uploaded_at.isoformat(),
                "deleted": rec.deleted_at is not None,
                "runs": [
                    {"run_id": r.id, "created_at": r.created_at.isoformat(), "journals": _journals(db, r)} for r in runs
                ],
            }
        )
    out = list(groups.values())
    for g in out:
        latest = g["versions"][-1]
        g["filename"] = latest["filename"]
        g["latest_upload"] = latest["uploaded_at"]
    out.sort(key=lambda g: g["latest_upload"], reverse=True)
    return out


@router.get("/compare")
def compare(
    earlier: str, later: str, lang: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Compare two finished reviews: score change, and issues grouped as Fixed, Still open and New."""
    a, b = _owned_run(db, user, earlier), _owned_run(db, user, later)
    if a.id == b.id:
        raise api_error(422, "versions.same_review")
    if a.status != "done" or b.status != "done":
        raise api_error(409, "run.not_finished")
    if lang and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    lang = lang or b.report_language
    result = compare_runs(db, a, b, lang, load_config())
    if not result["journals"]:
        raise api_error(422, "versions.no_common_journal")
    return result
