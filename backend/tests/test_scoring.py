"""Readiness score and journal compliance."""

from __future__ import annotations

from app.analysis.compliance import compliance_counts, evaluate_compliance
from app.core.yaml_config import ConfigBundle
from app.models.issue import Certainty, IssueStatus
from app.scoring.scorer import score_issues
from tests.detection import single_plant
from tests.fixtures.build_fixtures import load_spec
from tests.fixtures.run_fixture import load_profile, review_spec


def test_no_issues_scores_100(config: ConfigBundle) -> None:
    result = score_issues([], config)
    assert result["overall"] == 100.0
    assert all(c["score"] == 100.0 for c in result["categories"] if c["status"] == "scored")


def test_ai_categories_are_not_scored_when_the_ai_review_did_not_run(config: ConfigBundle) -> None:
    """Categories that need the AI review are left out of the overall score when none of their modules ran."""
    result = score_issues([], config)
    status = {c["category"]: c["status"] for c in result["categories"]}
    assert status["theory_argument"] == "not_checked" and status["journal_fit"] == "not_checked"
    assert status["methodology_analysis"] == "partial"
    assert "theory_argument" not in result["included_categories"]
    assert result["included_categories"]


def test_ai_categories_are_scored_once_their_modules_ran(config: ConfigBundle) -> None:
    result = score_issues([], config, {"C4", "C5", "C10"})
    status = {c["category"]: c["status"] for c in result["categories"]}
    assert status["theory_argument"] == status["methodology_analysis"] == status["journal_fit"] == "scored"
    assert {"theory_argument", "journal_fit"} <= set(result["included_categories"])


def test_weights_match_the_scoring_file(config: ConfigBundle) -> None:
    weights = config["scoring"]["weights"]
    assert set(weights) == {
        "journal_compliance",
        "structure_formatting",
        "references_citations",
        "theory_argument",
        "methodology_analysis",
        "writing_quality",
        "integrity_ethics",
        "journal_fit",
    }


def test_planted_errors_lower_the_score_and_ignoring_restores_it(config: ConfigBundle) -> None:
    _, issues = review_spec(load_spec("m1_quant_en"), planted=True)
    low = score_issues(issues, config)["overall"]
    assert low < 100
    for i in issues:
        i.status = IssueStatus.IGNORED
    assert score_issues(issues, config)["overall"] == 100.0


def test_check_certainty_deducts_less_than_confirmed(config: ConfigBundle) -> None:
    _, issues = review_spec(load_spec("m1_quant_en"), planted=True)
    target = [i for i in issues if i.rule_code == "A02.abstract_over_max"]
    confirmed = score_issues(target, config)["overall"]
    for i in target:
        i.certainty = Certainty.CHECK
    assert score_issues(target, config)["overall"] > confirmed


def test_score_is_capped_per_rule_code(config: ConfigBundle) -> None:
    """Many repeats of one rule code cannot sink the score on their own."""
    _, issues = review_spec(load_spec("m1_quant_en"), planted=True)
    one = [i for i in issues if i.rule_code == "A13.author_name_in_text"][:1]
    many = [one[0].model_copy(update={"id": str(n)}) for n in range(20)]
    cap = config["scoring"]["max_counted_per_rule_code"]
    assert score_issues(many, config)["overall"] == score_issues(many[:cap], config)["overall"]


def test_compliance_results(config: ConfigBundle) -> None:
    profile = load_profile("journal_a")
    rows = {r["requirement"]: r for r in evaluate_compliance(profile, [], config)}
    assert all(r["result"] in ("pass", "not_provided", "not_applicable") for r in rows.values())
    d = single_plant("m1_quant_en", "m1-p03")  # abstract over 250 words
    _, issues = review_spec(load_spec("m1_quant_en"), planted=True)
    rows = evaluate_compliance(profile, issues, config)
    fails = {r["requirement"] for r in rows if r["result"] == "fail"}
    assert d.detected and fails
    counts = compliance_counts(rows)
    assert counts["fail"] == len(fails)


def test_missing_profile_value_is_not_provided(config: ConfigBundle) -> None:
    """Integrity rule 1: an empty profile value is reported as not provided, never as a pass."""
    profile = load_profile("journal_a").model_copy(update={"reference_style": None})
    rows = {r["field"]: r["result"] for r in evaluate_compliance(profile, [], config)}
    assert rows.get("reference_style") == "not_provided"
