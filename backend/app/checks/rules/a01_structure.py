"""A1 Structure detection findings."""

from __future__ import annotations

from app.checks.base import CheckModule, make_issue, parse_note_issues
from app.models.issue import Certainty, Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings


class StructureCheck(CheckModule):
    """Reports missing core elements, missing expected sections and low detection confidence."""

    code = "A01"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms, cfg = manuscript, settings.config
        issues: list[Issue] = []
        if not ms.title:
            issues.append(make_issue(self.code, "A01.no_title", ms, settings, section="title"))
        if not ms.has_kind("abstract"):
            issues.append(make_issue(self.code, "A01.no_abstract", ms, settings, section="abstract"))
        if not ms.has_kind("references"):
            issues.append(make_issue(self.code, "A01.no_references", ms, settings, section="references"))
        expected = (cfg.get("article_types", {}).get("expected_sections", {}) or {}).get(settings.article_type.value, [])
        for kind in expected:
            if kind in ("abstract", "references") or ms.has_kind(kind):
                continue
            issues.append(
                make_issue(
                    self.code,
                    "A01.expected_section_missing",
                    ms,
                    settings,
                    params={"section": kind},
                    certainty=Certainty.CHECK,
                    section=kind,
                )
            )
        body = [p for p in ms.paragraphs if p.part == "body"]
        main_sections = [s for s in ms.sections if s.kind not in ("title", "front_matter")]
        if main_sections and not any(p.heading_level and p.heading_level >= 1 for p in body):
            issues.append(make_issue(self.code, "A01.no_heading_styles", ms, settings))
        ai_labelled = [s for s in ms.sections if s.detected_by == "ai"]
        if ai_labelled:
            first = min((s.heading_par for s in ai_labelled if s.heading_par is not None), default=None)
            issues.append(
                make_issue(
                    self.code,
                    "A01.ai_headings",
                    ms,
                    settings,
                    certainty=Certainty.CHECK,
                    params={"count": len({s.heading_par for s in ai_labelled})},
                    par_index=first,
                )
            )
        low = float(cfg.get_path("thresholds:structure.low_confidence", 0.6))
        if ms.structure_confidence < low and not ai_labelled:
            issues.append(
                make_issue(
                    self.code,
                    "A01.low_confidence",
                    ms,
                    settings,
                    certainty=Certainty.CHECK,
                    params={"confidence": round(ms.structure_confidence * 100)},
                )
            )
        return issues + parse_note_issues(self.code, ms, settings)
