"""Phase 7: batch review for supervisors. Several manuscripts reviewed against the same journals, compared side by side.

The comparison uses the same scores, compliance results and "Fix before submitting" rule as each manuscript's own
report. It ranks readiness for submission (a heuristic), never quality or the chance of acceptance.
"""

from __future__ import annotations

import io
from collections import Counter, defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.compliance import compliance_counts
from app.core.i18n import has_key, t
from app.models.issue import Certainty, IssueStatus, Severity
from app.models.orm import (
    IssueRecord,
    JournalProfileVersion,
    ManuscriptRecord,
    ModuleProgress,
    ReviewBatch,
    ReviewRun,
    RunTarget,
)
from app.parsing.formats import file_type
from app.reports.builder import _params
from app.workers.pipeline import record_to_issue

SEVERITIES = [s.value for s in (Severity.CRITICAL, Severity.MAJOR, Severity.MINOR, Severity.SUGGESTION)]
FINISHED = ("done", "failed")


def batch_runs(db: Session, batch: ReviewBatch) -> list[ReviewRun]:
    return list(db.scalars(select(ReviewRun).where(ReviewRun.batch_id == batch.id).order_by(ReviewRun.batch_position)))


def _progress(db: Session, run: ReviewRun) -> int:
    """Per cent of modules finished (for the progress column)."""
    rows = list(db.scalars(select(ModuleProgress).where(ModuleProgress.run_id == run.id)))
    counted = [p for p in rows if p.status != "not_available"]
    if run.status in FINISHED or not counted:
        return 100 if run.status in FINISHED else 0
    done = sum(1 for p in counted if p.status in ("done", "failed", "skipped"))
    return round(100 * done / len(counted))


def _group_label(rule_code: str, title: str, lang: str) -> str:
    """The issue title, plus the declaration or section the rule code names (A04.declaration_missing.funding)."""
    parts = rule_code.split(".")
    if len(parts) >= 3 and has_key(f"sections.{parts[-1]}", lang):
        return f"{title}: {t(f'sections.{parts[-1]}', lang)}"
    return title


def build_batch_summary(db: Session, batch: ReviewBatch, lang: str | None = None) -> dict[str, Any]:
    """Progress, one comparison table per journal, and the issues most manuscripts share."""
    lang = lang or batch.report_language
    runs = batch_runs(db, batch)
    journals: list[dict[str, Any]] = []
    rows_by_pos: dict[int, list[dict[str, Any]]] = defaultdict(list)
    common_by_pos: dict[int, dict[str, dict[str, Any]]] = defaultdict(dict)
    manuscripts: list[dict[str, Any]] = []
    for run in runs:
        ms = db.get(ManuscriptRecord, run.manuscript_id)
        label = run.batch_label or (ms.filename if ms and not ms.deleted_at else None) or t("batch.untitled", lang)
        manuscripts.append(
            {
                "run_id": run.id,
                "manuscript_id": run.manuscript_id,
                "label": label,
                "filename": ms.filename if ms and not ms.deleted_at else None,
                "file_type": file_type(ms.filename) if ms else "docx",
                "word_count": ms.word_count if ms else None,
                "language": run.manuscript_language,
                "article_type": run.article_type,
                "article_type_label": t(f"article_types.{run.article_type}", lang),
                "status": run.status,
                "status_label": t(f"batch.status.{run.status}", lang),
                "progress": _progress(db, run),
                "error": t(run.error_key, lang) if run.error_key else None,
                "deleted": bool(ms and ms.deleted_at),
            }
        )
        targets = list(db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)))
        for tg in targets:
            if tg.position >= len(journals):
                ver = db.get(JournalProfileVersion, tg.profile_version_id)
                data = ver.data if ver else {}
                journals.append(
                    {
                        "position": tg.position,
                        "journal_name": data.get("journal_name"),
                        "profile_id": ver.profile_id if ver else None,
                    }
                )
            records = list(db.scalars(select(IssueRecord).where(IssueRecord.target_id == tg.id)))
            issues = [record_to_issue(r) for r in records]
            open_issues = [i for i in issues if i.status == IssueStatus.OPEN and i.certainty != Certainty.UNVERIFIED]
            sev = Counter(i.severity.value for i in open_issues)
            fix_first = sum(1 for i in open_issues if i.severity == Severity.CRITICAL)
            scores = tg.category_scores or {}
            rows_by_pos[tg.position].append(
                {
                    "run_id": run.id,
                    "target_id": tg.id,
                    "label": label,
                    "status": run.status,
                    "overall_score": tg.overall_score,
                    "categories": {
                        c["category"]: c.get("score") for c in scores.get("categories", []) if c.get("status") == "scored"
                    },
                    "fix_before_submitting": fix_first if run.status == "done" else None,
                    "severity_counts": {s: sev.get(s, 0) for s in SEVERITIES} if run.status == "done" else None,
                    "compliance": compliance_counts(tg.compliance or []) if tg.compliance else None,
                }
            )
            if run.status != "done":
                continue
            seen: dict[str, int] = Counter(i.rule_code for i in open_issues)
            for i in open_issues:
                group = common_by_pos[tg.position].get(i.rule_code)
                if group is None:
                    title = t(f"issues.{i.message_key}.title", lang, **_params(i, lang))
                    group = {
                        "rule_code": i.rule_code,
                        "module": i.module,
                        "module_name": t(f"modules.{i.module}", lang),
                        "label": _group_label(i.rule_code, title, lang),
                        "severity": i.severity.value,
                        "severity_label": t(f"severity.{i.severity.value}", lang),
                        "evidence_type": i.evidence_type.value,
                        "manuscripts": set(),
                        "occurrences": 0,
                    }
                    common_by_pos[tg.position][i.rule_code] = group
                group["manuscripts"].add(run.id)
            for code, n in seen.items():
                common_by_pos[tg.position][code]["occurrences"] += n

    finished = sum(1 for m in manuscripts if m["status"] in FINISHED)
    by_journal = []
    for j in journals:
        pos = j["position"]
        rows = rows_by_pos[pos]
        rows.sort(key=lambda r: (r["overall_score"] is None, -(r["overall_score"] or 0)))
        # Only issues found in at least two manuscripts: the list is for a group session, as its heading says.
        common = sorted(
            (g for g in common_by_pos[pos].values() if len(g["manuscripts"]) >= 2),
            key=lambda g: (-len(g["manuscripts"]), SEVERITIES.index(g["severity"]), g["rule_code"]),
        )
        reviewed = sum(1 for r in rows if r["status"] == "done")
        by_journal.append(
            {
                **j,
                "rows": rows,
                "reviewed": reviewed,
                "common_issues": [
                    {**{k: v for k, v in g.items() if k != "manuscripts"}, "manuscript_count": len(g["manuscripts"])}
                    for g in common
                ],
            }
        )
    categories = sorted({c for j in by_journal for r in j["rows"] for c in r["categories"]})
    return {
        "id": batch.id,
        "name": batch.name or t("batch.untitled", lang),
        "report_language": lang,
        "created_at": batch.created_at.isoformat(),
        "total": len(manuscripts),
        "finished": finished,
        "status": "done" if manuscripts and finished == len(manuscripts) else "running",
        "manuscripts": manuscripts,
        "journals": by_journal,
        "category_labels": {c: t(f"categories.{c}", lang) for c in categories},
        "severity_labels": {s: t(f"severity.{s}", lang) for s in SEVERITIES},
        "notices": [t("batch.notice_ranking", lang), t("report.notice_similarity", lang)],
    }


