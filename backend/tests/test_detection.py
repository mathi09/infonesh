"""Each rule module catches its planted error and does not flag the clean version of the same manuscript."""

from __future__ import annotations

import pytest

from tests.detection import CURRENT_PHASE, clean_issues, matches, single_plant, specs
from tests.fixtures.build_fixtures import build_one
from tests.fixtures.run_fixture import review_spec

SPECS = specs()
PLANTED = [(s.id, p.id) for s in SPECS for p in s.planted if p.phase <= CURRENT_PHASE]
LATER = [(s.id, p.id) for s in SPECS for p in s.planted if p.phase > CURRENT_PHASE]

# Codes that a planted error may raise in addition to its expected code, because the error genuinely causes them.
ACCEPTED_SIDE_EFFECTS: dict[str, set[str]] = {
    # The invented reference has no DOI, so A06 asks the author to check it.
    "m1-p11": {"A06.doi_missing"},
}


# Database findings that are correct on the clean manuscripts. Hair et al. (2022), the third edition of the PLS-SEM
# primer, is a real book that neither Crossref nor OpenAlex lists (checked 11 December 2026; only the 2013 and 2014
# editions are indexed). The system correctly asks the author to check it, as a Suggestion that does not lower the score.
EXPECTED_CLEAN_FINDINGS: dict[str, set[tuple[str, str]]] = {
    "m1_quant_en": {("B2.not_found_other", "Hair, J. F., Hult, G. T. M., Ringle, C. M., & Sarstedt, M. (2022).")},
}


def _expected_on_clean(spec_id: str, code: str, quote: str | None) -> bool:
    return any(code == c and (quote or "").startswith(q) for c, q in EXPECTED_CLEAN_FINDINGS.get(spec_id, set()))


@pytest.mark.parametrize("spec_id", [s.id for s in SPECS])
def test_clean_version_has_no_issues(spec_id: str) -> None:
    """The clean manuscript must not trigger any rule (no false positives), apart from the documented findings."""
    found = [(i.rule_code, i.location.quote) for i in clean_issues(spec_id)]
    unexpected = [(c, q) for c, q in found if not _expected_on_clean(spec_id, c, q)]
    assert unexpected == [], f"false positives on clean {spec_id}: {unexpected}"
    expected = EXPECTED_CLEAN_FINDINGS.get(spec_id, set())
    assert len(found) - len(unexpected) == len(expected), f"documented findings missing on clean {spec_id}: {found}"


@pytest.mark.parametrize(("spec_id", "planted_id"), PLANTED)
def test_planted_error_is_detected(spec_id: str, planted_id: str) -> None:
    """The planted error, applied alone, raises its expected rule code."""
    d = single_plant(spec_id, planted_id)
    assert d.detected, f"{planted_id} ({d.planted.description}) missed {d.missing}; raised {d.found_codes}"


@pytest.mark.parametrize(("spec_id", "planted_id"), PLANTED + LATER)
def test_planted_error_raises_nothing_else(spec_id: str, planted_id: str) -> None:
    """A single planted error must not cause unrelated findings elsewhere in the manuscript."""
    d = single_plant(spec_id, planted_id)
    allowed = ACCEPTED_SIDE_EFFECTS.get(planted_id, set()) | {c for c, _ in EXPECTED_CLEAN_FINDINGS.get(spec_id, set())}
    extra = [c for c in d.found_codes if not any(matches(c, e) for e in d.planted.expected) and c not in allowed]
    assert extra == [], f"{planted_id} raised unrelated codes {extra}"


@pytest.mark.parametrize(("spec_id", "planted_id"), LATER)
def test_later_phase_errors_are_not_claimed(spec_id: str, planted_id: str) -> None:
    """Errors for later-phase modules (e.g. a nonexistent reference, Phase 3) produce no Phase 1 claim."""
    d = single_plant(spec_id, planted_id)
    assert not d.detected


@pytest.mark.parametrize("spec", SPECS, ids=[s.id for s in SPECS])
def test_all_planted_errors_together(spec) -> None:  # type: ignore[no-untyped-def]
    """With every error planted at once, each Phase 1 error is still found."""
    _, issues = review_spec(spec, planted=True)
    codes = {i.rule_code for i in issues}
    for p in spec.planted:
        if p.phase <= CURRENT_PHASE:
            for expected in p.expected:
                assert any(matches(c, expected) for c in codes), f"{p.id} missed {expected} when combined"


@pytest.mark.parametrize("spec", SPECS, ids=[s.id for s in SPECS])
def test_fixture_builds_are_deterministic(spec) -> None:  # type: ignore[no-untyped-def]
    """The same spec always renders to the same bytes, so results are reproducible."""
    assert build_one(spec, planted=True) == build_one(spec, planted=True)


def test_every_required_error_type_is_planted() -> None:
    """Section 10 of the brief lists twelve error types; each is planted in at least one fixture."""
    required = {
        "missing_cited_reference",
        "uncited_reference",
        "abstract_over_limit",
        "structured_heading_missing",
        "figure_not_cited",
        "undefined_acronym",
        "n_mismatch",
        "hypothesis_without_argument",
        "author_name_double_blind",
        "docx_metadata_author",
        "nonexistent_reference",
        "stock_phrase",
    }
    planted = {p.error_type for s in SPECS for p in s.planted}
    assert required <= planted, f"not planted: {sorted(required - planted)}"


def test_fixtures_cover_four_manuscript_types() -> None:
    """English quantitative, English conceptual, Bahasa Melayu quantitative, English systematic review."""
    kinds = {(s.language, s.article_type) for s in SPECS}
    assert {("en", "quantitative"), ("en", "conceptual"), ("ms", "quantitative"), ("en", "systematic_review")} <= kinds
