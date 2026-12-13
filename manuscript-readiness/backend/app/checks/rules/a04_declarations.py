"""A4 Required sections and declarations from the journal profile."""

from __future__ import annotations

import re
from typing import Any

from app.checks.base import CheckModule, make_issue, requirement_certainty
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import normalise


def normalise_kind(value: str, aliases: dict[str, list[str]]) -> str:
    """Map a free-text requirement ('Conflict of interest') to a section kind."""
    norm = normalise(value).replace(" ", "_")
    for kind, names in aliases.items():
        if norm == kind or norm in {normalise(n).replace(" ", "_") for n in names}:
            return kind
    return norm


NO_PARTICIPANT_TYPES = {"conceptual", "systematic_review", "bibliometric"}
NOT_DATA_COLLECTION = (
    "abstract",
    "keywords",
    "highlights",
    "literature_review",
    "discussion",
    "conclusion",
    "references",
    "appendix",
    "title",
    "front_matter",
)


def human_participants(ms: Manuscript, cfg: dict[str, Any], article_type: str | None = None) -> bool:
    """True when the methods describe surveys, interviews or other human participants.

    Only the methodology section counts when there is one. Without it, the body text is used, leaving out the
    sections where studies are only discussed or proposed (literature review, discussion, conclusion), and article
    types that do not collect data from people (conceptual, systematic review, bibliometric) count as False.
    """
    terms = cfg.get("human_participant_terms") or []
    if ms.has_kind("methodology"):
        text = ms.text_of("methodology")
    elif article_type in NO_PARTICIPANT_TYPES:
        return False
    else:
        skip = ms.excluded_pars(NOT_DATA_COLLECTION)
        text = "\n".join(p.text for p in ms.paragraphs if p.part == "body" and p.index not in skip)
    return any(re.search(rf"\b{t}\b", text, re.IGNORECASE) for t in terms)


def back_matter_pars(ms: Manuscript, declaration_kinds: set[str]) -> list[int]:
    """Paragraphs where declarations usually sit: title page, end matter, footnotes."""
    end_kinds = {"conclusion", "references", "appendix", "acknowledgements", "declarations"} | declaration_kinds
    starts = [s.start_par if s.heading_par is None else s.heading_par for s in ms.sections if s.kind in end_kinds]
    start = min(starts) if starts else len(ms.paragraphs)
    front = ms.excluded_pars(("title", "front_matter"))
    return sorted(
        {p.index for p in ms.paragraphs if p.index >= start or p.index in front or p.part in ("footnote", "endnote")}
    )


def declaration_present(ms: Manuscript, kind: str, cfg: dict[str, Any], pars: list[int]) -> bool:
    """A heading of that kind, or a matching statement in the back matter."""
    if ms.has_kind(kind):
        return True
    for pattern in (cfg.get("patterns") or {}).get(kind, []):
        rx = re.compile(pattern, re.IGNORECASE)
        if any(rx.search(ms.paragraphs[i].text) for i in pars):
            return True
    return False


class DeclarationsCheck(CheckModule):
    """Funding, conflict of interest, data availability, ethics, consent, CRediT, acknowledgements, AI use."""

    code = "A04"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if profile is None:
            return []
        ms, issues = manuscript, []
        dcfg = settings.config.get("declarations", {})
        aliases = dcfg.get("aliases") or {}
        decl_kinds = set(settings.config["headings"].get("declaration_kinds") or [])
        pars = back_matter_pars(ms, decl_kinds)
        human = human_participants(ms, dcfg, settings.article_type.value)
        cert = requirement_certainty(profile, "required_declarations")
        for raw in profile.required_declarations:
            kind = normalise_kind(raw, aliases)
            if kind in ("ethics_approval", "informed_consent") and not human:
                continue
            if declaration_present(ms, kind, dcfg, pars):
                continue
            issues.append(
                make_issue(
                    self.code,
                    f"A04.declaration_missing.{kind}",
                    ms,
                    settings,
                    message_key="A04.declaration_missing",
                    profile=profile,
                    profile_field="required_declarations",
                    certainty=cert,
                    params={"section": kind},
                    section=kind,
                )
            )
        scert = requirement_certainty(profile, "required_sections")
        for raw in profile.required_sections:
            kind = normalise_kind(raw, aliases)
            if ms.has_kind(kind) or (kind in decl_kinds and declaration_present(ms, kind, dcfg, pars)):
                continue
            issues.append(
                make_issue(
                    self.code,
                    "A04.section_missing",
                    ms,
                    settings,
                    profile=profile,
                    profile_field="required_sections",
                    certainty=scert,
                    params={"section": kind},
                    section=kind,
                )
            )
        return issues
