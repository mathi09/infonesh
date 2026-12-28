"""Exports (Section 8): the manuscript with Word comments (or, for a PDF upload, PDF notes), the report as .docx
and .pdf, and the pre-submission checklist ticks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.api.runs import _owned_run, _target
from app.core import storage
from app.core.i18n import available_locales, t
from app.core.yaml_config import load_config
from app.models.db import get_db
from app.models.issue import Certainty, Issue
from app.models.orm import IssueRecord, ManuscriptRecord, ReviewRun, RunTarget, User
from app.parsing.formats import file_type
from app.reports.annotated_docx import CommentSpec, annotate_docx
from app.reports.builder import SEVERITY_RANK, build_report, render_issue
from app.reports.comparison import build_comparison
from app.reports.export_document import build_export_document
from app.reports.pdf_tools import PdfNote, annotate_pdf
from app.reports.render_docx import render_docx
from app.reports.render_pdf import render_pdf
from app.workers.pipeline import record_to_issue

router = APIRouter(prefix="/api/runs", tags=["exports"])

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class ChecklistIn(BaseModel):
    target_id: str
    item: str
    done: bool = False
    note: str = Field(default="", max_length=1000)


def _finished(db: Session, user: User, run_id: str, lang: str | None) -> tuple[ReviewRun, str]:
    run = _owned_run(db, user, run_id)
    if run.status != "done":
        raise api_error(409, "run.not_finished")
    if lang and lang not in available_locales():
        raise api_error(422, "run.unknown_language", value=lang)
    return run, lang or run.report_language


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")[:40] or "journal"


def _download(data: bytes, media: str, name: str) -> Response:
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _report_parts(db: Session, run: ReviewRun, target: RunTarget, lang: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    report = build_report(db, run, target, lang)
    count = len(list(db.scalars(select(RunTarget.id).where(RunTarget.run_id == run.id))))
    comparison = build_comparison(db, run, lang) if count > 1 else None
    return report, comparison


@router.get("/{run_id}/report.docx")
def report_docx(
    run_id: str, target_id: str | None = None, lang: str | None = None,
    db: Session = Depends(get_db), user: User = Depends(current_user),
) -> Response:  # fmt: skip
    """The Readiness Report for one journal as a Word file (with the comparison first when there are several)."""
    run, lang = _finished(db, user, run_id, lang)
    target = _target(db, run, target_id)
    report, comparison = _report_parts(db, run, target, lang)
    doc = build_export_document(report, comparison, lang, load_config())
    name = f"readiness-report-{_slug(report['journal']['journal_name'])}-{run.id[:8]}.docx"
    return _download(render_docx(doc), DOCX, name)


@router.get("/{run_id}/report.pdf")
def report_pdf(
    run_id: str, target_id: str | None = None, lang: str | None = None,
    db: Session = Depends(get_db), user: User = Depends(current_user),
) -> Response:  # fmt: skip
    """The Readiness Report for one journal as a PDF file."""
    run, lang = _finished(db, user, run_id, lang)
    target = _target(db, run, target_id)
    report, comparison = _report_parts(db, run, target, lang)
    config = load_config()
    doc = build_export_document(report, comparison, lang, config)
    name = f"readiness-report-{_slug(report['journal']['journal_name'])}-{run.id[:8]}.pdf"
    return _download(render_pdf(doc, (config.get("exports") or {}).get("pdf") or {}), "application/pdf", name)


def comment_text(item: dict[str, Any], lang: str, journals: str | None, max_chars: int) -> str:
    """The text of one Word comment, in the report language (blank lines separate comment paragraphs)."""
    head = f"[{item['severity_label']} · {item['evidence_label']} · {item['module_name']}] {item['title']}"
    parts = [head]
    if item.get("certainty") == Certainty.UNVERIFIED.value:
        parts.append(t("export.comment_unverified", lang))
    if item.get("problem"):
        parts.append(item["problem"])
    if item.get("why_it_matters"):
        parts.append(f"{t('export.why', lang)}: {item['why_it_matters']}")
    if item.get("suggested_fix"):
        parts.append(f"{t('export.fix', lang)}: {item['suggested_fix']}")
    if item.get("suggested_rewrite"):
        parts.append(f"{item.get('suggested_rewrite_label') or t('export.rewrite', lang)}: {item['suggested_rewrite']}")
    if journals:
        parts.append(t("export.comment_journal", lang, journal=journals))
    text = "\n\n".join(parts)
    if len(text) > max_chars:
        text = text[: max_chars - 1].rsplit(" ", 1)[0] + " ... " + t("export.comment_shortened", lang)
    return text


@dataclass
class _Comments:
    """The open issues of one journal's report as comment texts, in document order."""

    located: list[tuple[Issue, str]]
    general: list[str]
    journal: str
    author: str
    initials: str


