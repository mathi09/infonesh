"""Journal profiles: manual entry, versions, private or shared (Master Admin)."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.models.db import get_db
from app.models.orm import JournalProfileRecord, JournalProfileVersion, User, utcnow
from app.models.profile import JournalProfile, Provenance

router = APIRouter(prefix="/api/profiles", tags=["profiles"])
STALE_DAYS = 365

# Profile fields that hold requirements; a manual value in any of them gets manual provenance.
REQUIREMENT_FIELDS = (
    "word_limit",
    "title",
    "abstract",
    "keywords",
    "highlights",
    "graphical_abstract_required",
    "required_sections",
    "required_declarations",
    "reference_style",
    "citation_type",
    "spelling",
    "peer_review_type",
    "article_types_accepted",
    "ai_use_policy_text",
    "aims_and_scope_text",
)


class ProfileIn(BaseModel):
    """A profile as entered or edited by the user."""

    profile: dict[str, Any]
    visibility: Literal["private", "shared"] = "private"
    change_note: str | None = None


def _validate(data: dict[str, Any]) -> JournalProfile:
    try:
        return JournalProfile.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise api_error(422, "profile.invalid", detail=f"{'.'.join(map(str, first['loc']))}: {first['msg']}") from exc


def _dump(value: Any) -> Any:
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else value


def _is_empty(value: Any) -> bool:
    return value in (None, "", [], {}) or (isinstance(value, dict) and all(_is_empty(v) for v in value.values()))


def _with_manual_provenance(profile: JournalProfile, previous: JournalProfile | None) -> JournalProfile:
    """Record manual provenance for requirement values the user filled in or changed.

    Provenance is kept per value ('abstract.max_words'), so an auto-extracted value the user did not touch
    keeps its source sentence, URL and confidence.
    """
    now = utcnow()
    prov = dict(profile.field_provenance)
    manual = Provenance(method="manual", confirmed_by_user=True, confidence="High", retrieved_at=now)
    for field in REQUIREMENT_FIELDS:
        new = _dump(getattr(profile, field))
        old = _dump(getattr(previous, field)) if previous else None
        if isinstance(new, dict):
            if _is_empty(new):
                for key in [k for k in prov if k == field or k.startswith(field + ".")]:
                    prov.pop(key)
                continue
            for sub, value in new.items():
                key = f"{field}.{sub}"
                old_sub = old.get(sub) if isinstance(old, dict) else None
                has_prov = key in prov or field in prov
                if _is_empty(value):
                    prov.pop(key, None)
                elif (previous is None and not has_prov) or (previous is not None and (old_sub != value or not has_prov)):
                    prov[key] = manual
            continue
        if _is_empty(new):
            prov.pop(field, None)
            continue
        has_prov = field in prov
        if (previous is None and not has_prov) or (previous is not None and (old != new or not has_prov)):
            prov[field] = manual
    return profile.model_copy(update={"field_provenance": prov})


def _visible(db: Session, user: User, profile_id: str) -> JournalProfileRecord:
    rec = db.get(JournalProfileRecord, profile_id)
    if rec is None or rec.deleted_at is not None or (rec.owner_id != user.id and rec.visibility != "shared"):
        raise api_error(404, "profile.not_found")
    return rec


def _summary(rec: JournalProfileRecord, user: User) -> dict[str, Any]:
    stale = rec.last_verified_date is not None and (date.today() - rec.last_verified_date).days > STALE_DAYS
    return {
        "id": rec.id,
        "journal_name": rec.journal_name,
        "publisher": rec.publisher,
        "issn_print": rec.issn_print,
        "issn_online": rec.issn_online,
        "visibility": rec.visibility,
        "connector_status": rec.connector_status,
        "last_fetched_at": rec.last_fetched_at.isoformat() if rec.last_fetched_at else None,
        "last_verified_date": rec.last_verified_date.isoformat() if rec.last_verified_date else None,
        "stale": stale,
        "mine": rec.owner_id == user.id,
        "current_version_id": rec.current_version_id,
        "updated_at": rec.updated_at.isoformat(),
    }


def _new_version(
    db: Session, rec: JournalProfileRecord, profile: JournalProfile, user: User, note: str | None
) -> JournalProfileVersion:
    last = max((v.version_no for v in rec.versions), default=0)
    ver = JournalProfileVersion(
        profile_id=rec.id, version_no=last + 1, data=profile.model_dump(mode="json"), created_by=user.id, change_note=note
    )
    db.add(ver)
    db.flush()
    rec.current_version_id = ver.id
    rec.journal_name, rec.publisher = profile.journal_name, profile.publisher
    rec.issn_print, rec.issn_online = profile.issn_print, profile.issn_online
    rec.last_verified_date = profile.last_verified_date
    rec.updated_at = utcnow()
    return ver


@router.get("")
def list_profiles(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """The user's own profiles and the shared library."""
    recs = db.scalars(
        select(JournalProfileRecord)
        .where(
            JournalProfileRecord.deleted_at.is_(None),
            or_(JournalProfileRecord.owner_id == user.id, JournalProfileRecord.visibility == "shared"),
        )
        .order_by(JournalProfileRecord.journal_name)
    )
    return [_summary(r, user) for r in recs]


