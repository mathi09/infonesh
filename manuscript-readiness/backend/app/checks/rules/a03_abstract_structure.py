"""A3 Structured abstract: every required heading present and in order."""

from __future__ import annotations

import re
from itertools import pairwise

from app.checks.base import CheckModule, make_issue, requirement_certainty
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings


def find_heading(ms: Manuscript, heading: str, pars: list[int]) -> tuple[int, int, int] | None:
    """Locate a structured-abstract heading. Returns (par_index, start, end)."""
    pattern = re.compile(rf"(?:^|(?<=[.;!?]\s))\s*({re.escape(heading)})\s*(?::|\u2013|\u2014|-|\.)", re.IGNORECASE)
    for i in pars:
        text = ms.paragraphs[i].text
        if text.strip().lower().rstrip(":.") == heading.lower():
            s = text.lower().index(heading.lower())
            return i, s, s + len(heading)
        m = pattern.search(text)
        if m:
            return i, m.start(1), m.end(1)
    return None


class AbstractStructureCheck(CheckModule):
    """Runs only when the journal requires a structured abstract."""

    code = "A03"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if profile is None or not profile.abstract.structured or not manuscript.has_kind("abstract"):
            return []
        ms = manuscript
        required = [h for h in profile.abstract.required_headings if h.strip()]
        pars = sorted({i for s in ms.sections_of_kind("abstract") for i in range(s.start_par, s.end_par)})
        cert = requirement_certainty(profile, "abstract.structured")
        if not required or not pars:
            return []
        found = {h: find_heading(ms, h, pars) for h in required}
        if not any(found.values()):
            return [
                make_issue(
                    self.code,
                    "A03.structured_abstract_missing",
                    ms,
                    settings,
                    par_index=pars[0],
                    profile=profile,
                    profile_field="abstract.structured",
                    certainty=cert,
                    params={"headings": required},
                )
            ]
        issues: list[Issue] = []
        for h in required:
            if found[h] is None:
                issues.append(
                    make_issue(
                        self.code,
                        "A03.heading_missing",
                        ms,
                        settings,
                        par_index=pars[0],
                        profile=profile,
                        profile_field="abstract.required_headings",
                        certainty=cert,
                        params={"heading": h},
                    )
                )
        present = [(h, found[h]) for h in required if found[h] is not None]
        for (prev_h, prev), (h, cur) in pairwise(present):
            assert prev is not None and cur is not None
            if (cur[0], cur[1]) < (prev[0], prev[1]):
                issues.append(
                    make_issue(
                        self.code,
                        "A03.heading_order",
                        ms,
                        settings,
                        par_index=cur[0],
                        start=cur[1],
                        end=cur[2],
                        profile=profile,
                        profile_field="abstract.required_headings",
                        certainty=cert,
                        params={"heading": h, "expected_after": prev_h},
                    )
                )
        return issues
