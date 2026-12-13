"""A7 Reference statistics. Statistics only, unless thresholds are set in thresholds.yaml."""

from __future__ import annotations

from app.analysis.reference_stats import compute_reference_stats
from app.checks.base import CheckModule, make_issue
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings


class ReferenceStatsCheck(CheckModule):
    """Raises issues only for thresholds the Master Admin has configured (all off by default)."""

    code = "A07"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if not manuscript.references:
            return []
        stats = compute_reference_stats(manuscript, profile, settings)
        th = settings.config.get_path("thresholds:reference_stats.issue_thresholds", {}) or {}
        issues: list[Issue] = []
        for n, key in (("5", "min_pct_last_5_years"), ("10", "min_pct_last_10_years")):
            limit = th.get(key)
            pct = stats["recent"].get(n, {}).get("pct")
            if limit is not None and pct is not None and pct < float(limit):
                issues.append(
                    make_issue(
                        "A07",
                        f"A07.low_recent_{n}",
                        manuscript,
                        settings,
                        section="references",
                        message_key="A07.low_recent",
                        params={"pct": pct, "limit": limit, "years": n},
                    )
                )
        if th.get("min_total") is not None and stats["total"] < int(th["min_total"]):
            issues.append(
                make_issue(
                    "A07",
                    "A07.too_few_references",
                    manuscript,
                    settings,
                    section="references",
                    params={"count": stats["total"], "limit": th["min_total"]},
                )
            )
        sc = stats.get("self_citations")
        if (
            th.get("max_self_citation_pct") is not None
            and sc
            and sc["pct"] is not None
            and sc["pct"] > float(th["max_self_citation_pct"])
        ):
            issues.append(
                make_issue(
                    "A07",
                    "A07.high_self_citation",
                    manuscript,
                    settings,
                    section="references",
                    params={"pct": sc["pct"], "limit": th["max_self_citation_pct"]},
                )
            )
        return issues
