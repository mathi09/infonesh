"""AI review step of a review run (modules C1 to C13).

- Without an AI provider, or over the user's monthly limit, every C module is shown as "Not checked" with the
  reason, and the rest of the report is produced as usual.
- Journal-independent modules run once per run; their issues are copied to every selected journal. C10 (journal
  fit) runs once per journal that has aims and scope text.
- The first whole-manuscript module runs alone so the provider caches the shared text; the others then run in
  parallel (ai_review.yaml: parallel_requests).
- Each AI call is logged with tokens and estimated cost (metadata only). Findings whose quote was not found are
  logged by module and criterion, and kept (encrypted, owner-only) in the run's AI review data.
"""

from __future__ import annotations

import traceback
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.ai.base import AIProvider, AIUnavailable
from app.ai.providers import get_provider, record_usage
from app.checks.ai.base import AIReviewModule, ModuleOutcome, ai_config, copy_issues
from app.checks.ai.modules import AI_MODULES, finish_journal_fit, select_checklists
from app.core.logging import get_logger
from app.core.quotas import ai_quota_block
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.orm import ModuleProgress, ReviewRun, RunTarget, utcnow
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

log = get_logger(__name__)
AI_CODES = [m.code for m in AI_MODULES]


@dataclass
class AIStageResult:
    """Issues per journal, and the modules that completed per journal (for scoring)."""

    issues: dict[str, list[Issue]]
    modules_done: dict[str, set[str]]
    artifacts: dict[str, Any] = field(default_factory=dict)


def _row(db: Session, run_id: str, code: str) -> ModuleProgress:
    row = db.get(ModuleProgress, (run_id, code))
    if row is None:
        row = ModuleProgress(run_id=run_id, module_code=code)
        db.add(row)
    return row


def _mark_all(db: Session, run_id: str, status: str, key: str | None) -> None:
    for code in AI_CODES:
        row = _row(db, run_id, code)
        row.status, row.error_key, row.finished_at = status, key, utcnow()
    db.commit()


def mark_unfinished_failed(db: Session, run_id: str) -> None:
    """After an unexpected error in the AI step: no C module may stay "Waiting" or "Running" for ever."""
    for code in AI_CODES:
        row = _row(db, run_id, code)
        if row.status in (None, "queued", "running"):
            row.status, row.error_key, row.finished_at = "failed", "module.failed", utcnow()
    db.commit()


def ordered_modules(config_order: list[str]) -> list[AIReviewModule]:
    by_code = {m.code: m for m in AI_MODULES}
    order = [c for c in config_order if c in by_code] + [c for c in by_code if c not in config_order]
    return [by_code[c] for c in order]


