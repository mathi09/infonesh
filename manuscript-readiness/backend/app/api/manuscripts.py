"""Manuscript upload, listing, structure corrections, cleaned copy and Delete now."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.core import ratelimit, storage
from app.core.config import get_settings
from app.core.security import UploadRejected, validate_upload
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.manuscript import Manuscript
from app.models.orm import ManuscriptParse, ManuscriptRecord, User, utcnow
from app.parsing.formats import file_type, sniff_format
from app.parsing.parse import PARSER_VERSION, parse_manuscript
from app.parsing.structure import relabel_kinds
from app.reports.cleaned_docx import clean_docx
from app.reports.pdf_tools import clean_pdf
from app.workers.pipeline import structure_summary
from app.workers.retention import purge_manuscript

router = APIRouter(prefix="/api/manuscripts", tags=["manuscripts"])


def _owned(db: Session, user: User, manuscript_id: str) -> ManuscriptRecord:
    rec = db.get(ManuscriptRecord, manuscript_id)
    if rec is None or rec.owner_id != user.id:
        raise api_error(404, "manuscript.not_found")
    return rec


def _summary(rec: ManuscriptRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "filename": rec.filename,
        "version_group_id": rec.version_group_id,
        "version_no": rec.version_no,
        "word_count": rec.word_count,
        "language": rec.language,
        "uploaded_at": rec.uploaded_at.isoformat(),
        "expires_at": rec.expires_at.isoformat(),
        "deleted": rec.deleted_at is not None,
        "file_type": file_type(rec.filename),
    }


async def _read_upload(file: UploadFile) -> bytes:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise api_error(413, "upload.too_large", max_mb=get_settings().max_upload_mb)
    return data


@router.post("")
async def upload_manuscript(
    file: UploadFile = File(...),
    version_of: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    """Validate, encrypt, store and parse a .docx or .pdf manuscript."""
    ratelimit.enforce("upload", user.id, get_settings().rate_limit_upload)
    data = await _read_upload(file)
    try:
        validate_upload(file.filename or "", data)
    except UploadRejected as exc:
        raise api_error(415, exc.message_key, **exc.params) from exc
    group, version_no = None, 1
    if version_of:
        prev = _owned(db, user, version_of)
        group = prev.version_group_id
        version_no = (
            db.scalar(select(func.max(ManuscriptRecord.version_no)).where(ManuscriptRecord.version_group_id == group)) or 0
        ) + 1
    rec = ManuscriptRecord(
        owner_id=user.id,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        filename=file.filename or "manuscript.docx",
        version_no=version_no,
        expires_at=utcnow() + timedelta(days=get_settings().retention_days),
    )
    rec.version_group_id = group or rec.sha256[:32]
    db.add(rec)
    db.flush()
    if not group:
        rec.version_group_id = rec.id
    try:
        ms = parse_manuscript(data, load_config(), manuscript_id=rec.id)
    except UploadRejected as exc:
        db.rollback()
        raise api_error(422, exc.message_key, **exc.params) from exc
    except Exception as exc:
        db.rollback()
        raise api_error(422, "upload.parse_failed") from exc
    rec.storage_key = storage.save_encrypted(user.id, data)
    rec.word_count = ms.word_counts.get("total_all", 0)
    rec.language = ms.language
    db.add(ManuscriptParse(manuscript_id=rec.id, parser_version=PARSER_VERSION, data=ms.model_dump(mode="json")))
    db.commit()
    return {**_summary(rec), "structure": structure_summary(ms)}


@router.get("")
def list_manuscripts(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """The user's own manuscripts, newest first."""
    recs = db.scalars(
        select(ManuscriptRecord).where(ManuscriptRecord.owner_id == user.id).order_by(ManuscriptRecord.uploaded_at.desc())
    )
    return [_summary(r) for r in recs]


@router.get("/{manuscript_id}")
def get_manuscript(manuscript_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Summary, detected structure and heading candidates for correction."""
    rec = _owned(db, user, manuscript_id)
    parse = db.get(ManuscriptParse, rec.id)
    if parse is None:
        return {**_summary(rec), "structure": None, "headings": []}
    ms = Manuscript.model_validate(parse.data)
    heading_pars = sorted(
        {s.heading_par for s in ms.sections if s.heading_par is not None}
        | {p.index for p in ms.paragraphs if p.heading_level is not None and p.heading_level >= 1}
    )
    kinds = {s.heading_par: s.kind for s in ms.sections if s.heading_par is not None}
    return {
        **_summary(rec),
        "structure": structure_summary(ms),
        "headings": [{"par_index": i, "text": ms.paragraphs[i].text[:150], "kind": kinds.get(i)} for i in heading_pars],
    }


class SectionOverride(BaseModel):
    par_index: int
    kind: str


@router.put("/{manuscript_id}/sections")
def relabel_sections(
    manuscript_id: str, overrides: list[SectionOverride], db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Correct the detected structure ('none' removes a heading). The manuscript is re-parsed."""
    rec = _owned(db, user, manuscript_id)
    if rec.deleted_at is not None or rec.storage_key is None:
        raise api_error(410, "manuscript.deleted")
    config = load_config()
    allowed = set(relabel_kinds(config))
    for o in overrides:
        if o.kind not in allowed:
            raise api_error(422, "manuscript.unknown_section_kind", kind=o.kind)
    data = storage.load_decrypted(rec.storage_key)
    merged = {int(o["par_index"]): o for o in (rec.section_overrides or [])}
    merged.update({o.par_index: o.model_dump() for o in overrides})
    rec.section_overrides = list(merged.values())
    ms = parse_manuscript(data, config, overrides=rec.section_overrides, manuscript_id=rec.id)
    parse = db.get(ManuscriptParse, rec.id)
    if parse is not None:
        parse.data = ms.model_dump(mode="json")
    db.commit()
    return get_manuscript(manuscript_id, db, user)


@router.get("/{manuscript_id}/cleaned")
def cleaned_copy(manuscript_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> Response:
    """A copy with identifying metadata removed (A13)."""
    rec = _owned(db, user, manuscript_id)
    if rec.storage_key is None:
        raise api_error(410, "manuscript.deleted")
    raw = storage.load_decrypted(rec.storage_key)
    fmt = sniff_format(raw)
    if fmt == "latex":
        raise api_error(409, "manuscript.cleaned_latex_not_available")
    stem = rec.filename.rsplit(".", 1)[0] or "manuscript"
    if fmt == "pdf":
        data, name, media = clean_pdf(raw), stem + "-cleaned.pdf", "application/pdf"
    else:
        data, name = clean_docx(raw), stem + "-cleaned.docx"
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(content=data, headers={"Content-Disposition": f'attachment; filename="{name}"'}, media_type=media)


@router.delete("/{manuscript_id}")
def delete_now(manuscript_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Delete now: removes the file and all manuscript-derived text immediately."""
    rec = _owned(db, user, manuscript_id)
    purge_manuscript(db, rec)
    return {"id": rec.id, "deleted": True}
