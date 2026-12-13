"""Ordered list of check modules. Adding a module means adding it here; the pipeline is unchanged."""

from __future__ import annotations

from app.checks.base import CheckModule
from app.checks.refs.modules import ReferenceVerificationCheck, RetractionCheck
from app.checks.rules.a01_structure import StructureCheck
from app.checks.rules.a02_length import LengthCheck
from app.checks.rules.a03_abstract_structure import AbstractStructureCheck
from app.checks.rules.a04_declarations import DeclarationsCheck
from app.checks.rules.a05_citations import CitationCrossCheck
from app.checks.rules.a06_reference_format import ReferenceFormatCheck
from app.checks.rules.a07_reference_stats import ReferenceStatsCheck
from app.checks.rules.a08_figures_tables import FiguresTablesCheck
from app.checks.rules.a09_acronyms import AcronymCheck
from app.checks.rules.a10_numeric_consistency import NumericConsistencyCheck
from app.checks.rules.a11_spelling import SpellingCheck
from app.checks.rules.a12_stock_phrases import StockPhraseCheck
from app.checks.rules.a13_blind_review import BlindReviewCheck
from app.checks.rules.a14_duplication import DuplicationCheck

RULE_MODULES: list[CheckModule] = [
    StructureCheck(),
    LengthCheck(),
    AbstractStructureCheck(),
    DeclarationsCheck(),
    CitationCrossCheck(),
    ReferenceFormatCheck(),
    ReferenceStatsCheck(),
    FiguresTablesCheck(),
    AcronymCheck(),
    NumericConsistencyCheck(),
    SpellingCheck(),
    StockPhraseCheck(),
    BlindReviewCheck(),
    DuplicationCheck(),
]

# Database checks (Phase 3). They read the reference verification done once per run, before the checks.
REFERENCE_MODULES: list[CheckModule] = [ReferenceVerificationCheck(), RetractionCheck()]
ALL_MODULES: list[CheckModule] = RULE_MODULES + REFERENCE_MODULES

# Pipeline steps shown in run progress that are not check modules: B1 parses the references, B4 is the OpenAlex
# fallback lookup inside the verification step.
REFERENCE_STEPS = ["B1", "B2", "B3", "B4"]

# AI-assisted modules (Phase 4). They run in their own stage after the rule and database checks, because they need
# a provider and may run in parallel; see app/workers/ai_stage.py.
AI_STEPS: list[str] = [f"C{i}" for i in range(1, 14)]

# Modules from later phases, shown in progress as "Not available yet". Empty since Phase 4.
LATER_MODULES: list[tuple[str, int]] = []


def module_by_code(code: str) -> CheckModule:
    """Look up a module by its code (e.g. 'A05')."""
    for m in ALL_MODULES:
        if m.code == code:
            return m
    raise KeyError(code)
