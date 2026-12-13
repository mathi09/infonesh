"""Shared machinery of the AI review modules (Section 5 C).

Each module:
1. selects the manuscript text it needs (whole manuscript or some sections; the reference list is never sent),
2. renders its versioned prompt with the rubric from rubrics.yaml,
3. asks the AI provider for JSON that matches its Pydantic schema (the provider retries once on invalid output),
4. checks every quote against the manuscript (integrity rule 2) and turns findings into Issues with evidence type AI.

Modules implement the common interface run(manuscript, profile, settings) -> list[Issue]. The pipeline calls
review() instead, which also returns the module's extra output (Golden Thread matrix, journal fit, simulated
reviews) and the usage of each AI call.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel

from app.ai.base import AIError, AIProvider, AIResult
from app.ai.providers import Prompt, load_prompt
from app.checks.ai.quotes import QuoteMatch, clean_quote, locate_quote
from app.checks.ai.schemas import AIFinding, FindingsOutput
from app.checks.base import CheckModule, category_for
from app.core.logging import get_logger
from app.models.issue import MAX_QUOTE_WORDS, Certainty, EvidenceType, Issue, Location, Severity
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import count_words

log = get_logger(__name__)

SEVERITY_ORDER = {"Suggestion": 0, "Minor": 1, "Major": 2, "Critical": 3}
LANGUAGE_NAMES = {"en": "English", "ms": "Bahasa Melayu"}
COMMON_PROMPT = ("ai_common", "v1")
NOT_SENT_KINDS = ("references",)


@dataclass
class AICall:
    """Usage of one AI request (metadata only, never content)."""

    module: str
    prompt: Prompt
    result: AIResult[Any] | None
    error_key: str | None = None


@dataclass
class ModuleOutcome:
    """What one AI module produced for one run (or one journal, for C10)."""

    code: str
    status: str  # done | failed | not_applicable | not_checked
    issues: list[Issue] = field(default_factory=list)
    artifact: dict[str, Any] | None = None
    calls: list[AICall] = field(default_factory=list)
    discarded: list[dict[str, Any]] = field(default_factory=list)
    error_key: str | None = None
    target_key: str | None = None


def ai_config(settings: CheckSettings) -> dict[str, Any]:
    return settings.config.get("ai_review", {}) or {}


def rubric_for(settings: CheckSettings, code: str) -> dict[str, Any]:
    return (settings.config.get("rubrics", {}) or {}).get(code, {}) or {}


def applies_to(rubric: dict[str, Any], article_type: str) -> bool:
    scope = rubric.get("applies_to", "all")
    return scope == "all" or article_type in (scope or [])


def criteria_for(rubric: dict[str, Any], article_type: str) -> list[dict[str, Any]]:
    """Criteria that apply to the article type, in rubric order."""
    out = []
    for c in rubric.get("criteria", []) or []:
        types = c.get("article_types")
        if not types or article_type in types:
            out.append(c)
    return out


def render_rubric(criteria: list[dict[str, Any]], lang: str) -> str:
    """Criteria as lines for the prompt: id, weight and the guiding question in the report language."""
    lines = []
    for c in criteria:
        question = c.get(lang) or c.get("en") or ""
        lines.append(f"- {c['id']} (weight {c.get('weight', 1)}): {question}")
    return "\n".join(lines)


def _heading_line(text: str) -> str:
    return f"## {text.strip()}"


def manuscript_text(ms: Manuscript, kinds: list[str] | str, max_words: int) -> tuple[str, str, list[int], bool]:
    """Text for the prompt, the scope label, the paragraph indices sent, and whether the text was cut.

    `kinds` is "full" or a list of section kinds; "title" adds the title. Headings are marked with "## ". When none
    of the requested sections was detected, the whole manuscript is sent instead, with a note.
    """
    skip: set[int] = ms.excluded_pars(NOT_SENT_KINDS)
    headings = {s.heading_par for s in ms.sections if s.heading_par is not None}
    wanted: list[int]
    scope: str
    if kinds == "full":
        wanted = [p.index for p in ms.paragraphs if p.index not in skip]
        scope = "whole manuscript (reference list left out)"
    else:
        sel: set[int] = set()
        found = []
        for kind in kinds:
            if kind == "title":
                continue
            secs = ms.sections_of_kind(kind)
            if secs:
                found.append(kind)
            for s in secs:
                if s.heading_par is not None:
                    sel.add(s.heading_par)
                sel.update(range(s.start_par, s.end_par))
        if not found:
            wanted = [p.index for p in ms.paragraphs if p.index not in skip]
            scope = "whole manuscript, because these sections were not detected: " + ", ".join(
                k for k in kinds if k != "title"
            )
        else:
            wanted = sorted(i for i in sel if i not in skip)
            missing = [k for k in kinds if k != "title" and k not in found]
            scope = "sections: " + ", ".join(found)
            if missing:
                scope += "; not detected: " + ", ".join(missing)
    lines: list[str] = []
    if ms.title and (kinds == "full" or "title" in kinds):
        lines.append(f"Title: {ms.title}")
    words = 0
    cut = False
    sent: list[int] = []
    for i in wanted:
        p = ms.paragraphs[i]
        if not p.text.strip():
            continue
        n = count_words(p.text)
        if words + n > max_words:
            cut = True
            break
        words += n
        sent.append(i)
        lines.append(_heading_line(p.text) if (i in headings or p.heading_level) else p.text)
    if cut:
        scope += f"; cut after {max_words} words"
    return "\n\n".join(lines), scope, sent, cut


def cap_severity(value: str, ceiling: str) -> Severity:
    v = value if value in SEVERITY_ORDER else "Minor"
    if SEVERITY_ORDER[v] > SEVERITY_ORDER.get(ceiling, 2):
        v = ceiling
    return Severity(v)


def exact_quote(ms: Manuscript, m: QuoteMatch) -> str:
    """The manuscript's own text at the matched span, cut to 30 words."""
    text = ms.paragraphs[m.par_index].text[m.start : m.end].strip()
    words = text.split()
    return " ".join(words[:MAX_QUOTE_WORDS])


