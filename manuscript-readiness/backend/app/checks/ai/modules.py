"""AI review modules C1 to C13 (Section 5 C). Shared behaviour is in base.py; this file holds what differs."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import BaseModel

from app.checks.ai.base import AIReviewModule, QuoteChecker, ai_config
from app.checks.ai.quotes import text_contains
from app.checks.ai.schemas import (
    ContributionOutput,
    GoldenThreadOutput,
    JournalFitOutput,
    ReviewComment,
    ReviewerReport,
    SimulatedReviewOutput,
)
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

MAX_THREAD_ROWS = 6
MAX_REVIEW_COMMENTS = 5


# ---- method checklists (C5, C6) -----------------------------------------------------------------------------------


def select_checklists(ms: Manuscript, settings: CheckSettings) -> list[tuple[str, dict[str, Any]]]:
    """Checklists that apply: by article type, and by words found in the methodology and results."""
    lists: dict[str, Any] = settings.config.get("method_checklists", {}) or {}
    article_type = settings.article_type.value
    text = f"{ms.text_of('methodology')}\n{ms.text_of('results')}".lower()
    if not text.strip():
        text = "\n".join(p.text for p in ms.paragraphs).lower()
    out = []
    for key, cl in lists.items():
        types = cl.get("article_types") or []
        if article_type not in types:
            continue
        own_type = types == [article_type]  # for example PRISMA for a systematic review
        if own_type or any(str(word).lower() in text for word in cl.get("detect") or []):
            out.append((key, cl))
    return out


def render_checklists(checklists: list[tuple[str, dict[str, Any]]], lang: str) -> str:
    if not checklists:
        return "No specific method checklist applies. Use the general criteria above."
    blocks = []
    for _key, cl in checklists:
        name = (cl.get("name") or {}).get(lang) or (cl.get("name") or {}).get("en", _key)
        items = "\n".join(f"  - {it['id']}: {it.get(lang) or it.get('en')}" for it in cl.get("items") or [])
        blocks.append(f"{name}:\n{items}")
    return "\n".join(blocks)


# ---- section modules -------------------------------------------------------------------------------------------


class TitleReview(AIReviewModule):
    code = "C1"
    prompt_name = "c01_title"


class AbstractReview(AIReviewModule):
    code = "C2"
    prompt_name = "c02_abstract"


class IntroductionReview(AIReviewModule):
    code = "C3"
    prompt_name = "c03_introduction"


class LiteratureReview(AIReviewModule):
    code = "C4"
    prompt_name = "c04_literature"


class _MethodChecklistMixin(AIReviewModule):
    def extra_values(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> dict[str, str]:
        return {"method_checklist": render_checklists(select_checklists(ms, settings), settings.report_language)}

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        return {"checklists": [key for key, _ in select_checklists(ms, settings)]}


class MethodologyReview(_MethodChecklistMixin):
    code = "C5"
    prompt_name = "c05_methodology"


class ResultsReview(_MethodChecklistMixin):
    code = "C6"
    prompt_name = "c06_results"


class DiscussionReview(AIReviewModule):
    code = "C7"
    prompt_name = "c07_discussion"


class ConclusionReview(AIReviewModule):
    code = "C8"
    prompt_name = "c08_conclusion"


class LanguageReview(AIReviewModule):
    code = "C12"
    prompt_name = "c12_language"
    shared_text = True


# ---- C9 Golden Thread -------------------------------------------------------------------------------------------


class GoldenThreadReview(AIReviewModule):
    code = "C9"
    prompt_name = "c09_golden_thread"
    schema: ClassVar[type[BaseModel]] = GoldenThreadOutput
    shared_text = True

    def stages(self, settings: CheckSettings) -> list[str]:
        return list(ai_config(settings).get("golden_thread", {}).get("stages") or [])

    def extra_values(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> dict[str, str]:
        return {"stages": ", ".join(self.stages(settings))}

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        assert isinstance(data, GoldenThreadOutput)
        stages = self.stages(settings)
        rows = []
        for row in data.rows[:MAX_THREAD_ROWS]:
            by_stage = {c.stage: c for c in row.cells}
            cells = []
            for pos, stage in enumerate(stages):
                c = by_stage.get(stage)  # type: ignore[call-overload]
                last = pos == len(stages) - 1
                if c is None:
                    cells.append(
                        {"stage": stage, "status": "not_assessed", "summary": "", "quote": "", "quote_unverified": False,
                         "par_index": None, "link_to_next": "none", "note": ""}
                    )  # fmt: skip
                    continue
                quote, par, found = checker.verified(c.quote) if c.quote.strip() else ("", None, False)
                link = "none" if last or c.status == "not_applicable" else c.link_to_next
                cells.append(
                    {
                        "stage": stage,
                        "status": c.status,
                        "summary": c.summary.strip(),
                        "quote": quote if found else "",
                        "quote_unverified": bool(c.quote.strip()) and not found,
                        "par_index": par,
                        "link_to_next": link,
                        "note": c.note.strip(),
                    }
                )
            problems = sum(1 for c in cells if c["status"] == "missing" or c["link_to_next"] == "broken")
            rows.append({"label": row.label.strip()[:40], "cells": cells, "problems": problems})
        return {"stages": stages, "rows": rows}


# ---- C10 Journal fit ------------------------------------------------------------------------------------------


class JournalFitReview(AIReviewModule):
    code = "C10"
    prompt_name = "c10_journal_fit"
    schema: ClassVar[type[BaseModel]] = JournalFitOutput
    journal_dependent = True

    def skip_reason(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> str | None:
        if profile is None or not (profile.aims_and_scope_text or "").strip():
            return "ai.no_scope_text"
        return super().skip_reason(ms, profile, settings)

    def extra_values(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> dict[str, str]:
        assert profile is not None
        return {"journal_name": profile.journal_name, "aims_and_scope": (profile.aims_and_scope_text or "").strip()}

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        assert isinstance(data, JournalFitOutput)
        return {
            "status": "done",
            "fit": data.fit,
            "reasons": [_comment(r.reason, r.quote, checker) for r in data.reasons[:6]],
            "scope_phrases_raw": [p.strip() for p in data.scope_phrases_matched if p.strip()][:12],
        }


def finish_journal_fit(artifact: dict[str, Any], profile: JournalProfile, settings: CheckSettings) -> dict[str, Any]:
    """Keep only scope phrases that really occur in the journal's aims and scope text, and add its source."""
    threshold = float(ai_config(settings).get("quote_match_threshold", 90))
    raw = artifact.pop("scope_phrases_raw", [])
    scope = profile.aims_and_scope_text or ""
    kept = [p for p in raw if text_contains(scope, p, threshold)]
    prov = profile.provenance_for("aims_and_scope_text")
    return {
        **artifact,
        "journal_name": profile.journal_name,
        "scope_phrases_matched": kept,
        "scope_phrases_dropped": len(raw) - len(kept),
        "scope_source": {
            "url": prov.url,
            "retrieved_at": prov.retrieved_at.isoformat() if prov.retrieved_at else None,
            "method": prov.method,
        },
    }


