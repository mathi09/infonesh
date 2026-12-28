"""Journal Connector jobs: connect, refresh, manual text, template (Sections 6.1 to 6.6).

A job builds a new version of the journal profile from official sources. Earlier versions stay as they are,
so a past report can always be reproduced.
"""

from __future__ import annotations

import hashlib
import traceback
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import AIError
from app.ai.providers import get_provider, load_prompt, record_usage
from app.connectors.adapters.engine import JournalIdentity
from app.connectors.apis import crossref, openalex
from app.connectors.cache import record_manual
from app.connectors.http import ConnectorNotConfigured, PoliteClient
from app.connectors.indexing import run_indexing_checks
from app.connectors.requirements import (
    PROMPT_NAME,
    PROMPT_VERSION,
    SourceText,
    extract_requirements,
    merge_extracted,
    set_path,
)
from app.connectors.retrieval import RetrievalResult, retrieve
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle, load_config
from app.models.db import new_session
from app.models.orm import (
    ConnectorJob,
    JournalProfileRecord,
    JournalProfileVersion,
    Notification,
    ProfileChange,
    ReviewRun,
    RunTarget,
    User,
    utcnow,
)
from app.models.profile import JournalProfile, Provenance

log = get_logger(__name__)
CONNECTOR_NAME = "Journal Connector (automatic)"
GUIDELINE_PAGE_TYPES = ("author_guidelines", "linked_document", "policy", "aims_scope", "manual")


# ------------------------------------------------------------------------------------------------ helpers


def current_profile(db: Session, rec: JournalProfileRecord) -> JournalProfile | None:
    ver = db.get(JournalProfileVersion, rec.current_version_id) if rec.current_version_id else None
    return JournalProfile.model_validate(ver.data) if ver else None


def save_version(
    db: Session, rec: JournalProfileRecord, data: dict[str, Any], created_by: str, note: str
) -> JournalProfileVersion:
    """Store a new profile version and update the record's summary columns."""
    profile = JournalProfile.model_validate(data)
    last = max((v.version_no for v in rec.versions), default=0)
    ver = JournalProfileVersion(
        profile_id=rec.id, version_no=last + 1, data=profile.model_dump(mode="json"), created_by=created_by, change_note=note
    )
    db.add(ver)
    db.flush()
    rec.current_version_id = ver.id
    rec.journal_name, rec.publisher = profile.journal_name, profile.publisher
    rec.issn_print, rec.issn_online = profile.issn_print, profile.issn_online
    rec.homepage_url = profile.homepage_url or rec.homepage_url
    rec.last_verified_date = profile.last_verified_date
    rec.updated_at = utcnow()
    return ver


def identity_for(rec: JournalProfileRecord, profile: JournalProfile | None) -> JournalIdentity:
    return JournalIdentity(
        title=rec.journal_name,
        publisher=rec.publisher,
        issn_print=rec.issn_print,
        issn_online=rec.issn_online,
        homepage_url=rec.homepage_url or (profile.homepage_url if profile else None),
        openalex_id=rec.openalex_id,
    )


def enrich_identity(client: PoliteClient, db: Session, ident: JournalIdentity) -> dict[str, Any] | None:
    """Look the journal up in OpenAlex and Crossref by ISSN (cached). Returns the OpenAlex record."""
    oa: dict[str, Any] | None = None
    for issn in ident.issns:
        oa = openalex.source_by_issn(client, db, issn)
        if oa:
            break
    if oa:
        ident.publisher = ident.publisher or oa.get("publisher")
        ident.issn_l = oa.get("issn_l")
        ident.is_ojs = oa.get("is_ojs")
        ident.openalex_id = ident.openalex_id or oa.get("openalex_id")
        if oa.get("homepage_url"):
            ident.official_homepages["openalex"] = oa["homepage_url"]
    if not ident.publisher:
        for issn in ident.issns:
            cr = crossref.journal_by_issn(client, db, issn)
            if cr:
                ident.publisher = cr.get("publisher")
                break
    if not ident.homepage_url:
        ident.homepage_url = ident.official_homepages.get("openalex")
    return oa


def guidelines_hash(pages: list[tuple[str, str | None]]) -> str | None:
    """One hash over the content hashes of the guideline pages (order-independent)."""
    hashes = sorted(h for pt, h in pages if h and pt in GUIDELINE_PAGE_TYPES)
    return hashlib.sha256("|".join(hashes).encode()).hexdigest() if hashes else None