def _comments(
    db: Session, user: User, run_id: str, target_id: str | None, lang: str | None, kind: str
) -> tuple[ReviewRun, str, ManuscriptRecord, _Comments]:
    """Checks shared by the Word and PDF copies, then the comments for one journal's open issues."""
    run, lang = _finished(db, user, run_id, lang)
    target = _target(db, run, target_id)
    ms_rec = db.get(ManuscriptRecord, run.manuscript_id)
    if ms_rec is None or run.content_purged or ms_rec.deleted_at is not None or not ms_rec.storage_key:
        raise api_error(410, "export.manuscript_deleted")
    if file_type(ms_rec.filename) != kind:
        raise api_error(409, f"export.{kind}_only")
    cfg = (load_config().get("exports") or {}).get("annotated_docx") or {}
    statuses = set(cfg.get("statuses") or ["Open"])
    include_unverified = bool(cfg.get("include_unverified", True))
    max_chars = int(cfg.get("max_comment_characters", 1500))
    records = db.scalars(select(IssueRecord).where(IssueRecord.target_id == target.id))
    issues = sorted(
        (record_to_issue(r) for r in records),
        key=lambda i: (
            i.location.paragraph_index if i.location.paragraph_index is not None else -1,
            SEVERITY_RANK[i.severity],
        ),
    )
    out = _Comments([], [], build_report(db, run, target, lang)["journal"]["journal_name"],
                    str(cfg.get("author") or "Readiness Checker"), str(cfg.get("initials") or "RC"))  # fmt: skip
    for issue in issues:
        if issue.status.value not in statuses:
            continue
        if issue.certainty == Certainty.UNVERIFIED and not include_unverified:
            continue
        text = comment_text(render_issue(issue, lang), lang, None, max_chars)
        if issue.certainty == Certainty.UNVERIFIED or issue.location.paragraph_index is None:
            out.general.append(text)
        else:
            out.located.append((issue, text))
    return run, lang, ms_rec, out


@router.get("/{run_id}/annotated.docx")
def annotated_docx(
    run_id: str, target_id: str | None = None, lang: str | None = None,
    db: Session = Depends(get_db), user: User = Depends(current_user),
) -> Response:  # fmt: skip
    """The author's manuscript with a Word comment at each open issue of one journal's report."""
    run, lang, ms_rec, c = _comments(db, user, run_id, target_id, lang, "docx")
    specs = [
        CommentSpec(i.location.paragraph_index, i.location.char_start, i.location.char_end, text) for i, text in c.located
    ]
    data, counts = annotate_docx(
        storage.load_decrypted(ms_rec.storage_key or ""),
        specs,
        c.general,
        author=c.author,
        initials=c.initials,
        general_title=t("export.general_comment_title", lang, journal=c.journal),
    )
    name = f"manuscript-with-comments-{_slug(c.journal)}-{run.id[:8]}.docx"
    response = _download(data, DOCX, name)
    response.headers["X-Comments-Anchored"] = str(counts["anchored"])
    response.headers["X-Comments-General"] = str(counts["general"])
    return response


@router.get("/{run_id}/annotated.pdf")
def annotated_pdf(
    run_id: str, target_id: str | None = None, lang: str | None = None,
    db: Session = Depends(get_db), user: User = Depends(current_user),
) -> Response:  # fmt: skip
    """The author's PDF with a highlight and note at each open issue of one journal's report."""
    run, lang, ms_rec, c = _comments(db, user, run_id, target_id, lang, "pdf")
    notes = [PdfNote(i.location.page, i.location.quote, text) for i, text in c.located]
    data, counts = annotate_pdf(
        storage.load_decrypted(ms_rec.storage_key or ""),
        notes,
        c.general,
        author=c.author,
        general_title=t("export.general_comment_title", lang, journal=c.journal),
    )
    name = f"manuscript-with-notes-{_slug(c.journal)}-{run.id[:8]}.pdf"
    response = _download(data, "application/pdf", name)
    response.headers["X-Comments-Anchored"] = str(counts["anchored"])
    response.headers["X-Comments-Page-Notes"] = str(counts["page_notes"])
    response.headers["X-Comments-General"] = str(counts["general"])
    return response


@router.patch("/{run_id}/checklist")
def set_checklist(
    run_id: str, body: ChecklistIn, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> dict[str, Any]:
    """Tick a checklist item or add a note to it."""
    run = _owned_run(db, user, run_id)
    target = _target(db, run, body.target_id)
    items = (load_config().get("checklist") or {}).get("items") or []
    if body.item not in items:
        raise api_error(422, "checklist.unknown_item", value=body.item)
    state = dict(target.checklist_state or {})
    state[body.item] = {"done": body.done, "note": body.note.strip()}
    target.checklist_state = state
    db.commit()
    return {"target_id": target.id, "item": body.item, **state[body.item]}