def run_ai_stage(
    db: Session,
    run: ReviewRun,
    ms: Manuscript,
    targets: list[RunTarget],
    profiles: dict[str, JournalProfile],
    settings: CheckSettings,
    provider_factory: Callable[[], AIProvider] | None = None,
) -> AIStageResult:
    """Run C1 to C13 and store their output on the run and its targets."""
    result = AIStageResult({t.id: [] for t in targets}, {t.id: set() for t in targets})
    try:
        provider = (provider_factory or get_provider)()
    except AIUnavailable as exc:
        _mark_all(db, run.id, "not_checked", exc.key)
        run.ai_review = {"available": False, "reason": exc.key}
        db.commit()
        return result
    blocked = ai_quota_block(db, run.owner_id)
    if blocked:
        _mark_all(db, run.id, "not_checked", blocked)
        run.ai_review = {"available": False, "reason": blocked}
        db.commit()
        return result

    cfg = ai_config(settings)
    modules = ordered_modules(list(cfg.get("order") or []))
    jobs: list[tuple[AIReviewModule, JournalProfile | None, str | None]] = []
    for m in modules:
        if m.journal_dependent:
            jobs.extend((m, profiles[t.id], t.id) for t in targets)
        else:
            jobs.append((m, None, None))
    for m in modules:
        row = _row(db, run.id, m.code)
        row.status, row.error_key, row.issue_count = "queued", None, 0
    db.commit()

    outcomes: list[tuple[ModuleOutcome, str | None]] = []
    statuses: dict[str, list[str]] = {}
    errors: dict[str, str] = {}

    def started(code: str) -> None:
        row = _row(db, run.id, code)
        if row.status == "queued":
            row.status, row.started_at = "running", utcnow()

    def finished(outcome: ModuleOutcome, target_id: str | None) -> None:
        outcomes.append((outcome, target_id))
        statuses.setdefault(outcome.code, []).append(outcome.status)
        if outcome.error_key:
            errors.setdefault(outcome.code, outcome.error_key)
        for call in outcome.calls:
            ev = record_usage(db, user_id=run.owner_id, module=call.module, prompt=call.prompt, result=call.result,
                              run_id=run.id)  # fmt: skip
            ev.error_key = call.error_key
        expected = sum(1 for m, _p, _t in jobs if m.code == outcome.code)
        row = _row(db, run.id, outcome.code)
        row.issue_count = (row.issue_count or 0) + len(outcome.issues)
        if len(statuses[outcome.code]) == expected:
            sts = statuses[outcome.code]
            row.status = "done" if "done" in sts else ("failed" if "failed" in sts else sts[0])
            row.error_key = None if row.status == "done" and "failed" not in sts else errors.get(outcome.code)
            row.finished_at = utcnow()
        db.commit()

    def safe_review(m: AIReviewModule, profile: JournalProfile | None) -> ModuleOutcome:
        try:
            return m.review(ms, profile, settings, provider)
        except Exception:  # noqa: BLE001 - one module must not stop the others
            log.error("AI module %s crashed: %s", m.code, traceback.format_exc(limit=3).splitlines()[-1])
            return ModuleOutcome(m.code, "failed", error_key="module.failed")

    first = next((j for j in jobs if j[0].shared_text), None)
    rest = [j for j in jobs if j is not first]
    if first is not None:
        started(first[0].code)
        db.commit()
        finished(safe_review(first[0], first[1]), first[2])
    workers = max(1, int(cfg.get("parallel_requests", 4)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures: dict[Future[ModuleOutcome], tuple[AIReviewModule, str | None]] = {}
        for m, profile, tid in rest:
            started(m.code)
            futures[pool.submit(safe_review, m, profile)] = (m, tid)
        db.commit()
        for fut in as_completed(futures):
            _m, tid = futures[fut]
            finished(fut.result(), tid)

    # Issues per journal, artifacts on the run and targets.
    artifacts: dict[str, Any] = {}
    discarded: list[dict[str, Any]] = []
    fits: dict[str, dict[str, Any]] = {}
    for outcome, tid in outcomes:
        discarded.extend(outcome.discarded)
        if tid is not None:
            if outcome.status == "done":
                result.issues[tid].extend(outcome.issues)
                result.modules_done[tid].add(outcome.code)
                fits[tid] = finish_journal_fit(outcome.artifact or {}, profiles[tid], settings)
            else:
                fits[tid] = {"status": outcome.status, "reason": outcome.error_key,
                             "journal_name": profiles[tid].journal_name}  # fmt: skip
            continue
        if outcome.status == "done":
            for t in targets:
                result.issues[t.id].extend(copy_issues(outcome.issues))
                result.modules_done[t.id].add(outcome.code)
            if outcome.artifact is not None:
                artifacts[outcome.code] = outcome.artifact
    for t in targets:
        t.journal_fit = fits.get(t.id)
    module_status = {code: _row(db, run.id, code).status for code in AI_CODES}
    run.ai_review = {
        "available": True,
        "provider": provider.name,
        "model": provider.model,
        "golden_thread": artifacts.get("C9"),
        "contribution": artifacts.get("C11"),
        "simulated_review": artifacts.get("C13"),
        "method_checklists": (artifacts.get("C5") or artifacts.get("C6") or {}).get("checklists")
        or [k for k, _ in select_checklists(ms, settings)],
        "discarded": discarded,
        "unlocated_quote_mode": str(cfg.get("unlocated_quote", "unverified")),
        "modules": module_status,
    }
    db.commit()
    result.artifacts = artifacts
    return result
