"""The user's earlier papers, used only for A14 "Overlap with your uploaded papers".

Only the sentences are kept (encrypted), not the file. They stay until the user deletes them.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.api.manuscripts import _read_upload
from app.core.security import UploadRejected, validate_upload
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.orm import PriorPaper, User
from app.parsing.parse import parse_manuscript
from app.parsing.text_utils import count_words, split_sentences

router = APIRouter(prefix="/api/prior-papers", tags=["prior papers"])


def _summary(p: PriorPaper) -> dict[str, Any]:
    return {"id": p.id, "label": p.label, "word_count": p.word_count, "uploaded_at": p.uploaded_at.isoformat()}


@router.get("")
def list_prior_papers(db: Session = Depends(get_db), user: User = Depends(current_user)) -> list[dict[str, Any]]:
    """The user's uploaded earlier papers."""
    return [
        _summary(p)
        for p in db.scalars(select(PriorPaper).where(PriorPaper.owner_id == user.id).order_by(PriorPaper.uploaded_at.desc()))
    ]


@router.post("")
async def upload_prior_paper(
    file: UploadFile = File(...),
    label: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
) -> dict[str, Any]:
    """Upload one earlier paper (.docx or .pdf). Its reference list is left out of the comparison."""
    data = await _read_upload(file)
    try:
        validate_upload(file.filename or "", data)
    except UploadRejected as exc:
        raise api_error(415, exc.message_key, **exc.params) from exc
    try:
        ms = parse_manuscript(data, load_config())
    except UploadRejected as exc:
        raise api_error(422, exc.message_key, **exc.params) from exc
    except Exception as exc:
        raise api_error(422, "upload.parse_failed") from exc
    skip = ms.excluded_pars(("references",))
    sentences = [
        p.text[s:e].strip()
        for p in ms.paragraphs
        if p.index not in skip and p.part == "body"
        for s, e in split_sentences(p.text)
        if p.text[s:e].strip()
    ]
    paper = PriorPaper(
        owner_id=user.id,
        label=(label or file.filename or "paper").strip()[:200],
        sentences=sentences,
        word_count=sum(count_words(s) for s in sentences),
    )
    db.add(paper)
    db.commit()
    return _summary(paper)


@router.delete("/{paper_id}")
def delete_prior_paper(paper_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)) -> dict[str, Any]:
    """Delete an earlier paper immediately."""
    p = db.get(PriorPaper, paper_id)
    if p is None or p.owner_id != user.id:
        raise api_error(404, "prior_paper.not_found")
    db.delete(p)
    db.commit()
    return {"id": paper_id, "deleted": True}