@router.get("/schema")
def profile_schema() -> dict[str, Any]:
    """JSON schema of the profile, for the form."""
    return JournalProfile.model_json_schema()


@router.post("")
def create_profile(body: ProfileIn, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Create a profile by manual entry."""
    if body.visibility == "shared" and user.role != "master_admin":
        raise api_error(403, "profile.shared_admin_only")
    profile = _with_manual_provenance(_validate(body.profile), None)
    rec = JournalProfileRecord(owner_id=user.id, visibility=body.visibility, journal_name=profile.journal_name)
    db.add(rec)
    db.flush()
    _new_version(db, rec, profile, user, body.change_note or "Created")
    db.commit()
    return get_profile(rec.id, db, user)


@router.get("/{profile_id}")
def get_profile(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Current profile data and its version history."""
    rec = _visible(db, user, profile_id)
    current = db.get(JournalProfileVersion, rec.current_version_id) if rec.current_version_id else None
    return {
        **_summary(rec, user),
        "profile": current.data if current else None,
        "versions": [
            {"id": v.id, "version_no": v.version_no, "created_at": v.created_at.isoformat(), "change_note": v.change_note}
            for v in sorted(rec.versions, key=lambda v: -v.version_no)
        ],
    }


@router.get("/{profile_id}/versions/{version_id}")
def get_version(
    profile_id: str, version_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """One stored version (the exact profile a past run used)."""
    rec = _visible(db, user, profile_id)
    ver = db.get(JournalProfileVersion, version_id)
    if ver is None or ver.profile_id != rec.id:
        raise api_error(404, "profile.not_found")
    return {
        "id": ver.id,
        "version_no": ver.version_no,
        "created_at": ver.created_at.isoformat(),
        "change_note": ver.change_note,
        "profile": ver.data,
    }


@router.put("/{profile_id}")
def update_profile(
    profile_id: str, body: ProfileIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Save changes as a new version. Earlier runs keep pointing to the version they used."""
    rec = _visible(db, user, profile_id)
    if rec.owner_id != user.id and user.role != "master_admin":
        raise api_error(403, "profile.not_owner")
    if body.visibility == "shared" and user.role != "master_admin":
        raise api_error(403, "profile.shared_admin_only")
    current = db.get(JournalProfileVersion, rec.current_version_id) if rec.current_version_id else None
    previous = JournalProfile.model_validate(current.data) if current else None
    profile = _with_manual_provenance(_validate(body.profile), previous)
    rec.visibility = body.visibility
    _new_version(db, rec, profile, user, body.change_note or "Edited")
    db.commit()
    return get_profile(rec.id, db, user)


@router.delete("/{profile_id}")
def delete_profile(profile_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Remove a profile from lists. Stored versions stay, so past reports remain reproducible."""
    rec = _visible(db, user, profile_id)
    if rec.owner_id != user.id and user.role != "master_admin":
        raise api_error(403, "profile.not_owner")
    rec.deleted_at = utcnow()
    db.commit()
    return {"id": rec.id, "deleted": True}
