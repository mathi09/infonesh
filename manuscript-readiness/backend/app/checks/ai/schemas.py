"""Pydantic schemas for the AI modules' structured output (Section 5 C).

Every field is required (an empty string or list stands for "none"), which keeps the JSON schema simple for
structured outputs. Values are validated again after the model answers.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AISeverity = Literal["Major", "Minor", "Suggestion"]
Stage = Literal[
    "problem", "gap", "research_question", "objective", "hypothesis", "method", "result", "discussion", "conclusion"
]  # fmt: skip


class AIFinding(BaseModel):
    """One problem found by the model, anchored by an exact quote from the manuscript."""

    criterion: str = Field(description="The id of the rubric criterion this finding belongs to.")
    severity: AISeverity
    quote: str = Field(
        description="Exact text copied character for character from the manuscript, at most 30 words. For something "
        "missing, quote the passage where it should appear."
    )
    problem: str = Field(description="What is wrong, in the report language.")
    why_it_matters: str = Field(description="Why an editor or reviewer would care, in the report language.")
    suggested_fix: str = Field(description="What the author can do, in the report language.")
    suggested_rewrite: str = Field(
        description="Optional replacement for the quoted sentence or paragraph only, in the manuscript language. "
        "Empty string if none."
    )


class FindingsOutput(BaseModel):
    """Output of C1 to C8 and C12."""

    findings: list[AIFinding]


class ThreadCell(BaseModel):
    """One stage of one strand of the Golden Thread."""

    stage: Stage
    summary: str = Field(description="A short summary of this element in the report language; empty if missing.")
    quote: str = Field(description="Exact quote (at most 30 words) where the element is stated; empty if missing.")
    status: Literal["clear", "weak", "missing", "not_applicable"]
    link_to_next: Literal["linked", "weak", "broken", "none"] = Field(
        description="How well this element leads to the next stage; 'none' for the last stage or when not applicable."
    )
    note: str = Field(description="Why the element or the link is weak, broken or missing; empty otherwise.")


class ThreadRow(BaseModel):
    """One strand, for example one research question with its objective, hypotheses and results."""

    label: str = Field(description="A short label such as RQ1, Objective 2 or H3.")
    cells: list[ThreadCell]


class GoldenThreadOutput(BaseModel):
    """Output of C9."""

    rows: list[ThreadRow]
    findings: list[AIFinding]


class FitReason(BaseModel):
    reason: str = Field(description="One reason for the fit level, in the report language.")
    quote: str = Field(description="Exact manuscript quote supporting the reason (at most 30 words), or empty.")


class JournalFitOutput(BaseModel):
    """Output of C10, for one journal."""

    fit: Literal["Strong", "Moderate", "Weak"]
    reasons: list[FitReason]
    scope_phrases_matched: list[str] = Field(
        description="Phrases copied exactly from the journal's aims and scope text that the manuscript matches."
    )
    findings: list[AIFinding]


class ContributionOutput(BaseModel):
    """Output of C11."""

    contribution_stated: bool
    contribution_quote: str = Field(description="Exact quote of the contribution statement, or empty if none.")
    beyond_context_only: bool = Field(
        description="True if the contribution goes beyond applying a known model in a new context."
    )
    findings: list[AIFinding]


class ReviewComment(BaseModel):
    comment: str = Field(description="The comment, in the style of a real reviewer report, in the report language.")
    quote: str = Field(description="Exact manuscript quote the comment refers to (at most 30 words), or empty.")


class EditorScreen(BaseModel):
    desk_reject_risk: Literal["Low", "Medium", "High"]
    reasons: list[ReviewComment]


class ReviewerReport(BaseModel):
    summary: str = Field(description="Two or three sentences summarising the paper and the reviewer's view.")
    major_comments: list[ReviewComment]
    minor_comments: list[ReviewComment]


class SimulatedReviewOutput(BaseModel):
    """Output of C13."""

    editor: EditorScreen
    reviewer_1: ReviewerReport = Field(description="Reviewer 1: theory and contribution.")
    reviewer_2: ReviewerReport = Field(description="Reviewer 2: method and analysis.")
