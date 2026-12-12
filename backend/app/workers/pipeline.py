"""Review pipeline: runs every module for every selected journal, records progress per module.

A failing module is logged with the run id and marked "failed"; the rest of the report is still produced.
"""

from __future__ import annotations

import traceback
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.compliance import evaluate_compliance
from app.analysis.reference_stats import compute_reference_stats
from app.checks.base import CheckModule
from app.checks.registry import ALL_MODULES
from app.core.logging import get_logger, run_id_var
from app.core.yaml_config import ConfigBundle, load_config
from app.models.db import new_session
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.orm import (
    IssueRecord,
    JournalProfileRecord,
    JournalProfileVersion,
    ManuscriptParse,
    ManuscriptRecord,
    ModuleProgress,
    PriorPaper,
    ReviewRun,
    RunTarget,
    UsageEvent,
    utcnow,
)
from app.models.profile import JournalProfile
from app.models.refcheck import RefSnapshot
from app.models.settings import ArticleType, CheckSettings, PriorPaperText
from app.reports.checklist import detect_checklist
from app.scoring.scorer import score_issues
from app.workers.ai_stage import mark_unfinished_failed, run_ai_stage
from app.workers.reference_stage import mark_not_checked, parse_step, verify_run_references
from app.workers.structure_stage import ai_structure_fallback

log = get_logger(__name__)
REFRESH_STEP = "journal_refresh"


def refresh_targets_before_run(db: Session, run: ReviewRun, targets: list[RunTarget], config: ConfigBundle) -> None:
    """Section 6.5: re-fetch each connected journal before the review and use the newest profile version.

    Profiles entered by hand (or from a template) are not fetched. A journal that cannot be reached keeps
    the profile version chosen when the run started. Progress is shown as the "journal_refresh" step.
    """
    from app.connectors.refresh import CONNECTED, refresh_one  # local import: the connector is optional here
    from app.core.config import get_settings

    cfg = config.get_path("connector:refresh_before_run", {}) or {}
    recs: list[tuple[RunTarget, JournalProfileRecord]] = []
    for tg in targets:
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        rec = db.get(JournalProfileRecord, ver.profile_id) if ver else None
        if rec is not None and rec.connector_status in CONNECTED:
            recs.append((tg, rec))
    if not recs or not cfg.get("enabled", True):
        return
    prog = db.get(ModuleProgress, (run.id, REFRESH_STEP)) or ModuleProgress(run_id=run.id, module_code=REFRESH_STEP)
    db.add(prog)
    prog.status, prog.started_at = "running", utcnow()
    db.commit()
    settings = get_settings()
    window = timedelta(minutes=int(cfg.get("skip_if_fetched_within_minutes", 60)))
    failed = 0
    for tg, rec in recs:
        last = rec.last_fetched_at
        fresh = last is not None and (last if last.tzinfo else last.replace(tzinfo=UTC)) > datetime.now(UTC) - window
        if not fresh and refresh_one(db, rec, run.owner_id, settings, config).status != "done":
            failed += 1
        if rec.current_version_id and rec.current_version_id != tg.profile_version_id:
            tg.profile_version_id = rec.current_version_id
        db.commit()
    prog.status = "done" if not failed else "failed"
    prog.error_key = "connector.refresh_failed" if failed else None
    prog.issue_count = 0
    prog.finished_at = utcnow()
    db.commit()


def review_manuscript(
    ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings, modules: list[CheckModule] | None = None
) -> list[Issue]:
    """Run all rule modules on one manuscript for one journal (pure function, used by tests too)."""
    out: list[Issue] = []
    for module in modules or ALL_MODULES:
        out.extend(module.run(ms, profile, settings))
    return add_pages(out, ms)


def add_pages(issues: list[Issue], ms: Manuscript) -> list[Issue]:
    """Give each located issue the page its paragraph starts on (PDF input; other formats have no pages)."""
    for issue in issues:
        idx = issue.location.paragraph_index
        if idx is not None and 0 <= idx < len(ms.paragraphs):
            issue.location.page = ms.paragraphs[idx].page
    return issues


