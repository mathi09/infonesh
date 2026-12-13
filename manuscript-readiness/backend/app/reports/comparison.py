"""Multi-journal comparison (Section 8): one row per journal, sorted by fewest changes needed.

This ranks preparation effort and scope fit, not the chance of acceptance. Scope fit comes from AI module C10;
it breaks ties between journals that need the same number of changes.
Changes come from the rule-based compliance results; requirements of Medium or Low confidence give
"check" changes, which count for less effort and are labelled as needing confirmation.
"""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.compliance import compliance_counts
from app.core.i18n import has_key, t
from app.core.yaml_config import ConfigBundle, load_config
from app.models.orm import IssueRecord, JournalProfileVersion, ReviewRun, RunTarget
from app.models.profile import JournalProfile
from app.reports.ai_section import scope_fit_cell
from app.reports.builder import render_indexing
from app.workers.pipeline import record_to_issue


def _changes_for(row: dict[str, Any], issues: dict[str, Any], profile: JournalProfile) -> list[dict[str, Any]]:
    """Specific changes for one failed or uncertain requirement."""
    req = row["requirement"]
    matched = [issues[i] for i in row.get("issue_ids") or [] if i in issues]
    codes = {i.rule_code for i in matched}
    out: list[dict[str, Any]] = []

    def add(key: str, **params: Any) -> None:
        out.append({"key": key, "params": params})

    if req == "word_limit":
        for i in matched:
            if i.rule_code == "A02.total_over_max":
                add("cut_words", n=int(i.params.get("over") or i.params.get("over_high") or 0), limit=i.params.get("limit"))
            elif i.rule_code == "A02.total_under_min":
                lim = i.params.get("limit") or 0
                add("add_words", n=max(int(lim) - int(i.params.get("count_high") or 0), 0), limit=lim)
    elif req == "abstract_length":
        add(
            "shorten_abstract",
            n=next((int(i.params.get("over") or 0) for i in matched), 0),
            limit=profile.abstract.max_words,
        )
    elif req == "structured_abstract":
        add("convert_structured_abstract" if "A03.structured_abstract_missing" in codes else "fix_abstract_headings")
    elif req == "title_length":
        add("shorten_title")
    elif req == "keywords":
        add("adjust_keywords", min=profile.keywords.min, max=profile.keywords.max)
    elif req == "highlights":
        add("add_highlights" if "A02.highlights_missing" in codes else "fix_highlights")
    elif req == "graphical_abstract":
        add("add_graphical_abstract")
    elif req == "required_declarations":
        for i in matched:
            add("add_declaration", name=i.params.get("section"))
    elif req == "required_sections":
        for i in matched:
            add("add_section", name=i.params.get("section"))
    elif req == "citation_type":
        found = next((i.params.get("found") for i in matched), None)
        add("change_citation_type", found=found, expected=profile.citation_type)
    elif req == "reference_style":
        add("follow_reference_style", style=profile.reference_style)
    elif req == "spelling":
        add("change_spelling", to=profile.spelling)
    elif req == "blind_review":
        add("anonymise")
    if not out:
        add("fix_requirement", requirement=req)
    return out


LABEL_NAMESPACES = {"name": "sections", "found": "citation_styles", "expected": "citation_styles_expected",
                    "requirement": "requirements"}  # fmt: skip


def change_label(key: str, params: dict[str, Any], lang: str) -> str:
    """The change in words, e.g. "Cut at least 1,850 words (limit 8,000)"."""
    shown: dict[str, Any] = {}
    for k, v in params.items():
        ns = LABEL_NAMESPACES.get(k)
        if v is None:
            shown[k] = t("report.not_provided", lang)
        elif ns and isinstance(v, str) and has_key(f"{ns}.{v}", lang):
            shown[k] = t(f"{ns}.{v}", lang)
        elif isinstance(v, int) and not isinstance(v, bool):
            shown[k] = f"{v:,}"
        else:
            shown[k] = v
    return t(f"comparison.change.{key}", lang, **shown)


def _points(change: dict[str, Any], cfg: dict[str, Any]) -> float:
    spec = (cfg.get("points") or {}).get(change["key"], 1)
    if isinstance(spec, dict):
        n = int(change["params"].get("n") or 0)
        pts = min(float(spec.get("max", 4)), math.ceil(n / max(int(spec.get("per_words", 500)), 1))) if n else 1.0
    else:
        pts = float(spec)
    return pts * (float(cfg.get("check_factor", 0.5)) if change["certainty"] == "check" else 1.0)


def effort_level(points: float, cfg: dict[str, Any]) -> str:
    if points <= float(cfg.get("low_max", 2)):
        return "Low"
    if points <= float(cfg.get("medium_max", 5)):
        return "Medium"
    return "High"


def build_comparison(db: Session, run: ReviewRun, lang: str, config: ConfigBundle | None = None) -> dict[str, Any]:
    """Comparison rows for every journal in a run, fewest changes first."""
    config = config or load_config()
    cfg = config.get_path("comparison:effort", {}) or {}
    rows: list[dict[str, Any]] = []
    targets = list(db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)))
    for tg in targets:
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        if ver is None:
            continue
        profile = JournalProfile.model_validate(ver.data)
        issues = {r.id: record_to_issue(r) for r in db.scalars(select(IssueRecord).where(IssueRecord.target_id == tg.id))}
        changes: list[dict[str, Any]] = []
        for row in tg.compliance or []:
            if row["result"] not in ("fail", "check"):
                continue
            for ch in _changes_for(row, issues, profile):
                ch["certainty"] = "required" if row["result"] == "fail" else "check"
                ch["requirement"] = row["requirement"]
                ch["label"] = change_label(ch["key"], ch["params"], lang)
                changes.append(ch)
        points = sum(_points(c, cfg) for c in changes)
        level = effort_level(points, cfg) if changes else "Low"
        indexing = render_indexing(profile, lang)
        rows.append(
            {
                "target_id": tg.id,
                "journal_name": profile.journal_name,
                "publisher": profile.publisher,
                "profile_id": ver.profile_id,
                "profile_version": ver.version_no,
                "overall_score": tg.overall_score,
                "indexing": indexing["checks"],
                "metrics": [m.model_dump(mode="json") for m in profile.metrics],
                "warnings": indexing["warnings"],
                "open_access": profile.open_access.model_dump(mode="json"),
                "scope_fit": scope_fit_cell(tg.journal_fit, lang),
                "compliance_counts": compliance_counts(tg.compliance or []),
                "changes": changes,
                "changes_required": sum(1 for c in changes if c["certainty"] == "required"),
                "changes_to_check": sum(1 for c in changes if c["certainty"] == "check"),
                "effort_points": round(points, 1),
                "effort": level,
                "effort_label": t(f"comparison.effort.{level}", lang),
                "last_verified_date": profile.last_verified_date.isoformat() if profile.last_verified_date else None,
            }
        )
    rows.sort(key=lambda r: (len(r["changes"]), r["effort_points"], r["scope_fit"]["rank"], r["journal_name"].lower()))
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return {
        "run_id": run.id,
        "journals": rows,
        "notice": t("comparison.notice", lang),
        "effort_explanation": t(
            "comparison.effort_explanation",
            lang,
            low=cfg.get("low_max", 2),
            medium=cfg.get("medium_max", 5),
            factor=cfg.get("check_factor", 0.5),
        ),
    }
