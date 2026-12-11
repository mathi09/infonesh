"""Journal Connector API: search, connect, refresh, manual text, templates, confirmation, changes, notices."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.providers import ai_status
from app.api.deps import api_error, current_user
from app.connectors import search as journal_search
from app.connectors.extract import extract
from app.connectors.http import ConnectorNotConfigured, PoliteClient
from app.connectors.issn import normalise
from app.connectors.lists import list_summary
from app.connectors.requirements import FIELDS, get_path
from app.connectors.service import apply_template, confirm_fields, refresh_due
from app.core.config import get_settings
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.orm import (
    ConnectorJob,
    FetchedPage,
    JournalProfileRecord,
    JournalProfileVersion,
    Notification,
    ProfileChange,
    User,
    utcnow,
)
from app.workers.tasks import enqueue_connector_job

router = APIRouter(tags=["journals"])
MANUAL_TEXT_LIMIT = 200_000
MANUAL_FILE_TYPES = {".pdf", ".html", ".htm", ".txt", ".docx"}


class Candidate(BaseModel):
    title: str
    publisher: str | None = None
    issn_print: str | None = None
    issn_online: str | None = None
    issn_l: str | None = None
    homepage_url: str | None = None
    openalex_id: str | None = None


class ConnectIn(BaseModel):
    candidate: Candidate
    user_homepage: str | None = Field(None, description="The journal website the user reached, for the hijack check")


class ManualTextIn(BaseModel):
    text: str


class TemplateIn(BaseModel):
    template_id: str


class ConfirmIn(BaseModel):
    fields: list[str]


def _client() -> PoliteClient:
    try:
        return PoliteClient()
    except ConnectorNotConfigured as exc:
        raise api_error(503, "connector.no_contact_email") from exc


def _profile(db: Session, user: User, profile_id: str, write: bool = False) -> JournalProfileRecord:
    rec = db.get(JournalProfileRecord, profile_id)
    if rec is None or rec.deleted_at is not None or (rec.owner_id != user.id and rec.visibility != "shared"):
        raise api_error(404, "profile.not_found")
    if write and rec.owner_id != user.id and user.role != "master_admin":
        raise api_error(403, "profile.not_owner")
    return rec


def _job_json(job: ConnectorJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "profile_id": job.profile_id,
        "kind": job.kind,
        "status": job.status,
        "outcome": job.outcome,
        "error_key": job.error_key,
        "steps": [s for s in job.steps or [] if s.get("step") != "request"],
        "created_at": job.created_at.isoformat(),
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


def _start_job(
    db: Session, rec: JournalProfileRecord, user: User, kind: str, text: str | None = None, homepage: str | None = None
) -> ConnectorJob:
    running = db.scalars(
        select(ConnectorJob).where(ConnectorJob.profile_id == rec.id, ConnectorJob.status.in_(["queued", "running"]))
    ).first()
    if running is not None:
        return running
    job = ConnectorJob(
        profile_id=rec.id,
        user_id=user.id,
        kind=kind,
        manual_text=text,
        steps=[{"step": "request", "user_homepage": homepage}] if homepage else [],
    )
    db.add(job)
    db.commit()
    enqueue_connector_job(job.id)
    db.refresh(job)
    return job


@router.get("/api/journals/status")
def connector_status(db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """What is configured: contact email, AI provider, licensed APIs (yes or no only), loaded list files."""
    s = get_settings()
    return {
        "connector_configured": bool(s.contact_email.strip()),
        "ai": ai_status(s),
        "scopus_api": bool(s.elsevier_api_key),
        "clarivate_api": bool(s.clarivate_api_key),
        "openalex_key": bool(s.openalex_api_key),
        "lists": list_summary(db),
        "max_journals_per_run": s.max_journals_per_run,
        "refresh_days": s.profile_refresh_days,
    }


@router.get("/api/journals/search")
def search_journals(q: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Candidates from Crossref and OpenAlex. Similar names are all shown; the user chooses."""
    if len(q.strip()) < 3:
        raise api_error(422, "journal.query_too_short")
    with _client() as client:
        result = journal_search.search(client, db, q, rows=10)
    db.commit()  # API cache entries
    issns = {i for c in result["candidates"] for i in c["issns"]}
    known = db.scalars(
        select(JournalProfileRecord).where(
            JournalProfileRecord.deleted_at.is_(None),
            or_(JournalProfileRecord.owner_id == user.id, JournalProfileRecord.visibility == "shared"),
            or_(JournalProfileRecord.issn_print.in_(issns), JournalProfileRecord.issn_online.in_(issns)),
        )
    ).all()
    for c in result["candidates"]:
        match = next((r for r in known if {r.issn_print, r.issn_online} & set(c["issns"])), None)
        c["existing_profile_id"] = match.id if match else None
        c["existing_profile_shared"] = bool(match and match.visibility == "shared")
    return result


