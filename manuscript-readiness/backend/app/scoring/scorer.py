"""Submission Readiness Score (heuristic, not an acceptance probability). Weights live in scoring.yaml."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from app.core.yaml_config import ConfigBundle
from app.models.issue import Issue, IssueStatus


def category_statuses(config: ConfigBundle, modules_done: set[str] | None) -> dict[str, str]:
    """Status of each category for this run: a category that needs AI modules which did not run is not scored."""
    sc = config["scoring"]
    status: dict[str, str] = dict(sc["category_status"])
    done = modules_done or set()
    for cat, req in (sc.get("category_requires") or {}).items():
        if status.get(cat) == "scored" and not done.intersection(req.get("modules") or []):
            status[cat] = str(req.get("if_not_run", "not_checked"))
    return status


def score_issues(issues: list[Issue], config: ConfigBundle, modules_done: set[str] | None = None) -> dict[str, Any]:
    """Category scores and the overall score. Ignored and Fixed issues do not deduct.

    `modules_done` lists the AI modules that completed for this journal; categories that depend only on AI modules
    are left out of the overall score when none of their modules ran (see category_requires in scoring.yaml).
    An AI finding's deduction is multiplied by its rubric criterion's weight.
    """
    sc = config["scoring"]
    weights: dict[str, float] = sc["weights"]
    deductions: dict[str, float] = sc["deductions"]
    factors: dict[str, float] = sc["certainty_factor"]
    cap = int(sc.get("max_counted_per_rule_code", 3))
    status = category_statuses(config, modules_done)

    remaining = {c: 100.0 for c in weights}
    counted: Counter[tuple[str, str]] = Counter()
    per_cat_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for i in issues:
        if i.status != IssueStatus.OPEN or i.category not in remaining:
            continue
        per_cat_counts[i.category][i.severity.value] += 1
        key = (i.category, i.rule_code)
        if counted[key] >= cap:
            continue
        counted[key] += 1
        weight = float(i.params.get("criterion_weight", 1.0) or 0.0) if "criterion_weight" in i.params else 1.0
        remaining[i.category] -= deductions[i.severity.value] * factors[i.certainty.value] * weight

    categories = []
    for cat, weight in weights.items():
        st = status.get(cat, "not_available")
        value = None if st == "not_available" else round(max(0.0, remaining[cat]), 1)
        categories.append(
            {"category": cat, "weight": weight, "status": st, "score": value, "open_issues": dict(per_cat_counts[cat])}
        )
    scored = [c for c in categories if c["status"] == "scored"]
    total_w = sum(c["weight"] for c in scored)
    overall = round(sum(c["score"] * c["weight"] for c in scored) / total_w, 1) if total_w else None
    return {
        "overall": overall,
        "categories": categories,
        "included_categories": [c["category"] for c in scored],
        "method": {
            "deductions": deductions,
            "certainty_factor": factors,
            "max_counted_per_rule_code": cap,
            "weights": weights,
        },
    }