def issue_to_record(issue: Issue, run_id: str, target_id: str | None) -> IssueRecord:
    """Convert an Issue to its database row (quote and params are encrypted by the column type)."""
    loc = issue.location
    return IssueRecord(
        id=issue.id,
        run_id=run_id,
        target_id=target_id,
        module=issue.module,
        rule_code=issue.rule_code,
        evidence_type=issue.evidence_type.value,
        severity=issue.severity.value,
        certainty=issue.certainty.value,
        category=issue.category,
        section=loc.section,
        paragraph_index=loc.paragraph_index,
        char_start=loc.char_start,
        char_end=loc.char_end,
        quote=loc.quote,
        page=loc.page,
        message_key=issue.message_key,
        params=issue.params,
        status=issue.status.value,
        ignore_reason=issue.ignore_reason,
        profile_field=issue.profile_field,
        profile_provenance=issue.profile_provenance,
        prompt_version=issue.prompt_version,
        fingerprint=issue.fingerprint,
    )


def record_to_issue(r: IssueRecord) -> Issue:
    """Convert a database row back to an Issue."""
    return Issue.model_validate(
        {
            "id": r.id,
            "module": r.module,
            "rule_code": r.rule_code,
            "evidence_type": r.evidence_type,
            "severity": r.severity,
            "certainty": r.certainty,
            "category": r.category,
            "location": {
                "section": r.section,
                "paragraph_index": r.paragraph_index,
                "char_start": r.char_start,
                "char_end": r.char_end,
                "quote": r.quote,
                "page": r.page,
            },
            "message_key": r.message_key,
            "params": r.params or {},
            "status": r.status,
            "ignore_reason": r.ignore_reason,
            "profile_field": r.profile_field,
            "profile_provenance": r.profile_provenance,
            "prompt_version": r.prompt_version,
            "fingerprint": r.fingerprint,
        }
    )


def structure_summary(ms: Manuscript) -> dict[str, object]:
    """What the parser found, for the report and for user corrections."""
    return {
        "title": ms.title,
        "language": ms.language,
        "language_confidence": ms.language_confidence,
        "structure_confidence": ms.structure_confidence,
        "citation_style": ms.citation_style_detected,
        "citations": len(ms.citations),
        "references": len(ms.references),
        "keywords": ms.keywords,
        "word_counts": ms.word_counts,
        "sections": [
            {
                "kind": s.kind,
                "label": s.label[:120],
                "heading_par": s.heading_par,
                "start_par": s.start_par,
                "end_par": s.end_par,
                "confidence": s.confidence,
                "detected_by": s.detected_by,
            }
            for s in ms.sections
        ],
    }


