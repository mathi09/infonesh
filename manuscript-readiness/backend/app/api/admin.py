"""Master Admin: users, usage and AI costs, shared profile library, indexing list files, settings and API keys,
config editor, audit log.

The Master Admin sees usage metadata (user, date, word count, cost) and never manuscript content: no endpoint here
returns a file name, text, quote or finding from a manuscript.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import threading
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import api_error, require_admin
from app.connectors.lists import ListFormatError, load_list_file
from app.core import audit, auth, mailer, runtime_settings
from app.core.config import get_settings
from app.core.quotas import month_start
from app.core.yaml_config import CONFIG_FILES, load_config
from app.models.db import get_db
from app.models.orm import (
    AuditLog,
    IndexingList,
    JournalProfileRecord,
    ManuscriptRecord,
    RefreshReport,
    ReviewRun,
    UsageEvent,
    User,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])

MAX_CONFIG_BYTES = 1_000_000
MAX_LIST_BYTES = 60 * 1024 * 1024
LIST_SUFFIXES = {".csv", ".txt", ".tsv", ".xlsx"}


def _iso(dt: datetime | date | None) -> str | None:
    return dt.isoformat() if dt else None


# ---------------------------------------------------------------------------------------------------- overview


@router.get("/overview")
def overview(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict[str, Any]:
    """Counts and configuration status for the first tab of the Admin page."""
    settings = get_settings()
    start = month_start()
    cost = db.scalar(select(func.coalesce(func.sum(UsageEvent.ai_cost_usd), 0.0)).where(UsageEvent.created_at >= start))
    priced = settings.ai_price_input_per_mtok_usd is not None and settings.ai_price_output_per_mtok_usd is not None
    return {
        "users": db.scalar(select(func.count()).select_from(User)) or 0,
        "active_users": db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0,
        "admins": db.scalar(select(func.count()).select_from(User).where(User.role == "master_admin")) or 0,
        "manuscripts_stored": db.scalar(
            select(func.count()).select_from(ManuscriptRecord).where(ManuscriptRecord.deleted_at.is_(None))
        )
        or 0,
        "runs_this_month": db.scalar(select(func.count()).select_from(ReviewRun).where(ReviewRun.created_at >= start)) or 0,
        "ai_cost_this_month_usd": round(float(cost or 0.0), 4) if priced else None,
        "ai_prices_configured": priced,
        "shared_profiles": db.scalar(
            select(func.count())
            .select_from(JournalProfileRecord)
            .where(JournalProfileRecord.visibility == "shared", JournalProfileRecord.deleted_at.is_(None))
        )
        or 0,
        "month_start": start.date().isoformat(),
        "email_delivery": "smtp" if settings.smtp_host else "outbox",
        "contact_email_set": bool(settings.contact_email.strip()),
        "retention_days": settings.retention_days,
    }


# ------------------------------------------------------------------------------------------------------- users


class UserPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    monthly_ai_limit_usd: float | None = Field(default=None, ge=0, le=100000)
    email_verified: bool | None = None


def _user_row(db: Session, u: User, start: datetime) -> dict[str, Any]:
    spent = db.scalar(
        select(func.coalesce(func.sum(UsageEvent.ai_cost_usd), 0.0)).where(
            UsageEvent.user_id == u.id, UsageEvent.created_at >= start
        )
    )
    return {
        "id": u.id,
        "email": u.email,
        "display_name": u.display_name,
        "role": u.role,
        "is_active": u.is_active,
        "email_verified": u.email_verified_at is not None,
        "has_password": bool(u.password_hash),
        "created_at": _iso(u.created_at),
        "last_login_at": _iso(u.last_login_at),
        "monthly_ai_limit_usd": u.monthly_ai_limit_usd,
        "ai_spent_this_month_usd": round(float(spent or 0.0), 4),
        "manuscripts_stored": db.scalar(
            select(func.count())
            .select_from(ManuscriptRecord)
            .where(ManuscriptRecord.owner_id == u.id, ManuscriptRecord.deleted_at.is_(None))
        )
        or 0,
        "runs_this_month": db.scalar(
            select(func.count()).select_from(ReviewRun).where(ReviewRun.owner_id == u.id, ReviewRun.created_at >= start)
        )
        or 0,
    }


@router.get("/users")
def list_users(
    q: str | None = None, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> list[dict[str, Any]]:
    query = select(User).order_by(User.created_at.desc())
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(or_(func.lower(User.email).like(like), func.lower(User.display_name).like(like)))
    start = month_start()
    return [_user_row(db, u, start) for u in db.scalars(query.limit(500))]


def _active_admins(db: Session) -> int:
    return (
        db.scalar(select(func.count()).select_from(User).where(User.role == "master_admin", User.is_active.is_(True))) or 0
    )


@router.patch("/users/{user_id}")
def update_user(
    user_id: str, body: UserPatch, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    """Change role, active state, monthly AI limit (null removes it) or mark the email verified."""
    target = db.get(User, user_id)
    if target is None:
        raise api_error(404, "admin.user_not_found")
    fields = body.model_fields_set
    changes: dict[str, Any] = {}
    if "role" in fields and body.role is not None and body.role != target.role:
        if body.role not in ("user", "master_admin"):
            raise api_error(422, "admin.bad_role")
        if target.id == admin.id:
            raise api_error(409, "admin.not_on_self")
        if target.role == "master_admin" and target.is_active and _active_admins(db) <= 1:
            raise api_error(409, "admin.last_admin")
        changes["role"] = [target.role, body.role]
        target.role = body.role
    if "is_active" in fields and body.is_active is not None and body.is_active != target.is_active:
        if target.id == admin.id:
            raise api_error(409, "admin.not_on_self")
        if not body.is_active and target.role == "master_admin" and _active_admins(db) <= 1:
            raise api_error(409, "admin.last_admin")
        changes["is_active"] = [target.is_active, body.is_active]
        target.is_active = body.is_active
        if not body.is_active:
            auth.revoke_all_sessions(db, target.id)
    if "monthly_ai_limit_usd" in fields and body.monthly_ai_limit_usd != target.monthly_ai_limit_usd:
        changes["monthly_ai_limit_usd"] = [target.monthly_ai_limit_usd, body.monthly_ai_limit_usd]
        target.monthly_ai_limit_usd = body.monthly_ai_limit_usd
    if "email_verified" in fields and body.email_verified and target.email_verified_at is None:
        changes["email_verified"] = [False, True]
        target.email_verified_at = auth.now()
    if changes:
        audit.record(
            db,
            "admin.user_changed",
            admin,
            target_type="user",
            target_id=target.id,
            details={"email": target.email, **changes},
            request=request,
        )
        db.commit()
    return _user_row(db, target, month_start())


@router.post("/users/{user_id}/send-reset", status_code=202)
def send_reset(
    user_id: str, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, str]:
    """Email the user a password reset link (for example after they lost access). The admin never sees the link."""
    target = db.get(User, user_id)
    if target is None or not target.is_active:
        raise api_error(404, "admin.user_not_found")
    from datetime import timedelta

    settings = get_settings()
    token = auth.issue_token(db, target, "reset_password", timedelta(minutes=settings.reset_token_minutes))
    audit.record(
        db,
        "admin.reset_sent",
        admin,
        target_type="user",
        target_id=target.id,
        details={"email": target.email},
        request=request,
    )
    db.commit()
    url = f"{settings.public_base_url.rstrip('/')}/reset-password?token={token}"
    mailer.send(target.email, "reset", target.locale, url=url, minutes=settings.reset_token_minutes)
    return {"status": "sent"}


# ------------------------------------------------------------------------------------------------ usage and costs


@router.get("/usage")
def usage(months: int = 6, db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict[str, Any]:
    """Usage metadata per user and month: runs, words reviewed, AI calls, tokens and estimated cost."""
    months = max(1, min(months, 24))
    now = datetime.now(UTC)
    y, m = now.year, now.month - (months - 1)
    while m <= 0:
        m += 12
        y -= 1
    since = datetime(y, m, 1, tzinfo=UTC)
    emails = {u.id: u.email for u in db.scalars(select(User))}
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    for ev in db.scalars(select(UsageEvent).where(UsageEvent.created_at >= since)):
        created = ev.created_at if ev.created_at.tzinfo else ev.created_at.replace(tzinfo=UTC)
        key = (ev.user_id, created.strftime("%Y-%m"))
        r = rows.setdefault(
            key,
            {
                "user_id": ev.user_id,
                "email": emails.get(ev.user_id),
                "month": key[1],
                "runs": 0,
                "words": 0,
                "ai_calls": 0,
                "ai_failed_calls": 0,
                "tokens_in": 0,
                "tokens_out": 0,
                "ai_cost_usd": 0.0,
                "cost_known": True,
            },
        )
        if ev.kind == "rule_review":
            r["runs"] += 1
            r["words"] += ev.word_count or 0
        elif ev.kind.startswith("ai"):
            r["ai_calls"] += 1
            if ev.error_key:
                r["ai_failed_calls"] += 1
            r["tokens_in"] += ev.tokens_in or 0
            r["tokens_out"] += ev.tokens_out or 0
            if ev.ai_cost_usd is None and (ev.tokens_in or ev.tokens_out):
                r["cost_known"] = False
            r["ai_cost_usd"] += ev.ai_cost_usd or 0.0
    out = sorted(rows.values(), key=lambda r: (r["month"], r["email"] or ""), reverse=True)
    for r in out:
        r["ai_cost_usd"] = round(r["ai_cost_usd"], 4)
    by_module: dict[str, dict[str, Any]] = {}
    for ev in db.scalars(select(UsageEvent).where(UsageEvent.created_at >= month_start(), UsageEvent.kind.like("ai%"))):
        mod = by_module.setdefault(
            ev.module or "other",
            {"module": ev.module or "other", "calls": 0, "tokens_in": 0, "tokens_out": 0, "ai_cost_usd": 0.0},
        )
        mod["calls"] += 1
        mod["tokens_in"] += ev.tokens_in or 0
        mod["tokens_out"] += ev.tokens_out or 0
        mod["ai_cost_usd"] = round(mod["ai_cost_usd"] + (ev.ai_cost_usd or 0.0), 4)
    return {
        "since": since.date().isoformat(),
        "rows": out,
        "modules_this_month": sorted(by_module.values(), key=lambda x: -x["calls"]),
    }


# ------------------------------------------------------------------------------------------ shared profile library


@router.get("/profiles")
def shared_library(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict[str, Any]:
    """Shared profiles with their age, and the latest scheduled refresh report."""
    settings = get_settings()
    items = []
    for rec in db.scalars(
        select(JournalProfileRecord)
        .where(JournalProfileRecord.visibility == "shared", JournalProfileRecord.deleted_at.is_(None))
        .order_by(JournalProfileRecord.journal_name)
    ):
        verified = rec.last_verified_date
        age_days = (date.today() - verified).days if verified else None
        items.append(
            {
                "id": rec.id,
                "journal_name": rec.journal_name,
                "publisher": rec.publisher,
                "issn_print": rec.issn_print,
                "issn_online": rec.issn_online,
                "last_verified_date": _iso(verified),
                "age_days": age_days,
                "older_than_12_months": age_days is not None and age_days > 365,
                "refresh_due": age_days is None or age_days > settings.profile_refresh_days,
            }
        )
    report = db.scalars(select(RefreshReport).order_by(RefreshReport.started_at.desc())).first()
    return {
        "profiles": items,
        "last_refresh": None
        if report is None
        else {"started_at": _iso(report.started_at), "finished_at": _iso(report.finished_at), "results": report.results},
    }


@router.post("/profiles/{profile_id}/unshare")
def unshare(
    profile_id: str, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    """Take a profile out of the shared library. Its owner keeps it as a private profile."""
    rec = db.get(JournalProfileRecord, profile_id)
    if rec is None or rec.deleted_at is not None or rec.visibility != "shared":
        raise api_error(404, "profile.not_found")
    rec.visibility = "private"
    audit.record(
        db,
        "admin.profile_unshared",
        admin,
        target_type="profile",
        target_id=rec.id,
        details={"journal": rec.journal_name},
        request=request,
    )
    db.commit()
    return {"id": rec.id, "visibility": rec.visibility}


@router.post("/profiles/refresh-all", status_code=202)
def refresh_all(request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict[str, str]:
    """Start the shared-library refresh now instead of waiting for the monthly schedule."""
    from app.connectors.refresh import refresh_profiles
    from app.workers.tasks import refresh_profiles_task

    if not get_settings().contact_email.strip():
        raise api_error(409, "connector.not_configured")
    audit.record(db, "admin.refresh_started", admin, target_type="profile_library", request=request)
    db.commit()
    backend = get_settings().job_backend
    if backend == "celery":
        refresh_profiles_task.delay("shared")
    elif backend == "thread":
        threading.Thread(target=refresh_profiles, args=("shared",), daemon=True).start()
    else:
        refresh_profiles("shared")
    return {"status": "started"}


# ------------------------------------------------------------------------------------------------- indexing lists


def _list_view(lst: IndexingList) -> dict[str, Any]:
    return {
        "id": lst.id,
        "list_type": lst.list_type,
        "file_name": lst.file_name,
        "file_date": _iso(lst.file_date),
        "loaded_at": _iso(lst.loaded_at),
        "row_count": lst.row_count,
        "source_note": lst.source_note,
        "active": lst.active,
    }


@router.get("/indexing-lists")
def indexing_lists(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> dict[str, Any]:
    specs = load_config().get_path("indexing_lists:lists", {}) or {}
    return {
        "types": [{"list_type": k, "label": v.get("label"), "where": v.get("where")} for k, v in specs.items()],
        "lists": [
            _list_view(x) for x in db.scalars(select(IndexingList).order_by(IndexingList.loaded_at.desc()).limit(100))
        ],
    }


@router.post("/indexing-lists")
async def upload_indexing_list(
    request: Request,
    list_type: str = Form(...),
    file: UploadFile = File(...),
    file_date: str | None = Form(None),
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, Any]:
    """Load a list file (SJR, Master Journal List, Scopus discontinued titles, hijacked journals). Replaces the
    previous list of the same type."""
    name = Path(file.filename or "list.csv").name
    suffix = Path(name).suffix.lower()
    if suffix not in LIST_SUFFIXES:
        raise api_error(415, "admin.list_bad_type", allowed=", ".join(sorted(LIST_SUFFIXES)))
    data = await file.read(MAX_LIST_BYTES + 1)
    if len(data) > MAX_LIST_BYTES:
        raise api_error(413, "admin.list_too_large", mb=MAX_LIST_BYTES // (1024 * 1024))
    try:
        when = date.fromisoformat(file_date) if file_date else None
    except ValueError as exc:
        raise api_error(422, "admin.bad_date") from exc
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / re.sub(r"[^A-Za-z0-9._-]", "_", name)
        path.write_bytes(data)
        try:
            lst = load_list_file(db, load_config(), list_type, path, loaded_by=admin.id, source_note=note, file_date=when)
        except ListFormatError as exc:
            db.rollback()
            raise api_error(422, "admin.list_format", detail=str(exc)[:300]) from exc
        except ValueError as exc:
            db.rollback()
            raise api_error(422, "admin.list_unknown_type", list_type=list_type) from exc
    lst.file_name = name
    audit.record(
        db,
        "admin.list_loaded",
        admin,
        target_type="indexing_list",
        target_id=lst.id,
        details={"list_type": list_type, "file": name, "rows": lst.row_count},
        request=request,
    )
    db.commit()
    return _list_view(lst)


@router.delete("/indexing-lists/{list_id}")
def remove_indexing_list(
    list_id: str, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    """Stop using a list. Reports then show "Not checked" for that source."""
    lst = db.get(IndexingList, list_id)
    if lst is None:
        raise api_error(404, "admin.list_not_found")
    lst.active = False
    audit.record(
        db,
        "admin.list_removed",
        admin,
        target_type="indexing_list",
        target_id=lst.id,
        details={"list_type": lst.list_type, "file": lst.file_name},
        request=request,
    )
    db.commit()
    return _list_view(lst)


# ---------------------------------------------------------------------------------------- settings and API keys


class SettingsIn(BaseModel):
    changes: dict[str, str | None]


@router.get("/settings")
def get_admin_settings(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> list[dict[str, Any]]:
    return runtime_settings.describe(db)


@router.put("/settings")
def put_admin_settings(
    body: SettingsIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    try:
        changed = runtime_settings.update(db, admin, body.changes, request)
    except runtime_settings.SettingError as exc:
        db.rollback()
        raise api_error(422, exc.key, **exc.params) from exc
    return {"changed": changed, "settings": runtime_settings.describe(db)}


# -------------------------------------------------------------------------------------------------- config editor


class ConfigIn(BaseModel):
    text: str = Field(max_length=MAX_CONFIG_BYTES)
    note: str | None = Field(default=None, max_length=300)


def _config_path(name: str) -> Path:
    if name not in CONFIG_FILES:
        raise api_error(404, "admin.config_unknown", name=name)
    return Path(get_settings().config_dir) / name


def _history_dir() -> Path:
    return Path(get_settings().config_dir) / ".history"


@router.get("/config")
def config_files(admin: User = Depends(require_admin)) -> list[dict[str, Any]]:
    out = []
    for name in CONFIG_FILES:
        path = Path(get_settings().config_dir) / name
        stat = path.stat()
        out.append(
            {
                "name": name,
                "bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
                "writable": os.access(path, os.W_OK),
            }
        )
    return out


@router.get("/config/{name}")
def config_file(name: str, admin: User = Depends(require_admin)) -> dict[str, Any]:
    path = _config_path(name)
    text = path.read_text(encoding="utf-8")
    history = sorted(_history_dir().glob(f"{name}.*.bak"), reverse=True)[:20] if _history_dir().is_dir() else []
    return {
        "name": name,
        "text": text,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "history": [{"id": h.name, "saved_at": h.name.removeprefix(f"{name}.").removesuffix(".bak")} for h in history],
    }


@router.get("/config/{name}/history/{entry}")
def config_history_entry(name: str, entry: str, admin: User = Depends(require_admin)) -> dict[str, Any]:
    _config_path(name)
    if not re.fullmatch(re.escape(name) + r"\.\d{8}T\d{6}Z\.bak", entry):
        raise api_error(404, "admin.config_unknown", name=entry)
    path = _history_dir() / entry
    if not path.is_file():
        raise api_error(404, "admin.config_unknown", name=entry)
    return {"name": name, "id": entry, "text": path.read_text(encoding="utf-8")}


@router.put("/config/{name}")
def save_config_file(
    name: str, body: ConfigIn, request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)
) -> dict[str, Any]:
    """Validate and save one YAML file. The previous version is kept in config/.history; nothing is saved if the
    new text does not parse or the whole configuration no longer loads."""
    path = _config_path(name)
    try:
        parsed = yaml.safe_load(body.text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise api_error(422, "admin.config_yaml", line=(mark.line + 1) if mark else None, detail=str(exc)[:300]) from exc
    if parsed is not None and not isinstance(parsed, dict):
        raise api_error(422, "admin.config_not_mapping")
    config_dir = Path(get_settings().config_dir)
    with tempfile.TemporaryDirectory() as tmp:
        for other in CONFIG_FILES:
            (Path(tmp) / other).write_bytes((config_dir / other).read_bytes())
        (Path(tmp) / name).write_text(body.text, encoding="utf-8")
        try:
            load_config(Path(tmp))
        except Exception as exc:
            raise api_error(422, "admin.config_invalid", detail=str(exc)[:300]) from exc
    old = path.read_text(encoding="utf-8")
    if old == body.text:
        return config_file(name, admin)
    _history_dir().mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (_history_dir() / f"{name}.{stamp}.bak").write_text(old, encoding="utf-8")
    fd, tmp_path = tempfile.mkstemp(dir=config_dir, prefix=f".{name}.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(body.text)
    os.replace(tmp_path, path)
    audit.record(
        db,
        "admin.config_saved",
        admin,
        target_type="config",
        target_id=name,
        details={
            "before_sha256": hashlib.sha256(old.encode()).hexdigest(),
            "after_sha256": hashlib.sha256(body.text.encode()).hexdigest(),
            "note": body.note,
        },
        request=request,
    )
    db.commit()
    return config_file(name, admin)


# ------------------------------------------------------------------------------------------------------ audit log


@router.get("/audit")
def audit_log(
    limit: int = 100,
    offset: int = 0,
    action: str | None = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, Any]:
    limit = max(1, min(limit, 500))
    query = select(AuditLog)
    if action:
        query = query.where(AuditLog.action.like(f"{action}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(AuditLog.created_at.desc()).offset(max(0, offset)).limit(limit))
    return {
        "total": total,
        "entries": [
            {
                "id": r.id,
                "created_at": _iso(r.created_at),
                "actor_email": r.actor_email,
                "action": r.action,
                "target_type": r.target_type,
                "target_id": r.target_id,
                "details": r.details,
                "ip": r.ip,
            }
            for r in rows
        ],
    }
