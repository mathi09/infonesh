"""AI review parts of the Readiness Report (Phase 4).

Golden Thread matrix, journal fit, contribution clarity, simulated peer reviews, the method checklists used,
findings whose quote was not found, and the AI use of the run (tokens and estimated cost, shown to the owner).
AI text was written by the model in the report language chosen for the run; labels follow the language asked for.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.i18n import has_key, t
from app.core.yaml_config import load_config
from app.models.orm import ReviewRun, RunTarget, UsageEvent

FIT_RANK = {"Strong": 0, "Moderate": 1, "Weak": 2}


@lru_cache(maxsize=4)
def _rubric_labels(path: Path, mtime: float) -> dict[str, dict[str, dict[str, str]]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {
        code: {str(c["id"]): {"en": c.get("en", ""), "ms": c.get("ms", "")} for c in (r or {}).get("criteria") or []}
        for code, r in data.items()
        if isinstance(r, dict)
    }


def criterion_label(rule_code: str, lang: str) -> str:
    """The rubric criterion of an AI finding (rule code 'C4.hypothesis_support'), from rubrics.yaml.

    Read from the config rather than the stored finding, so the label survives the manuscript's deletion and
    follows the language the report is shown in.
    """
    code, _, crit = rule_code.partition(".")
    path = get_settings().config_dir / "rubrics.yaml"
    try:
        labels = _rubric_labels(path, path.stat().st_mtime)
    except OSError:
        return ""
    label = labels.get(code, {}).get(crit) or {}
    return label.get(lang) or label.get("en") or ""


def _reason_label(key: str | None, lang: str) -> str | None:
    if not key:
        return None
    return t(key, lang) if has_key(key, lang) else key


def ai_usage(db: Session, run_id: str) -> dict[str, Any]:
    """Requests, tokens and estimated cost of the run's AI calls (requirement extraction is logged elsewhere)."""
    row = db.execute(
        select(
            func.count(UsageEvent.id),
            func.coalesce(func.sum(UsageEvent.tokens_in), 0),
            func.coalesce(func.sum(UsageEvent.tokens_out), 0),
            func.sum(UsageEvent.ai_cost_usd),
            func.count(UsageEvent.ai_cost_usd),
        ).where(UsageEvent.run_id == run_id, UsageEvent.kind == "ai_call")
    ).one()
    calls, tin, tout, cost, priced = int(row[0]), int(row[1]), int(row[2]), row[3], int(row[4])
    return {
        "calls": calls,
        "tokens_in": tin,
        "tokens_out": tout,
        # Only shown when every call had a price; a partial sum would understate the cost.
        "cost_usd": round(float(cost), 4) if cost is not None and priced == calls and calls else None,
    }


def render_journal_fit(fit: dict[str, Any] | None, lang: str) -> dict[str, Any]:
    """Journal fit with labels. Without a result: "Not checked" and the reason."""
    if not fit:
        return {"status": "not_checked", "status_label": t("progress.not_checked", lang), "reason_label": None}
    status = fit.get("status") or "not_checked"
    out: dict[str, Any] = {**fit, "status": status, "status_label": t(f"progress.{status}", lang)}
    out["reason_label"] = _reason_label(fit.get("reason"), lang)
    if status == "done" and fit.get("fit") in FIT_RANK:
        out["fit_label"] = t(f"ai_report.fit.level.{fit['fit']}", lang)
        out["notice"] = t("ai_report.fit.notice", lang)
        dropped = int(fit.get("scope_phrases_dropped") or 0)
        out["dropped_label"] = t("ai_report.fit.dropped", lang, n=dropped) if dropped else None
        src = fit.get("scope_source") or {}
        if src.get("url"):
            out["source_label"] = t("ai_report.fit.source", lang, url=src["url"],
                                    date=(src.get("retrieved_at") or "")[:10] or t("report.not_provided", lang))  # fmt: skip
        else:
            out["source_label"] = t("ai_report.fit.source_manual", lang)
    return out


def render_golden_thread(gt: dict[str, Any] | None, lang: str) -> dict[str, Any] | None:
    """The matrix with stage, status and link labels, and a count of missing steps and broken links."""
    if gt is None:
        return None
    stages = list(gt.get("stages") or [])
    rows = []
    missing = broken = weak = 0
    for row in gt.get("rows") or []:
        cells = []
        for c in row.get("cells") or []:
            missing += c.get("status") == "missing"
            broken += c.get("link_to_next") == "broken"
            weak += c.get("status") == "weak" or c.get("link_to_next") == "weak"
            cells.append(
                {
                    **c,
                    "stage_label": t(f"ai_report.golden_thread.stage.{c.get('stage')}", lang),
                    "status_label": t(f"ai_report.golden_thread.status.{c.get('status', 'not_assessed')}", lang),
                    "link_label": t(f"ai_report.golden_thread.link.{c.get('link_to_next', 'none')}", lang),
                }
            )
        rows.append({**row, "cells": cells})
    return {
        "stages": [{"key": s, "label": t(f"ai_report.golden_thread.stage.{s}", lang)} for s in stages],
        "rows": rows,
        "missing": missing,
        "broken": broken,
        "weak": weak,
        "summary": t("ai_report.golden_thread.summary", lang, rows=len(rows), missing=missing, broken=broken)
        if rows
        else t("ai_report.golden_thread.empty", lang),
        "legend": {k: t(f"ai_report.golden_thread.{k}", lang) for k in ("legend_clear", "legend_weak", "legend_missing")},
    }