# ---- C11 Contribution -------------------------------------------------------------------------------------------


class ContributionReview(AIReviewModule):
    code = "C11"
    prompt_name = "c11_contribution"
    schema: ClassVar[type[BaseModel]] = ContributionOutput
    shared_text = True

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        assert isinstance(data, ContributionOutput)
        raw = data.contribution_quote.strip()
        quote, _par, found = checker.verified(raw) if raw else ("", None, False)
        return {
            "contribution_stated": data.contribution_stated,
            "contribution_quote": quote if found else "",
            "quote_unverified": bool(data.contribution_quote.strip()) and not found,
            "beyond_context_only": data.beyond_context_only,
        }


# ---- C13 Simulated peer review -------------------------------------------------------------------------------


def _comment(text: str, quote: str, checker: QuoteChecker) -> dict[str, Any]:
    q, par, found = checker.verified(quote) if quote and quote.strip() else ("", None, False)
    return {"text": text.strip(), "quote": q if found else "", "quote_unverified": bool(quote.strip()) and not found,
            "par_index": par}  # fmt: skip


def _report(r: ReviewerReport, checker: QuoteChecker) -> dict[str, Any]:
    def comments(items: list[ReviewComment]) -> list[dict[str, Any]]:
        return [_comment(c.comment, c.quote, checker) for c in items[:MAX_REVIEW_COMMENTS]]

    return {"summary": r.summary.strip(), "major": comments(r.major_comments), "minor": comments(r.minor_comments)}


class SimulatedReview(AIReviewModule):
    code = "C13"
    prompt_name = "c13_simulated_review"
    schema: ClassVar[type[BaseModel]] = SimulatedReviewOutput
    shared_text = True

    def build_artifact(
        self, data: BaseModel, ms: Manuscript, checker: QuoteChecker, settings: CheckSettings
    ) -> dict[str, Any] | None:
        assert isinstance(data, SimulatedReviewOutput)
        return {
            "editor": {
                "desk_reject_risk": data.editor.desk_reject_risk,
                "reasons": [_comment(c.comment, c.quote, checker) for c in data.editor.reasons[:MAX_REVIEW_COMMENTS]],
            },
            "reviewer_1": _report(data.reviewer_1, checker),
            "reviewer_2": _report(data.reviewer_2, checker),
        }


AI_MODULES: list[AIReviewModule] = [
    TitleReview(),
    AbstractReview(),
    IntroductionReview(),
    LiteratureReview(),
    MethodologyReview(),
    ResultsReview(),
    DiscussionReview(),
    ConclusionReview(),
    GoldenThreadReview(),
    JournalFitReview(),
    ContributionReview(),
    LanguageReview(),
    SimulatedReview(),
]


def ai_module(code: str) -> AIReviewModule:
    for m in AI_MODULES:
        if m.code == code:
            return m
    raise KeyError(code)