def batch_xlsx(summary: dict[str, Any], lang: str) -> bytes:
    """The comparison as an Excel workbook: one sheet per journal, plus the shared issues. Metadata and scores only:
    no quotes or text from the manuscripts."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    bold = Font(bold=True)
    categories = list(summary["category_labels"])
    for idx, j in enumerate(summary["journals"], start=1):
        ws = wb.create_sheet(_sheet_name(f"{idx} {j['journal_name'] or ''}"))
        ws.append([summary["name"], j["journal_name"] or ""])
        ws.append([summary["notices"][0]])
        ws.append([])
        header = [
            t("batch.col.manuscript", lang),
            t("batch.col.status", lang),
            t("batch.col.overall", lang),
            t("batch.col.fix_first", lang),
            *[summary["severity_labels"][s] for s in SEVERITIES],
            t("batch.col.compliance_fail", lang),
            t("batch.col.compliance_check", lang),
            *[summary["category_labels"][c] for c in categories],
        ]
        ws.append(header)
        for cell in ws[ws.max_row]:
            cell.font = bold
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        status_labels = {m["run_id"]: m["status_label"] for m in summary["manuscripts"]}
        for r in j["rows"]:
            sev = r["severity_counts"] or {}
            comp = r["compliance"] or {}
            ws.append(
                [
                    r["label"],
                    status_labels.get(r["run_id"], r["status"]),
                    r["overall_score"],
                    r["fix_before_submitting"],
                    *[sev.get(s) for s in SEVERITIES],
                    comp.get("fail"),
                    comp.get("check"),
                    *[r["categories"].get(c) for c in categories],
                ]
            )
        ws.column_dimensions["A"].width = 34
        for col in range(2, len(header) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 14
        ws.freeze_panes = "B5"

        cs = wb.create_sheet(_sheet_name(f"{idx} {t('batch.common_sheet', lang)}"))
        cs.append([j["journal_name"] or "", t("batch.common_title", lang)])
        cs.append([])
        cs.append(
            [
                t("batch.col.issue", lang),
                t("batch.col.module", lang),
                t("batch.col.severity", lang),
                t("batch.col.manuscripts_with", lang),
                t("batch.col.occurrences", lang),
                t("batch.col.rule_code", lang),
            ]
        )
        for cell in cs[cs.max_row]:
            cell.font = bold
        for g in j["common_issues"]:
            cs.append(
                [g["label"], g["module_name"], g["severity_label"], g["manuscript_count"], g["occurrences"], g["rule_code"]]
            )
        cs.column_dimensions["A"].width = 60
        cs.column_dimensions["B"].width = 28
        for col in "CDEF":
            cs.column_dimensions[col].width = 16
    if not wb.sheetnames:
        wb.create_sheet("-")
    # The workbook holds no formulas. A label typed as "=..." must stay text, never become a formula Excel runs.
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _sheet_name(text: str) -> str:
    """Excel sheet names: at most 31 characters, none of []:*?/\\."""
    cleaned = "".join(ch for ch in text if ch not in "[]:*?/\\").strip()
    return (cleaned or "Sheet")[:31]