def render_simulated_review(sr: dict[str, Any] | None, lang: str) -> dict[str, Any] | None:
    """The three simulated reports, always with the label from integrity rule 4."""
    if sr is None:
        return None
    editor = dict(sr.get("editor") or {})
    risk = editor.get("desk_reject_risk")
    editor["risk_label"] = t(f"ai_report.simulated.risk_level.{risk}", lang) if risk else None
    return {
        "label": t("report.simulated_review_label", lang),
        "editor": {**editor, "title": t("ai_report.simulated.editor", lang)},
        "reviewer_1": {**(sr.get("reviewer_1") or {}), "title": t("ai_report.simulated.reviewer_1", lang)},
        "reviewer_2": {**(sr.get("reviewer_2") or {}), "title": t("ai_report.simulated.reviewer_2", lang)},
    }


def render_contribution(c: dict[str, Any] | None, lang: str) -> dict[str, Any] | None:
    if c is None:
        return None
    return {
        **c,
        "stated_label": t(f"ai_report.contribution.stated_{'yes' if c.get('contribution_stated') else 'no'}", lang),
        "beyond_label": t(f"ai_report.contribution.beyond_{'yes' if c.get('beyond_context_only') else 'no'}", lang),
    }


def checklist_names(keys: list[str], lang: str) -> list[str]:
    lists = load_config().get("method_checklists", {}) or {}
    out = []
    for k in keys:
        name = (lists.get(k) or {}).get("name") or {}
        out.append(name.get(lang) or name.get("en") or k)
    return out


LABEL_KEYS = {
    "title": "ai_report.title",
    "provider": "ai_report.provider",
    "checklists": "ai_report.checklists",
    "unverified_quote": "ai_report.unverified_quote",
    "golden_thread_title": "ai_report.golden_thread.title",
    "golden_thread_intro": "ai_report.golden_thread.intro",
    "fit_title": "ai_report.fit.title",
    "fit_reasons": "ai_report.fit.reasons",
    "fit_matched": "ai_report.fit.matched",
    "fit_none_matched": "ai_report.fit.none_matched",
    "contribution_title": "ai_report.contribution.title",
    "contribution_where": "ai_report.contribution.where",
    "simulated_title": "ai_report.simulated.title",
    "risk": "ai_report.simulated.risk",
    "reasons": "ai_report.simulated.reasons",
    "summary": "ai_report.simulated.summary",
    "major": "ai_report.simulated.major",
    "minor": "ai_report.simulated.minor",
}


def usage_line(usage: dict[str, Any], lang: str) -> str:
    cost = usage.get("cost_usd")
    shown = f"USD {cost:.4f}" if cost is not None else t("ai_report.cost_not_configured", lang)
    return t("ai_report.usage", lang, calls=usage["calls"], tokens_in=f"{usage['tokens_in']:,}",
             tokens_out=f"{usage['tokens_out']:,}", cost=shown)  # fmt: skip


def ai_section(db: Session, run: ReviewRun, target: RunTarget, lang: str) -> dict[str, Any]:
    """Everything the report shows about the AI review for one journal."""
    data = run.ai_review or {}
    usage = ai_usage(db, run.id)
    usage["line"] = usage_line(usage, lang) if usage["calls"] else None
    fit = render_journal_fit(target.journal_fit, lang)
    labels = {k: t(v, lang) for k, v in LABEL_KEYS.items()}
    if not data.get("available"):
        reason = data.get("reason")
        return {
            "available": False,
            "reason": reason,
            "reason_label": _reason_label(reason, lang),
            "not_run": t("ai_report.not_run", lang, reason=_reason_label(reason, lang) or t("ai.error", lang)),
            "journal_fit": fit,
            "usage": usage,
            "labels": labels,
        }
    discarded = data.get("discarded") or []
    mode = data.get("unlocated_quote_mode", "unverified")
    out: dict[str, Any] = {
        "available": True,
        "provider": data.get("provider"),
        "model": data.get("model"),
        "notice": t("ai_report.notice", lang),
        "modules": data.get("modules") or {},
        "golden_thread": render_golden_thread(data.get("golden_thread"), lang),
        "contribution": render_contribution(data.get("contribution"), lang),
        "simulated_review": render_simulated_review(data.get("simulated_review"), lang),
        "journal_fit": fit,
        "method_checklists": checklist_names(list(data.get("method_checklists") or []), lang),
        "unlocated": {
            "count": len(discarded),
            "mode": mode,
            "label": t(f"ai_report.unlocated_{mode}", lang, n=len(discarded)) if discarded else None,
            # Kept for the owner to inspect; never part of the score.
            "items": discarded if mode == "discard" else [],
        },
        "usage": usage,
        "labels": labels,
        "content_purged": bool(run.content_purged),
    }
    if run.content_purged:
        out.update(golden_thread=None, contribution=None, simulated_review=None)
        out["unlocated"]["items"] = []
    return out


def scope_fit_cell(fit: dict[str, Any] | None, lang: str) -> dict[str, Any]:
    """Scope fit for the multi-journal comparison."""
    r = render_journal_fit(fit, lang)
    if r.get("status") == "done" and r.get("fit") in FIT_RANK:
        return {"status": "done", "fit": r["fit"], "label": r["fit_label"], "rank": FIT_RANK[r["fit"]],
                "phrases": r.get("scope_phrases_matched") or []}  # fmt: skip
    return {"status": r.get("status"), "label": r.get("status_label"), "reason_label": r.get("reason_label"),
            "rank": len(FIT_RANK)}  # fmt: skip
