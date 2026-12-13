"""Builds the Readiness Report (JSON) for one run and one journal, in the chosen report language."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.i18n import has_key, t
from app.core.yaml_config import load_config
from app.models.issue import Certainty, Issue, IssueStatus, Severity
from app.models.manuscript import Manuscript
from app.models.orm import (
    IssueRecord,
    JournalProfileVersion,
    ManuscriptParse,
    ManuscriptRecord,
    ModuleProgress,
    ReviewRun,
    RunTarget,
)
from app.models.profile import JournalProfile
from app.parsing.formats import file_type
from app.reports.ai_section import ai_section, criterion_label
from app.reports.checklist import detect_checklist, render_checklist
from app.reports.references import reference_section
from app.workers.pipeline import record_to_issue

PARAM_NAMESPACES = {
    "section": "sections",
    "first_section": "sections",
    "missing_in": "sections",
    "kind": "kinds",
    "field": "metadata_fields",
    "list": "languages",
    "found": "citation_styles",
    "expected": "citation_styles_expected",
}
SEVERITY_RANK = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.MINOR: 2, Severity.SUGGESTION: 3}
NOT_AVAILABLE: list[tuple[str, int]] = []
STALE_DAYS = 365
STANDARD_INDEXES = [("scopus", "Scopus"), ("wos", "Web of Science"), ("sjr", "SCImago (SJR)"), ("doaj", "DOAJ")]


def _code_list_label(value: Any, lang: str) -> str | None:
    """Section and declaration codes (data_availability, ...) as names in the report language; None otherwise."""
    if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
        return None
    if not any(has_key(f"sections.{v}", lang) for v in value):
        return None
    return ", ".join(t(f"sections.{v}", lang) if has_key(f"sections.{v}", lang) else v for v in value)


def render_indexing(profile: JournalProfile, lang: str) -> dict[str, Any]:
    """Indexing checks and legitimacy warnings with source and date, in the report language.

    A profile that was never connected shows "Not checked" for every index: nothing is guessed.
    """
    stored = ((profile.connector or {}).get("indexing")) or {}
    checks = stored.get("checks") or [
        {"index": key, "label": label, "status": "not_checked", "reason": "not_connected"} for key, label in STANDARD_INDEXES
    ]
    out_checks = []
    for c in checks:
        reason = c.get("reason")
        out_checks.append(
            {
                **c,
                "status_label": t(f"indexing.status.{c.get('status', 'not_checked')}", lang),
                "reason_label": t(f"indexing.reason.{reason}", lang)
                if reason and has_key(f"indexing.reason.{reason}", lang)
                else reason,
            }
        )
    warnings = []
    for w in stored.get("warnings") or []:
        params = dict(w.get("params") or {})
        if isinstance(params.get("details"), dict):
            params["details"] = "; ".join(f"{k}: {v}" for k, v in params["details"].items() if v)
        warnings.append({**w, "message": t(w["key"], lang, **{k: ("" if v is None else v) for k, v in params.items()})})
    return {"checks": out_checks, "warnings": warnings}


def _params(issue: Issue, lang: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in issue.params.items():
        ns = PARAM_NAMESPACES.get(k)
        if v is None:
            out[k] = t("report.not_provided", lang)
        elif isinstance(v, dict) and ("en" in v or "ms" in v):
            # Bilingual labels from the YAML config (AI rubric criteria): the report language, else English.
            out[k] = v.get(lang) or v.get("en") or ""
        elif k == "differences" and isinstance(v, list):
            out[k] = "; ".join(
                t("refcheck.difference", lang, field=t(f"refcheck.field.{d.get('field')}", lang),
                  reference=d.get("reference") or "-", database=d.get("database") or "-")
                for d in v if isinstance(d, dict)
            )  # fmt: skip
        elif ns and isinstance(v, str) and has_key(f"{ns}.{v}", lang):
            out[k] = t(f"{ns}.{v}", lang)
        elif isinstance(v, list):
            out[k] = ", ".join(map(str, v))
        else:
            out[k] = v
    if issue.evidence_type.value == "AI":
        out["criterion_label"] = criterion_label(issue.rule_code, lang) or t("ai_report.other_criterion", lang)
    if "count_low" in out and "count_high" in out:
        lo, hi = out["count_low"], out["count_high"]
        out["count_range"] = f"{lo:,}" if lo == hi else t("report.range", lang, low=f"{lo:,}", high=f"{hi:,}")
    return out


def progress_rows(db: Session, run_id: str, lang: str) -> list[dict[str, Any]]:
    """Per-module progress in pipeline order, with item counts for long steps (references looked up so far)."""
    from app.checks.registry import AI_STEPS, LATER_MODULES, REFERENCE_STEPS, RULE_MODULES

    order = (
        {"journal_refresh": -1}
        | {m.code: i for i, m in enumerate(RULE_MODULES)}
        | {c: 50 + i for i, c in enumerate(REFERENCE_STEPS)}
        | {c: 100 + i for i, c in enumerate(AI_STEPS)}
        | {c: 200 + i for i, (c, _) in enumerate(LATER_MODULES)}
    )
    rows = [
        {
            "module": p.module_code,
            "name": t(f"modules.{p.module_code}", lang),
            "status": p.status,
            "status_label": t(f"progress.{p.status}", lang),
            "issues": p.issue_count,
            "done": p.progress_done,
            "total": p.progress_total,
            "error": t(p.error_key, lang) if p.error_key else None,
        }
        for p in db.scalars(select(ModuleProgress).where(ModuleProgress.run_id == run_id))
    ]
    rows.sort(key=lambda r: order.get(r["module"], 999))
    return rows


def render_issue(issue: Issue, lang: str, purged: bool = False) -> dict[str, Any]:
    """Issue fields plus problem, why it matters and suggested fix in the report language.

    After the manuscript is deleted, quotes and parameters are gone: only the title and the reason remain.
    """
    p = _params(issue, lang)
    base = f"issues.{issue.message_key}"
    section = issue.location.section
    gone = t("report.content_purged_issue", lang)
    section_name = t(f"sections.{section}", lang) if section and has_key(f"sections.{section}", lang) else section
    page_label = t("report.page_n", lang, n=issue.location.page) if issue.location.page else None
    return {
        **issue.model_dump(mode="json"),
        "title": t(f"{base}.title", lang, **p),
        "problem": gone if purged else t(f"{base}.problem", lang, **p),
        "why_it_matters": t(f"{base}.why", lang, **p) if not purged else "",
        "suggested_fix": "" if purged else t(f"{base}.fix", lang, **p),
        "module_name": t(f"modules.{issue.module}", lang),
        "section_name": section_name,
        "page_label": page_label,
        "where": ", ".join(x for x in (section_name, page_label) if x) or None,
        "severity_label": t(f"severity.{issue.severity.value}", lang),
        "certainty_label": t(f"certainty.{issue.certainty.value}", lang),
        "evidence_label": t(f"evidence.{issue.evidence_type.value}", lang),
        "category_label": t(f"categories.{issue.category}", lang) if issue.category else None,
        "status_label": t(f"status.{issue.status.value}", lang),
        # AI findings: a short rewrite in the manuscript language, offered as a suggestion only (rule 6).
        "suggested_rewrite": "" if purged else str(issue.params.get("suggested_rewrite") or ""),
        "suggested_rewrite_label": t("ai_report.suggested_rewrite", lang),
    }


def _journal_panel(profile: JournalProfile, version: JournalProfileVersion, lang: str) -> dict[str, Any]:
    stale = None
    if profile.last_verified_date:
        stale = (date.today() - profile.last_verified_date).days > STALE_DAYS
    check_fields = sorted(
        k for k, v in profile.field_provenance.items() if not (v.confirmed_by_user or v.confidence == "High")
    )
    methods = {v.method for v in profile.field_provenance.values()} or {"manual"}
    indexing = render_indexing(profile, lang)
    connector = profile.connector or {}
    return {
        "journal_name": profile.journal_name,
        "publisher": profile.publisher,
        "issn_print": profile.issn_print,
        "issn_online": profile.issn_online,
        "homepage_url": profile.homepage_url,
        "peer_review_type": profile.peer_review_type,
        "reference_style": profile.reference_style,
        "profile_version": version.version_no,
        "profile_version_id": version.id,
        "last_verified_date": profile.last_verified_date.isoformat() if profile.last_verified_date else None,
        "verified_by": profile.verified_by,
        "stale": stale,
        "stale_warning": t("report.stale_profile", lang) if stale else None,
        "source_label": t(f"report.source.{'manual' if methods == {'manual'} else 'mixed'}", lang),
        "indexing": indexing["checks"],
        "metrics": [m.model_dump(mode="json") for m in profile.metrics],
        "open_access": profile.open_access.model_dump(mode="json"),
        "source_pages": [s.model_dump(mode="json") for s in profile.source_pages],
        "fields_marked_check": check_fields,
        "fields_marked_check_labels": [
            t(
                "report.field_check_label",
                lang,
                field=t(f"profile_fields.{f}", lang) if has_key(f"profile_fields.{f}", lang) else f,
            )
            for f in check_fields
        ],
        "legitimacy_warnings": indexing["warnings"],
        "connector_status": connector.get("outcome") or ("manual" if methods <= {"manual"} else None),
        "connector_status_label": t(f"connector.status.{connector.get('outcome') or 'manual'}", lang),
        "blocked_sites": connector.get("blocked_sites") or [],
        "provenance": {k: v.model_dump(mode="json") for k, v in profile.field_provenance.items()},
    }


def build_report(db: Session, run: ReviewRun, target: RunTarget, lang: str | None = None) -> dict[str, Any]:
    """The full report for one journal."""
    lang = lang or run.report_language
    version = db.get(JournalProfileVersion, target.profile_version_id)
    assert version is not None
    profile = JournalProfile.model_validate(version.data)
    records = db.scalars(select(IssueRecord).where(IssueRecord.target_id == target.id))
    issues = sorted(
        (record_to_issue(r) for r in records),
        key=lambda i: (SEVERITY_RANK[i.severity], i.module, i.location.paragraph_index or 0),
    )
    rendered = [render_issue(i, lang, run.content_purged) for i in issues]
    fix_first = [
        r
        for r, i in zip(rendered, issues, strict=True)
        if i.severity == Severity.CRITICAL and i.status == IssueStatus.OPEN and i.certainty != Certainty.UNVERIFIED
    ]
    scores = target.category_scores or {}
    for c in scores.get("categories", []):
        c["label"] = t(f"categories.{c['category']}", lang)
        c["status_label"] = t(f"category_status.{c['status']}", lang)
    compliance = []
    for row in target.compliance or []:
        compliance.append(
            {
                **row,
                "label": t(f"requirements.{row['requirement']}", lang),
                "result_label": t(f"compliance.{row['result']}", lang),
                "profile_value_label": _code_list_label(row.get("profile_value"), lang),
            }
        )
    progress = progress_rows(db, run.id, lang)
    ms_rec = db.get(ManuscriptRecord, run.manuscript_id)
    ai = ai_section(db, run, target, lang)
    return {
        "report_language": lang,
        "run": {
            "id": run.id,
            "status": run.status,
            "created_at": run.created_at.isoformat(),
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "article_type": run.article_type,
            "article_type_label": t(f"article_types.{run.article_type}", lang),
            "manuscript_language": run.manuscript_language,
            "config_hash": run.config_hash,
            "content_purged": run.content_purged,
            "manuscript": {
                "id": run.manuscript_id,
                "version_no": ms_rec.version_no if ms_rec else None,
                "deleted": bool(ms_rec and ms_rec.deleted_at),
                "file_type": file_type(ms_rec.filename) if ms_rec else "docx",
            },
        },
        "target_id": target.id,
        "journal": _journal_panel(profile, version, lang),
        "score": {
            **scores,
            "explanation": t("report.score_explanation", lang),
            "heuristic_notice": t("report.heuristic_notice", lang),
        },
        "fix_before_submitting": fix_first,
        "issues": rendered,
        "compliance": compliance,
        "reference_stats": target.reference_stats,
        "reference_verification": reference_section(run, lang),
        "ai_review": ai,
        "checklist": checklist_section(db, run, target, profile, ai, lang),
        "structure": target.structure_summary,
        "progress": progress,
        "notices": [
            t(k, lang)
            for k in (
                "report.notice_similarity",
                "report.notice_style",
                "report.notice_rules_only",
                "report.notice_suggestions",
            )
        ],
        "not_available": [
            {"feature": f, "label": t(f"features.{f}", lang), "phase": ph, "status": t("report.not_available_yet", lang)}
            for f, ph in NOT_AVAILABLE
        ],
        "filters": {
            "severities": sorted({i.severity.value for i in issues}, key=lambda s: SEVERITY_RANK[Severity(s)]),
            "modules": sorted({i.module for i in issues}),
            "sections": sorted({i.location.section for i in issues if i.location.section}),
        },
    }


def checklist_section(
    db: Session, run: ReviewRun, target: RunTarget, profile: JournalProfile, ai: dict[str, Any], lang: str
) -> dict[str, Any]:
    """The pre-submission checklist. Reviews from before Phase 5 have none stored; it is worked out from the
    stored manuscript when that still exists."""
    config = load_config()
    detected = target.checklist
    if detected is None and not run.content_purged:
        parse = db.get(ManuscriptParse, run.manuscript_id)
        if parse is not None:
            detected = detect_checklist(Manuscript.model_validate(parse.data), profile, config)
    order = (config.get("checklist") or {}).get("items") or []
    return render_checklist(
        detected,
        target.checklist_state,
        profile,
        ai,
        ai.get("journal_fit"),
        t(f"article_types.{run.article_type}", lang),
        order,
        lang,
        run.content_purged,
    )


def build_export(db: Session, run: ReviewRun, lang: str | None = None) -> dict[str, Any]:
    """JSON export with one report per selected journal."""
    from app.reports.comparison import build_comparison  # local import: comparison imports this module's helpers

    targets = list(db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)))
    out: dict[str, Any] = {
        "system": get_settings().app_name,
        "export_version": "2",
        "run_id": run.id,
        "reports": [build_report(db, run, tg, lang) for tg in targets],
    }
    if len(targets) > 1:
        out["comparison"] = build_comparison(db, run, lang or run.report_language)
    return out
