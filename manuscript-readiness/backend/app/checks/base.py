"""The common interface of every check module, and helpers to build issues."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.yaml_config import ConfigBundle
from app.models.issue import Certainty, EvidenceType, Issue, Location, Severity
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import first_words, quote_for_span


class CheckModule(ABC):
    """Every check implements run(manuscript, profile, settings) -> list[Issue]."""

    code: str = ""
    journal_dependent: bool = False

    @abstractmethod
    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        """Return the issues found. Must not raise for ordinary documents."""


def _longest_prefix(mapping: dict[str, Any], rule_code: str) -> Any:
    best_key = ""
    for key in mapping:
        if (rule_code == key or rule_code.startswith(key + ".")) and len(key) > len(best_key):
            best_key = key
    return mapping.get(best_key) if best_key else None


def severity_for(config: ConfigBundle, rule_code: str) -> Severity:
    """Severity of a rule code, from scoring.yaml (longest matching prefix)."""
    value = _longest_prefix(config.get("scoring", {}).get("severities", {}) or {}, rule_code)
    if value is None:
        raise KeyError(f"No severity configured for {rule_code}")
    return Severity(value)


def category_for(config: ConfigBundle, rule_code: str) -> str | None:
    """Score category of a rule code, from scoring.yaml (longest matching prefix)."""
    return _longest_prefix(config.get("scoring", {}).get("rule_categories", {}) or {}, rule_code)  # type: ignore[no-any-return]


def requirement_certainty(profile: JournalProfile | None, field: str) -> Certainty:
    """Confirmed when the requirement is High confidence or user-confirmed; otherwise Check."""
    if profile is None or profile.is_confident(field):
        return Certainty.CONFIRMED
    return Certainty.CHECK


def make_issue(
    module: str,
    rule_code: str,
    ms: Manuscript,
    settings: CheckSettings,
    *,
    par_index: int | None = None,
    start: int | None = None,
    end: int | None = None,
    quote: str | None = None,
    params: dict[str, Any] | None = None,
    certainty: Certainty = Certainty.CONFIRMED,
    message_key: str | None = None,
    profile: JournalProfile | None = None,
    profile_field: str | None = None,
    section: str | None = None,
    evidence: EvidenceType = EvidenceType.RULE,
) -> Issue:
    """Build an Issue with severity and category taken from configuration."""
    loc = Location(section=section)
    if par_index is not None and 0 <= par_index < len(ms.paragraphs):
        text = ms.paragraphs[par_index].text
        s = start if start is not None else 0
        e = end if end is not None else len(text)
        loc = Location(
            section=section or (sec.kind if (sec := ms.section_of(par_index)) else None),
            paragraph_index=par_index,
            char_start=s,
            char_end=e,
            quote=quote if quote is not None else (quote_for_span(text, s, e) if start is not None else first_words(text)),
        )
    provenance = None
    if profile is not None and profile_field:
        p = profile.provenance_for(profile_field)
        provenance = {
            "method": p.method,
            "url": p.url,
            "retrieved_at": p.retrieved_at.isoformat() if p.retrieved_at else None,
            "confidence": p.confidence,
            "confirmed_by_user": p.confirmed_by_user,
            "source_sentence": p.source_sentence,
        }
        # Section 6.4: a requirement of Medium or Low confidence (auto-extracted, from a database record or a
        # template) that the user has not confirmed gives "Check", never "Fail".
        if certainty == Certainty.CONFIRMED and not p.confirmed_by_user and p.confidence != "High":
            certainty = Certainty.CHECK
    return Issue(
        module=module,
        rule_code=rule_code,
        evidence_type=evidence,
        severity=severity_for(settings.config, rule_code),
        certainty=certainty,
        category=category_for(settings.config, rule_code),
        location=loc,
        message_key=message_key or rule_code,
        params=params or {},
        profile_field=profile_field,
        profile_provenance=provenance,
    )


def citation_spans(ms: Manuscript) -> dict[int, list[tuple[int, int]]]:
    """Character spans of citations per paragraph, so other checks can skip them."""
    spans: dict[int, list[tuple[int, int]]] = {}
    for c in ms.citations:
        spans.setdefault(c.par_index, []).append((c.start, c.end))
    return spans


def in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    """True if a position falls inside any span."""
    return any(a <= pos < b for a, b in spans)


def parse_note_issues(module: str, ms: Manuscript, settings: CheckSettings) -> list[Issue]:
    """Issues for what the file reader reported it could not do, for one module (LaTeX input: missing \\input
    files, a missing .bib file, undefined citation keys and labels)."""
    return [
        make_issue(module, f"{module}.{n.code}", ms, settings, par_index=n.par_index, params=dict(n.params))
        for n in ms.parse_notes
        if n.module == module
    ]
