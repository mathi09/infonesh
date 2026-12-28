"""Settings passed as the third argument of every check module."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.yaml_config import ConfigBundle
from app.models.refcheck import ReferenceVerification


class ArticleType(str, Enum):
    QUANTITATIVE = "quantitative"
    QUALITATIVE = "qualitative"
    MIXED_METHODS = "mixed_methods"
    CONCEPTUAL = "conceptual"
    SYSTEMATIC_REVIEW = "systematic_review"
    BIBLIOMETRIC = "bibliometric"
    CASE_STUDY = "case_study"


class PriorPaperText(BaseModel):
    """Decrypted text of one of the user's earlier papers (A14 overlap)."""

    label: str
    sentences: list[str]


class CheckSettings(BaseModel):
    """Run-level settings for the checks."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    run_id: str = "-"
    article_type: ArticleType = ArticleType.QUANTITATIVE
    report_language: str = "en"
    manuscript_language: str = "en"
    author_names: list[str] = Field(default_factory=list)
    current_year: int = Field(default_factory=lambda: date.today().year)
    prior_papers: list[PriorPaperText] = Field(default_factory=list)
    # B2 to B4 results, computed once per run before the checks. None: verification was not run for this review.
    reference_verification: ReferenceVerification | None = None
    # Phase 4: the AI provider for the C modules' run() interface; None when AI is not configured.
    ai_provider: Any = None
    config: ConfigBundle