class QuoteChecker:
    """Locates quotes for one module and remembers what was discarded."""

    def __init__(self, ms: Manuscript, settings: CheckSettings, prefer: list[int]):
        cfg = ai_config(settings)
        self.ms = ms
        self.threshold = float(cfg.get("quote_match_threshold", 90))
        self.min_chars = int(cfg.get("min_quote_characters", 12))
        self.prefer = prefer

    def find(self, quote: str) -> QuoteMatch | None:
        if not quote or not quote.strip():
            return None
        return locate_quote(self.ms, quote, self.threshold, self.min_chars, self.prefer)

    def verified(self, quote: str) -> tuple[str, int | None, bool]:
        """(quote to show, paragraph index, found). A quote that is not found is returned cleaned, unverified."""
        m = self.find(quote)
        if m is None:
            return clean_quote(quote), None, False
        return exact_quote(self.ms, m), m.par_index, True


class AIReviewModule(CheckModule):
    """Base class of C1 to C13."""

    code: ClassVar[str] = ""
    prompt_name: ClassVar[str] = ""
    prompt_version: ClassVar[str] = "v1"
    schema: ClassVar[type[BaseModel]] = FindingsOutput
    shared_text: ClassVar[bool] = False  # True when the module reads the whole manuscript (cacheable prefix)

    # ---- hooks for subclasses ---------------------------------------------------------------------------------
    def text_kinds(self, settings: CheckSettings) -> list[str] | str:
        return rubric_for(settings, self.code).get("text", "full")  # type: ignore[no-any-return]

    def extra_values(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> dict[str, str]:
        return {}

    def skip_reason(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> str | None:
        """An i18n key when the module does not apply; None to run."""
        if not applies_to(rubric_for(settings, self.code), settings.article_type.value):
            return "ai.not_applicable_article_type"
        return None

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        return None

    def target_key(self, profile: JournalProfile | None) -> str | None:
        return None

    # ---- the common flow ----------------------------------------------------------------------------------------
    def prompts(self) -> tuple[Prompt, Prompt]:
        return load_prompt(*COMMON_PROMPT), load_prompt(self.prompt_name, self.prompt_version)

    def prompt_id(self) -> str:
        return f"{self.prompt_name}/{self.prompt_version}+{'/'.join(COMMON_PROMPT)}"

    def build_request(
        self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings
    ) -> tuple[str, str, str, list[int], str]:
        """(cached_prefix, system, user, paragraphs sent, scope) for this module."""
        cfg = ai_config(settings)
        common, own = self.prompts()
        text, scope, sent, _cut = manuscript_text(ms, self.text_kinds(settings), int(cfg.get("max_text_words", 60000)))
        lang = settings.report_language
        values = {
            "article_type": settings.article_type.value.replace("_", " "),
            "manuscript_language": LANGUAGE_NAMES.get(settings.manuscript_language, settings.manuscript_language),
            "report_language": LANGUAGE_NAMES.get(lang, lang),
            "text_scope": scope,
            "manuscript_text": text,
        }
        c_system, c_user = common.render(**values)
        prefix = f"{c_system}\n\n{c_user}"
        criteria = criteria_for(rubric_for(settings, self.code), settings.article_type.value)
        own_values = {
            "rubric": render_rubric(criteria, lang),
            "max_findings": str(int(cfg.get("max_findings_per_module", 8))),
            **self.extra_values(ms, profile, settings),
        }
        system, user = own.render(**own_values)
        return prefix, system, user, sent, scope

    def review(
        self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings, provider: AIProvider
    ) -> ModuleOutcome:
        """Run the module once. Never raises for provider problems: the outcome carries the error key."""
        key = self.target_key(profile)
        reason = self.skip_reason(ms, profile, settings)
        if reason:
            status = "not_applicable" if reason.startswith("ai.not_applicable") else "not_checked"
            return ModuleOutcome(self.code, status, error_key=reason, target_key=key)
        prefix, system, user, sent, _scope = self.build_request(ms, profile, settings)
        prompt = Prompt(self.prompt_name, self.prompt_id().split("/", 1)[1], "", "")  # for the usage log
        try:
            if self.shared_text:
                result = provider.complete_json(system, user, self.schema, cached_prefix=prefix)
            else:
                result = provider.complete_json(f"{prefix}\n\n{system}", user, self.schema)
        except AIError as exc:
            log.warning("AI module %s failed: %s", self.code, exc.key)
            return ModuleOutcome(
                self.code, "failed", calls=[AICall(self.code, prompt, None, exc.key)], error_key=exc.key, target_key=key
            )
        checker = QuoteChecker(ms, settings, sent)
        outcome = ModuleOutcome(self.code, "done", calls=[AICall(self.code, prompt, result)], target_key=key)
        findings: list[AIFinding] = list(getattr(result.data, "findings", []) or [])
        for f in findings[: int(ai_config(settings).get("max_findings_per_module", 8))]:
            issue = self.finding_to_issue(f, ms, settings, checker, outcome)
            if issue is not None:
                outcome.issues.append(issue)
        outcome.artifact = self.build_artifact(result.data, ms, checker, settings)
        return outcome

    def finding_to_issue(
        self, f: AIFinding, ms: Manuscript, settings: CheckSettings, checker: QuoteChecker, outcome: ModuleOutcome
    ) -> Issue | None:
        """Turn one finding into an Issue after checking its quote. None when it is discarded."""
        cfg = ai_config(settings)
        rubric = rubric_for(settings, self.code)
        known = {c["id"]: c for c in rubric.get("criteria", []) or []}
        crit = known.get(f.criterion)
        crit_id = f.criterion if crit else "other"
        rule_code = f"{self.code}.{crit_id}"
        rewrite = (f.suggested_rewrite or "").strip()
        rewrite_dropped = bool(rewrite) and count_words(rewrite) > int(cfg.get("max_rewrite_words", 80))
        if rewrite_dropped:
            rewrite = ""
        match = checker.find(f.quote)
        severity = cap_severity(f.severity, str(cfg.get("severity_ceiling", "Major")))
        params: dict[str, Any] = {
            "criterion": crit_id,
            "criterion_label": {
                "en": (crit or {}).get("en", ""),
                "ms": (crit or {}).get("ms", ""),
            },
            "module_label": rubric.get("name") or {},
            "problem": f.problem.strip(),
            "why": f.why_it_matters.strip(),
            "fix": f.suggested_fix.strip(),
            "suggested_rewrite": rewrite,
            "criterion_weight": float((crit or {}).get("weight", 1.0)),
        }
        if match is None:
            record = {
                "module": self.code,
                "criterion": crit_id,
                "severity": severity.value,
                "quote": clean_quote(f.quote),
                "problem": f.problem.strip(),
                "mode": str(cfg.get("unlocated_quote", "unverified")),
            }
            outcome.discarded.append(record)
            log.info("AI finding quote not found: module %s, criterion %s, mode %s", self.code, crit_id, record["mode"])
            if record["mode"] == "discard":
                return None
            location = Location(quote=clean_quote(f.quote))
            certainty = Certainty.UNVERIFIED
        else:
            sec = ms.section_of(match.par_index)
            location = Location(
                section=sec.kind if sec else None,
                paragraph_index=match.par_index,
                char_start=match.start,
                char_end=match.end,
                quote=exact_quote(ms, match),
            )
            params["match_score"] = match.score
            certainty = Certainty.CONFIRMED
        return Issue(
            module=self.code,
            rule_code=rule_code,
            evidence_type=EvidenceType.AI,
            severity=severity,
            certainty=certainty,
            category=category_for(settings.config, rule_code),
            location=location,
            message_key="ai.finding",
            params=params,
            prompt_version=self.prompt_id(),
        )

    # ---- CheckModule interface ------------------------------------------------------------------------------
    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        """The common interface. Uses the provider in settings.ai_provider; without one, returns no issues."""
        provider = getattr(settings, "ai_provider", None)
        if provider is None:
            return []
        outcome = self.review(manuscript, profile, settings, provider)
        return outcome.issues


def copy_issues(issues: list[Issue]) -> list[Issue]:
    """Fresh copies (new ids) of run-level issues, one set per journal."""
    return [i.model_copy(update={"id": uuid.uuid4().hex}, deep=True) for i in issues]