def notify_recent_reviewers(
    db: Session, rec: JournalProfileRecord, change: ProfileChange, settings: Settings, exclude: str | None = None
) -> int:
    """In-app notice to users who reviewed against this journal recently (default: 90 days)."""
    since = datetime.now(UTC) - timedelta(days=settings.change_notice_days)
    users = set(
        db.scalars(
            select(ReviewRun.owner_id)
            .join(RunTarget, RunTarget.run_id == ReviewRun.id)
            .join(JournalProfileVersion, JournalProfileVersion.id == RunTarget.profile_version_id)
            .where(JournalProfileVersion.profile_id == rec.id, ReviewRun.created_at >= since)
        )
    )
    fields = [c["field"] for c in change.changes][:20]
    for uid in users:
        db.add(
            Notification(
                user_id=uid,
                kind="profile_changed",
                params={"profile_id": rec.id, "journal_name": rec.journal_name, "change_id": change.id, "fields": fields},
            )
        )
    _email_change_notice(db, rec, users, fields, settings)
    return len(users)


def _email_change_notice(
    db: Session, rec: JournalProfileRecord, user_ids: set[str], fields: list[str], settings: Settings
) -> None:
    """Also email the notice to users who keep email notices on (Settings page). Failures never stop the job."""
    from app.core import mailer
    from app.core.i18n import has_key, t

    url = f"{settings.public_base_url.rstrip('/')}/profiles/{rec.id}"
    for uid in user_ids:
        user = db.get(User, uid)
        if user is None or not user.is_active or not user.email_notifications or user.password_hash is None:
            continue
        lang = user.locale
        names = [t(f"profile_fields.{f}", lang) if has_key(f"profile_fields.{f}", lang) else f for f in fields]
        try:
            mailer.send(
                user.email,
                "profile_changed",
                lang,
                settings,
                journal=rec.journal_name,
                fields=", ".join(names) or "-",
                url=url,
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("change notice email not sent: %s", type(exc).__name__)


class JobLog:
    """Collects the steps of a connector job for the progress view."""

    def __init__(self, db: Session, job: ConnectorJob):
        self.db, self.job = db, job
        self.steps: list[dict[str, Any]] = list(job.steps or [])

    def __call__(self, step: str, status: str, **params: Any) -> None:
        self.steps.append({"step": step, "status": status, "at": datetime.now(UTC).isoformat(), **params})
        self.job.steps = list(self.steps)
        self.db.flush()


# ------------------------------------------------------------------------------------------------ extraction


def _extract_and_merge(
    db: Session,
    settings: Settings,
    config: ConfigBundle,
    rec: JournalProfileRecord,
    previous: JournalProfile | None,
    base: dict[str, Any],
    sources: list[SourceText],
    user_id: str | None,
    step: JobLog,
) -> tuple[dict[str, Any], list[dict[str, Any]], str | None]:
    """Run AI extraction on the sources and merge into the profile. Returns (data, changes, error key)."""
    if not sources:
        return base, [], None
    ext_cfg = config.get_path("connector:extraction", {}) or {}
    try:
        provider = get_provider(settings)
        result = extract_requirements(
            provider,
            rec.journal_name,
            sources,
            threshold=float(ext_cfg.get("source_match_threshold", 90)),
            max_chars_page=int(ext_cfg.get("max_chars_per_page", 60_000)),
            max_chars_total=int(ext_cfg.get("max_chars_total", 150_000)),
        )
    except AIError as exc:
        step("extraction", "not_available", reason=exc.key)
        if user_id:
            record_usage(
                db,
                user_id=user_id,
                module="connector.extraction",
                prompt=load_prompt(PROMPT_NAME, PROMPT_VERSION),
                result=None,
            )
        return base, [], exc.key
    if user_id:
        record_usage(db, user_id=user_id, module="connector.extraction", prompt=result.prompt, result=result.ai_result)
    step("extraction", "done", values=len(result.fields), dropped=len(result.dropped), prompt=result.prompt.id)
    data, changes = merge_extracted(base, previous, result.fields)
    data.setdefault("extraction", {})
    data["extraction"] = {
        "prompt_version": result.prompt.id,
        "model": result.ai_result.model if result.ai_result else None,
        "dropped": result.dropped,
        "at": datetime.now(UTC).isoformat(),
    }
    return data, changes, None


def _apply_database_values(data: dict[str, Any], doaj_rec: dict[str, Any] | None, oa: dict[str, Any] | None) -> None:
    """Open access status from DOAJ and OpenAlex; peer review type from DOAJ when the guidelines did not state it."""
    oa_block = data.setdefault("open_access", {})
    if doaj_rec is not None:
        oa_block["in_doaj"] = True
        oa_block["is_oa"] = True
        if doaj_rec.get("has_apc") is not None:
            amounts = ", ".join(
                f"{a.get('price')} {a.get('currency')}" for a in doaj_rec.get("apc_max") or [] if a.get("price")
            )
            oa_block["apc_note"] = (
                f"DOAJ: {'charges an APC' if doaj_rec['has_apc'] else 'no APC'}{(' (' + amounts + ')') if amounts else ''}; "
                f"source {doaj_rec.get('record_url')}, retrieved {doaj_rec.get('retrieved_at', '')[:10]}"
            )
    elif oa is not None:
        oa_block["in_doaj"] = bool(oa.get("is_in_doaj")) if oa.get("is_in_doaj") is not None else None
        oa_block["is_oa"] = oa.get("is_oa")
    prov = data.setdefault("field_provenance", {})
    # Open access status is shown with its source and date, like every other database value (Rule 4.8).
    if doaj_rec is not None:
        oa_src = ("DOAJ: listed", doaj_rec.get("record_url"), doaj_rec.get("retrieved_at"))
    elif oa is not None and oa.get("is_oa") is not None:
        oa_id = oa.get("openalex_id")
        oa_src = (
            f"OpenAlex: is_oa = {oa.get('is_oa')}, is_in_doaj = {oa.get('is_in_doaj')}",
            f"https://openalex.org/{oa_id}" if oa_id else None,
            oa.get("retrieved_at"),
        )
    else:
        oa_src = None
    if oa_src is not None:
        prov["open_access.is_oa"] = Provenance(
            source_sentence=oa_src[0],
            url=oa_src[1],
            retrieved_at=datetime.fromisoformat(oa_src[2]) if oa_src[2] else None,
            confidence="High",
            confirmed_by_user=False,
            method="database",
        ).model_dump(mode="json")
    if doaj_rec and doaj_rec.get("peer_review_type") and not data.get("peer_review_type"):
        data["peer_review_type"] = doaj_rec["peer_review_type"]
        prov["peer_review_type"] = Provenance(
            source_sentence="DOAJ record, review process: " + "; ".join(doaj_rec.get("review_process") or []),
            url=doaj_rec.get("record_url"),
            retrieved_at=datetime.fromisoformat(doaj_rec["retrieved_at"]) if doaj_rec.get("retrieved_at") else None,
            confidence="Medium",
            confirmed_by_user=False,
            method="database",
        ).model_dump(mode="json")


def _source_pages(result: RetrievalResult) -> list[dict[str, Any]]:
    return [
        {
            "url": p.row.final_url or p.row.url,
            "page_type": p.row.page_type,
            "retrieved_at": p.row.retrieved_at.isoformat() if p.row.retrieved_at else None,
            "content_hash": p.row.content_hash,
            "access_status": p.row.access_status,
            "found_by": p.row.found_by,
        }
        for p in result.pages
    ]


def _finish_profile(
    db: Session,
    rec: JournalProfileRecord,
    previous: JournalProfile | None,
    data: dict[str, Any],
    changes: list[dict[str, Any]],
    new_hash: str | None,
    settings: Settings,
    created_by: str,
    note: str,
) -> tuple[JournalProfileVersion, ProfileChange | None]:
    ver = save_version(db, rec, data, created_by, note)
    change = None
    if previous is not None and changes:
        change = ProfileChange(profile_id=rec.id, from_version_id=None, to_version_id=ver.id, changes=changes)
        prev_ver = [v for v in rec.versions if v.id != ver.id]
        if prev_ver:
            change.from_version_id = max(prev_ver, key=lambda v: v.version_no).id
        db.add(change)
        db.flush()
        notify_recent_reviewers(db, rec, change, settings)
    rec.guidelines_hash = new_hash or rec.guidelines_hash
    return ver, change


# ------------------------------------------------------------------------------------------------ jobs


def connect_profile(
    db: Session,
    job: ConnectorJob,
    settings: Settings | None = None,
    config: ConfigBundle | None = None,
    client: PoliteClient | None = None,
    user_homepage: str | None = None,
) -> str:
    """Connect or refresh one profile from official sources. Returns the outcome."""
    settings = settings or get_settings()
    config = config or load_config()
    rec = db.get(JournalProfileRecord, job.profile_id)
    if rec is None:
        raise ValueError("profile not found")
    step = JobLog(db, job)
    previous = current_profile(db, rec)
    own_client = client is None
    client = client or PoliteClient(settings, config)
    try:
        ident = identity_for(rec, previous)
        oa = enrich_identity(client, db, ident)
        step("identity", "done", publisher=ident.publisher, issns=ident.issns, homepage=ident.homepage_url)
        result = retrieve(db, client, config, ident, rec.id, job.id, step)
        report = run_indexing_checks(db, client, settings, config, ident, oa, result.doaj_record, user_homepage)
        step("indexing", "done", warnings=len(report.warnings))
    finally:
        if own_client:
            client.close()

    base = previous.model_dump(mode="json") if previous else {"journal_name": rec.journal_name}
    base.update(
        {
            "journal_name": rec.journal_name,
            "publisher": ident.publisher or base.get("publisher"),
            "issn_print": rec.issn_print or base.get("issn_print"),
            "issn_online": rec.issn_online or base.get("issn_online"),
            "homepage_url": ident.homepage_url or base.get("homepage_url"),
            "indexing": report.profile_indexing(),
            "metrics": [{k: m.get(k) for k in ("name", "value", "year", "source", "retrieved_at")} for m in report.metrics],
            "source_pages": _source_pages(result),
            "connector": {
                "outcome": result.outcome,
                "adapter": result.adapter_id,
                "blocked_sites": result.blocked_sites,
                "indexing": report.as_dict(),
                "job_id": job.id,
                "at": datetime.now(UTC).isoformat(),
            },
        }
    )
    _apply_database_values(base, result.doaj_record, oa)
    new_hash = guidelines_hash([(p.row.page_type, p.row.content_hash) for p in result.usable])
    rec.last_fetched_at = utcnow()
    rec.openalex_id = ident.openalex_id or rec.openalex_id

    unchanged = previous is not None and new_hash is not None and new_hash == rec.guidelines_hash
    sources = [
        SourceText(p.row.final_url or p.row.url, p.row.retrieved_at, p.extracted.text, p.row.page_type)
        for p in result.usable
        if p.extracted and p.row.page_type in GUIDELINE_PAGE_TYPES
    ]
    changes: list[dict[str, Any]] = []
    ai_error = None
    if unchanged:
        step("extraction", "skipped_unchanged")
        data = base
    else:
        data, changes, ai_error = _extract_and_merge(db, settings, config, rec, previous, base, sources, job.user_id, step)
    if result.outcome != "not_accessible":
        data["last_verified_date"] = date.today().isoformat()
        data["verified_by"] = CONNECTOR_NAME
    rec.connector_status = result.outcome
    note = {
        "connected": "Connected to the journal's official sources",
        "partial": "Connected in part (some pages could not be read)",
        "not_accessible": "Could not access automatically",
    }[result.outcome]
    if ai_error:
        note += "; requirements not extracted (AI not available)"
    _finish_profile(db, rec, previous, data, changes, new_hash, settings, job.user_id or "connector", note)
    job.outcome = result.outcome if not ai_error else f"{result.outcome}_no_ai"
    return job.outcome


def manual_text_profile(
    db: Session,
    job: ConnectorJob,
    text: str,
    source_label: str,
    url: str | None,
    settings: Settings | None = None,
    config: ConfigBundle | None = None,
) -> str:
    """Manual fallback (6.3 step 5): text the user pasted or a page they saved as PDF, then the same pipeline."""
    settings = settings or get_settings()
    config = config or load_config()
    rec = db.get(JournalProfileRecord, job.profile_id)
    if rec is None:
        raise ValueError("profile not found")
    step = JobLog(db, job)
    previous = current_profile(db, rec)
    row = record_manual(db, text, "manual", source_label, rec.id, job.id, url)
    step("manual", "ok", words=len(text.split()), found_by=source_label)
    src_url = url or f"{source_label} ({row.retrieved_at.date().isoformat()})"
    base = previous.model_dump(mode="json") if previous else {"journal_name": rec.journal_name}
    pages = list(base.get("source_pages") or [])
    pages.append(
        {
            "url": src_url,
            "page_type": "manual",
            "retrieved_at": row.retrieved_at.isoformat(),
            "content_hash": row.content_hash,
            "access_status": "ok",
            "found_by": source_label,
        }
    )
    base["source_pages"] = pages
    base["source_text"] = text[:200_000]
    sources = [SourceText(src_url, row.retrieved_at, text, "manual")]
    data, changes, ai_error = _extract_and_merge(db, settings, config, rec, previous, base, sources, job.user_id, step)
    if rec.connector_status in ("manual", "not_accessible", "template", "pending"):
        rec.connector_status = "pasted"
    note = "Guidelines text supplied by the user" + ("; requirements not extracted (AI not available)" if ai_error else "")
    _finish_profile(db, rec, previous, data, changes, row.content_hash, settings, job.user_id or "connector", note)
    job.outcome = "pasted" if not ai_error else "pasted_no_ai"
    return job.outcome


def apply_template(
    db: Session, rec: JournalProfileRecord, template_id: str, user_id: str, config: ConfigBundle | None = None
) -> JournalProfileVersion:
    """Fill empty fields from a publisher template (6.6). Values are Low confidence: 'Check' only."""
    config = config or load_config()
    tpl = (config.get_path("publisher_templates:templates", {}) or {}).get(template_id)
    if tpl is None:
        raise KeyError(template_id)
    previous = current_profile(db, rec)
    data = previous.model_dump(mode="json") if previous else {"journal_name": rec.journal_name}
    prov = data.setdefault("field_provenance", {})
    src = tpl.get("source") or {}
    from app.connectors.requirements import _empty, get_path

    for field, value in (tpl.get("values") or {}).items():
        if not _empty(get_path(data, field)):
            continue
        set_path(data, field, value)
        prov[field] = Provenance(
            source_sentence=src.get("sentence"),
            url=src.get("url"),
            retrieved_at=datetime.fromisoformat(src["checked"]) if src.get("checked") else None,
            confidence="Low",
            confirmed_by_user=False,
            method="template",
            notes=[n for n in [src.get("note")] if n],
        ).model_dump(mode="json")
    data["template_name"] = tpl.get("label", template_id)
    if rec.connector_status in ("manual", "not_accessible", "pending"):
        rec.connector_status = "template"
    return save_version(db, rec, data, user_id, f"Template applied: {tpl.get('label', template_id)}")


def confirm_fields(db: Session, rec: JournalProfileRecord, fields: list[str], user_id: str) -> JournalProfileVersion:
    """The user confirms auto-extracted values as they are. Confirmed values drive 'Fail' results."""
    previous = current_profile(db, rec)
    if previous is None:
        raise ValueError("no profile")
    data = previous.model_dump(mode="json")
    prov = data.setdefault("field_provenance", {})
    done = []
    for f in fields:
        p = previous.provenance_for(f)
        key = next((k for k in [f, f.split(".")[0]] if k in prov), None)
        if key is None:
            continue
        prov[key] = p.model_copy(update={"confirmed_by_user": True}).model_dump(mode="json")
        done.append(key)
    return save_version(db, rec, data, user_id, "Confirmed by the user: " + ", ".join(done))


# ------------------------------------------------------------------------------------------------ running jobs


def execute_job(job_id: str, db: Session | None = None) -> None:
    """Run a connector job (in the worker, a thread, or inline in tests)."""
    own = db is None
    db = db or new_session()
    try:
        job = db.get(ConnectorJob, job_id)
        if job is None:
            return
        job.status = "running"
        db.commit()
        try:
            if job.kind in ("manual", "manual_upload"):
                label = "manual_upload" if job.kind == "manual_upload" else "manual_paste"
                manual_text_profile(db, job, job.manual_text or "", label, None)
                job.manual_text = None  # the text is kept as a source page; not twice
            else:
                reached = next((s.get("user_homepage") for s in job.steps or [] if s.get("step") == "request"), None)
                connect_profile(db, job, user_homepage=reached)
            job.status = "done"
        except ConnectorNotConfigured:
            db.rollback()
            job = db.get(ConnectorJob, job_id)
            job.status, job.error_key = "failed", "connector.no_contact_email"
        except Exception:  # noqa: BLE001  (any failure is recorded on the job; the user sees "failed")
            log.error("connector job failed", extra={"job_id": job_id, "trace": traceback.format_exc()})
            db.rollback()
            job = db.get(ConnectorJob, job_id)
            job.status, job.error_key = "failed", "connector.failed"
        if job.status == "failed":
            rec = db.get(JournalProfileRecord, job.profile_id)
            if rec is not None and rec.connector_status == "pending":
                rec.connector_status = "not_accessible"  # so the manual route is offered
        job.finished_at = utcnow()
        db.commit()
    finally:
        if own:
            db.close()


def refresh_due(rec: JournalProfileRecord, settings: Settings) -> bool:
    """True when a connected profile is older than the refresh period (default 30 days)."""
    if rec.connector_status in ("manual", "template") or rec.last_fetched_at is None:
        return False
    last = rec.last_fetched_at if rec.last_fetched_at.tzinfo else rec.last_fetched_at.replace(tzinfo=UTC)
    return datetime.now(UTC) - last > timedelta(days=settings.profile_refresh_days)