def execute_run(run_id: str, db: Session | None = None) -> None:
    """Execute a queued review run. Safe to call from a worker or a thread."""
    own = db is None
    db = db or new_session()
    token = run_id_var.set(run_id)
    try:
        run = db.get(ReviewRun, run_id)
        if run is None or run.status not in ("queued", "running"):
            return
        run.status, run.started_at = "running", utcnow()
        config = load_config()
        run.config_hash = config.config_hash
        db.commit()
        ms_rec = db.get(ManuscriptRecord, run.manuscript_id)
        parse = db.get(ManuscriptParse, run.manuscript_id)
        if ms_rec is None or parse is None or ms_rec.deleted_at is not None:
            run.status, run.error_key = "failed", "run.manuscript_deleted"
            db.commit()
            return
        ms = Manuscript.model_validate(parse.data)
        priors = [
            PriorPaperText(label=p.label, sentences=p.sentences or [])
            for p in db.scalars(select(PriorPaper).where(PriorPaper.owner_id == run.owner_id))
        ]
        settings = CheckSettings(
            run_id=run_id,
            article_type=ArticleType(run.article_type),
            report_language=run.report_language,
            manuscript_language=ms.language,
            author_names=run.author_names or [],
            prior_papers=priors,
            config=config,
        )
        targets = list(db.scalars(select(RunTarget).where(RunTarget.run_id == run_id).order_by(RunTarget.position)))
        try:
            refresh_targets_before_run(db, run, targets, config)
        except Exception:  # noqa: BLE001 - a refresh problem must not stop the review
            db.rollback()
            log.error("journal refresh failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
        profiles = {
            t.id: JournalProfile.model_validate(db.get(JournalProfileVersion, t.profile_version_id).data) for t in targets
        }
        try:
            ms = ai_structure_fallback(db, run, ms_rec, ms, config)
        except Exception:  # noqa: BLE001 - keep the rule-based structure
            db.rollback()
            log.error("AI structure fallback failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
        parse_step(db, run_id, run.owner_id, ms, config)
        verification = verify_run_references(db, run_id, ms, config)
        verification.entries = [RefSnapshot(index=r.index, raw=r.raw, parsed_by=r.parsed_by) for r in ms.references]
        run.reference_checks = verification.model_dump(mode="json")
        settings.reference_verification = verification
        db.commit()
        found: dict[str, list[Issue]] = {t.id: [] for t in targets}
        for module in ALL_MODULES:
            if module.code in ("B2", "B3") and not verification.available:
                if module.code == "B3":
                    mark_not_checked(db, run_id, ["B3"], verification.reason or "failed")
                continue
            prog = db.get(ModuleProgress, (run_id, module.code))
            if prog is None:
                prog = ModuleProgress(run_id=run_id, module_code=module.code)
                db.add(prog)
            prog.status, prog.started_at = "running", utcnow()
            db.commit()
            try:
                results = {t.id: module.run(ms, profiles[t.id], settings) for t in targets}
                for tid, issues in results.items():
                    found[tid].extend(issues)
                prog.status, prog.issue_count = "done", sum(len(v) for v in results.values())
            except Exception:  # noqa: BLE001 - one module must not stop the run
                log.error("module %s failed: %s", module.code, traceback.format_exc(limit=3).splitlines()[-1])
                prog.status, prog.error_key = "failed", "module.failed"
            prog.finished_at = utcnow()
            db.commit()
        modules_done: dict[str, set[str]] = {t.id: set() for t in targets}
        try:
            ai = run_ai_stage(db, run, ms, targets, profiles, settings)
            for t in targets:
                found[t.id].extend(ai.issues[t.id])
                modules_done[t.id] = ai.modules_done[t.id]
        except Exception:  # noqa: BLE001 - the AI step must never stop the report
            db.rollback()
            log.error("AI stage failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
            mark_unfinished_failed(db, run.id)
        for t in targets:
            issues = add_pages(found[t.id], ms)
            for issue in issues:
                db.add(issue_to_record(issue, run_id, t.id))
            scored = score_issues(issues, config, modules_done[t.id])
            t.overall_score = scored["overall"]
            t.category_scores = scored
            t.compliance = evaluate_compliance(profiles[t.id], issues, config)
            t.reference_stats = compute_reference_stats(ms, profiles[t.id], settings)
            t.structure_summary = structure_summary(ms)
            try:
                t.checklist = detect_checklist(ms, profiles[t.id], config)
            except Exception:  # noqa: BLE001 - the checklist must never stop the report
                log.error("checklist failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
        run.status, run.finished_at = "done", utcnow()
        db.add(
            UsageEvent(
                user_id=run.owner_id,
                run_id=run_id,
                kind="rule_review",
                word_count=ms.word_counts.get("total_all", 0),
                ai_cost_usd=0.0,
            )
        )
        db.commit()
        log.info("run finished: %d journals, %d issues", len(targets), sum(len(v) for v in found.values()))
    except Exception:  # noqa: BLE001
        db.rollback()
        log.error("run failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
        run = db.get(ReviewRun, run_id)
        if run is not None:
            run.status, run.error_key, run.finished_at = "failed", "run.failed", utcnow()
            db.commit()
    finally:
        run_id_var.reset(token)
        if own:
            db.close()