@router.post("/api/journals/connect")
def connect_journal(body: ConnectIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Create (or reuse) a profile for the chosen journal and start retrieving its guidelines."""
    if not get_settings().contact_email.strip():
        raise api_error(503, "connector.no_contact_email")
    c = body.candidate
    issns = [i for i in (normalise(c.issn_print), normalise(c.issn_online), normalise(c.issn_l)) if i]
    rec = None
    if issns:
        rec = db.scalars(
            select(JournalProfileRecord)
            .where(
                JournalProfileRecord.deleted_at.is_(None),
                or_(JournalProfileRecord.owner_id == user.id, JournalProfileRecord.visibility == "shared"),
                or_(JournalProfileRecord.issn_print.in_(issns), JournalProfileRecord.issn_online.in_(issns)),
            )
            .order_by(JournalProfileRecord.owner_id != user.id)
        ).first()
    created = rec is None
    if rec is None:
        rec = JournalProfileRecord(
            owner_id=user.id,
            visibility="private",
            journal_name=c.title,
            publisher=c.publisher,
            issn_print=normalise(c.issn_print),
            issn_online=normalise(c.issn_online) or (normalise(c.issn_l) if not c.issn_print else None),
            homepage_url=c.homepage_url,
            openalex_id=c.openalex_id,
            connector_status="pending",  # until the first retrieval finishes
        )
        db.add(rec)
        db.flush()
    job = None
    if created or refresh_due(rec, get_settings()) or rec.connector_status in ("manual", "not_accessible", "pending"):
        job = _start_job(db, rec, user, "connect", homepage=body.user_homepage)
    db.commit()
    return {"profile_id": rec.id, "created": created, "job": _job_json(job) if job else None}


@router.post("/api/profiles/{profile_id}/refresh")
def refresh_profile(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Fetch the journal's pages again now."""
    rec = _profile(db, user, profile_id)
    if not get_settings().contact_email.strip():
        raise api_error(503, "connector.no_contact_email")
    return _job_json(_start_job(db, rec, user, "refresh"))


@router.get("/api/journals/jobs/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    job = db.get(ConnectorJob, job_id)
    if job is None:
        raise api_error(404, "connector.job_not_found")
    _profile(db, user, job.profile_id)
    return _job_json(job)


@router.post("/api/profiles/{profile_id}/manual-text")
def manual_text(
    profile_id: str, body: ManualTextIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Manual route: the user pastes the journal's guidelines."""
    rec = _profile(db, user, profile_id, write=True)
    text = body.text.strip()
    if len(text.split()) < 20:
        raise api_error(422, "connector.manual_too_short")
    if len(text) > MANUAL_TEXT_LIMIT:
        raise api_error(413, "connector.manual_too_long", max_chars=MANUAL_TEXT_LIMIT)
    return _job_json(_start_job(db, rec, user, "manual", text=text))


@router.post("/api/profiles/{profile_id}/manual-file")
async def manual_file(
    profile_id: str, file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Manual route: the user uploads the guidelines page saved as PDF (or HTML, Word or text)."""
    rec = _profile(db, user, profile_id, write=True)
    name = (file.filename or "").lower()
    ext = name[name.rfind(".") :] if "." in name else ""
    if ext not in MANUAL_FILE_TYPES:
        raise api_error(415, "connector.manual_file_type")
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise api_error(413, "upload.too_large", max_mb=get_settings().max_upload_mb)
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise api_error(415, "connector.manual_file_type")
    if ext == ".txt":
        text = data.decode("utf-8", errors="replace")
    else:
        ctype = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }
        try:
            text = extract(data, ctype.get(ext, "text/html"), "upload" + ext).text
        except Exception as exc:
            raise api_error(422, "connector.manual_file_unreadable") from exc
    if len(text.split()) < 20:
        raise api_error(422, "connector.manual_file_unreadable")
    return _job_json(_start_job(db, rec, user, "manual_upload", text=text[:MANUAL_TEXT_LIMIT]))


@router.get("/api/journals/templates")
def templates() -> list[dict[str, Any]]:
    tpls = load_config().get_path("publisher_templates:templates", {}) or {}
    return [
        {
            "id": k,
            "label": v.get("label", k),
            "fields": sorted((v.get("values") or {}).keys()),
            "note": (v.get("source") or {}).get("note"),
        }
        for k, v in tpls.items()
    ]


@router.post("/api/profiles/{profile_id}/template")
def use_template(
    profile_id: str, body: TemplateIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Fill empty fields from a publisher template (only when the guidelines could not be read)."""
    rec = _profile(db, user, profile_id, write=True)
    try:
        ver = apply_template(db, rec, body.template_id, user.id)
    except KeyError as exc:
        raise api_error(404, "connector.template_not_found") from exc
    db.commit()
    return {"profile_id": rec.id, "version_id": ver.id}


@router.post("/api/profiles/{profile_id}/confirm")
def confirm(
    profile_id: str, body: ConfirmIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Confirm auto-extracted values as correct."""
    rec = _profile(db, user, profile_id, write=True)
    try:
        ver = confirm_fields(db, rec, body.fields, user.id)
    except ValueError as exc:
        raise api_error(404, "profile.not_found") from exc
    db.commit()
    return {"profile_id": rec.id, "version_id": ver.id}


@router.get("/api/profiles/{profile_id}/sources")
def sources(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Pages fetched by the latest connector job, including refusals, and the job's steps."""
    rec = _profile(db, user, profile_id)
    job = db.scalars(
        select(ConnectorJob).where(ConnectorJob.profile_id == rec.id).order_by(ConnectorJob.created_at.desc())
    ).first()
    pages = (
        db.scalars(select(FetchedPage).where(FetchedPage.job_id == job.id).order_by(FetchedPage.retrieved_at)).all()
        if job
        else []
    )
    return {
        "connector_status": rec.connector_status,
        "last_fetched_at": rec.last_fetched_at.isoformat() if rec.last_fetched_at else None,
        "refresh_due": refresh_due(rec, get_settings()),
        "job": _job_json(job) if job else None,
        "pages": [
            {
                "url": p.final_url or p.url,
                "page_type": p.page_type,
                "found_by": p.found_by,
                "access_status": p.access_status,
                "http_status": p.http_status,
                "reason": p.reason,
                "retrieved_at": p.retrieved_at.isoformat() if p.retrieved_at else None,
                "content_hash": p.content_hash,
                "words": len((p.text or "").split()),
                "title": p.title,
            }
            for p in pages
        ],
    }


READ_OUTCOMES = {"connected", "partial", "pasted"}


def _empty_value(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


@router.get("/api/profiles/{profile_id}/requirements")
def requirements(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Every requirement the connector looks for, with its value and where it came from.

    state: auto (High confidence, used in checks), check (Medium or Low: findings say "Check"), confirmed (by a
    user), manual (entered by hand), template, database (DOAJ or OpenAlex), not_stated (the guidelines were read
    and say nothing about it), not_extracted (guidelines read but the AI was not available), not_provided.
    """
    rec = _profile(db, user, profile_id)
    current = db.get(JournalProfileVersion, rec.current_version_id) if rec.current_version_id else None
    data: dict[str, Any] = (current.data if current else None) or {}
    prov: dict[str, Any] = data.get("field_provenance") or {}
    outcome = (data.get("connector") or {}).get("outcome")
    read = outcome in READ_OUTCOMES or rec.connector_status == "pasted"
    extracted = bool(data.get("extraction"))
    rows = []
    for name, (kind, _desc) in FIELDS.items():
        value = get_path(data, name)
        p = prov.get(name)
        if p:
            method, conf, confirmed = p.get("method", "manual"), p.get("confidence", "High"), p.get("confirmed_by_user")
            if method == "auto_extracted":
                state = "confirmed" if confirmed else ("auto" if conf == "High" else "check")
            else:
                state = {"template": "template", "database": "database"}.get(method, "manual")
        elif not _empty_value(value) and value is not False:
            state = "manual"
        elif read and extracted:
            state = "not_stated"
        elif read:
            state = "not_extracted"
        else:
            state = "not_provided"
        rows.append(
            {
                "field": name,
                "kind": kind,
                "value": value,
                "state": state,
                "confidence": (p or {}).get("confidence"),
                "confirmed_by_user": bool((p or {}).get("confirmed_by_user")),
                "method": (p or {}).get("method"),
                "source_sentence": (p or {}).get("source_sentence"),
                "url": (p or {}).get("url"),
                "retrieved_at": (p or {}).get("retrieved_at"),
                "notes": (p or {}).get("notes") or [],
            }
        )
    return {
        "profile_id": rec.id,
        "connector_status": rec.connector_status,
        "guidelines_read": read,
        "extraction": data.get("extraction"),
        "rows": rows,
    }


@router.get("/api/profiles/{profile_id}/changes")
def changes(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """Requirement changes detected when the guidelines changed (old value, new value, source sentence)."""
    rec = _profile(db, user, profile_id)
    rows = db.scalars(
        select(ProfileChange).where(ProfileChange.profile_id == rec.id).order_by(ProfileChange.detected_at.desc())
    )
    return [
        {"id": c.id, "detected_at": c.detected_at.isoformat(), "to_version_id": c.to_version_id, "changes": c.changes}
        for c in rows
    ]


@router.get("/api/notifications")
def notifications(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .order_by(Notification.created_at.desc())
        .limit(50)
    )
    return [{"id": n.id, "kind": n.kind, "params": n.params, "created_at": n.created_at.isoformat()} for n in rows]


@router.post("/api/notifications/{notification_id}/read")
def mark_read(notification_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise api_error(404, "notification.not_found")
    n.read_at = utcnow()
    db.commit()
    return {"id": n.id, "read": True}
