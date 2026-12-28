"""Unit tests for rule behaviour that the planted fixtures do not cover.

Each test starts from a clean fixture (which raises no issues) and changes one thing.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from app.analysis.reference_stats import compute_reference_stats
from app.checks.registry import RULE_MODULES, module_by_code
from app.core.yaml_config import ConfigBundle, load_config
from app.models.issue import Certainty, EvidenceType, Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile, Provenance
from app.models.settings import ArticleType, CheckSettings, PriorPaperText
from app.parsing.parse import parse_docx
from app.workers.pipeline import review_manuscript
from tests.fixtures.build_fixtures import apply_ops, load_spec, render
from tests.fixtures.run_fixture import load_profile


def _deep_update(target: dict[str, Any], changes: dict[str, Any]) -> None:
    for k, v in changes.items():
        if isinstance(v, dict) and isinstance(target.get(k), dict):
            _deep_update(target[k], v)
        else:
            target[k] = v


def run_case(
    spec_id: str,
    ops: list[tuple[Any, ...]] | None = None,
    *,
    profile: str | None = None,
    profile_changes: dict[str, Any] | None = None,
    config_changes: dict[str, Any] | None = None,
    **settings_changes: Any,
) -> tuple[Manuscript, list[Issue], CheckSettings, JournalProfile]:
    """Review a fixture after optional edits to its text, profile, configuration or settings."""
    spec = load_spec(spec_id)
    blocks, meta = list(spec.blocks), dict(spec.metadata)
    apply_ops(blocks, meta, ops or [])
    config: ConfigBundle = load_config()
    if config_changes:
        config = copy.deepcopy(config)
        _deep_update(config, config_changes)
    ms = parse_docx(render(blocks, meta), config)
    data = load_profile(profile or spec.profile).model_dump()
    _deep_update(data, profile_changes or {})
    prof = JournalProfile.model_validate(data)
    kwargs: dict[str, Any] = {
        "article_type": ArticleType(spec.article_type),
        "manuscript_language": ms.language,
        "author_names": spec.author_names,
        "current_year": 2026,
        "config": config,
    }
    kwargs.update(settings_changes)
    settings = CheckSettings(**kwargs)
    return ms, review_manuscript(ms, prof, settings), settings, prof


def codes(issues: list[Issue]) -> list[str]:
    """Rule codes, sorted."""
    return sorted(i.rule_code for i in issues)


# ---------------------------------------------------------------- module interface


def test_registry_has_a01_to_a14_in_order() -> None:
    assert [m.code for m in RULE_MODULES] == [f"A{n:02d}" for n in range(1, 15)]
    assert module_by_code("A07").code == "A07"


@pytest.mark.parametrize("module", RULE_MODULES, ids=[m.code for m in RULE_MODULES])
def test_every_module_runs_without_a_profile(module) -> None:  # type: ignore[no-untyped-def]
    """run(manuscript, None, settings) works; journal-dependent modules simply have less to check."""
    spec = load_spec("m1_quant_en")
    config = load_config()
    ms = parse_docx(render(list(spec.blocks), {}), config)
    out = module.run(ms, None, CheckSettings(config=config, current_year=2026))
    assert isinstance(out, list)


def test_rule_findings_are_tagged_rule_and_quotes_are_short() -> None:
    """Integrity rules 2 and 5: evidence type Rule, quotes at most 30 words and taken from the manuscript."""
    planted = load_spec("m1_quant_en")
    blocks, meta = list(planted.blocks), dict(planted.metadata)
    for p in planted.planted:
        apply_ops(blocks, meta, p.ops)
    config = load_config()
    ms = parse_docx(render(blocks, meta), config)
    issues = review_manuscript(
        ms, load_profile("journal_a"), CheckSettings(config=config, author_names=planted.author_names, current_year=2026)
    )
    assert issues
    for i in issues:
        assert i.evidence_type == EvidenceType.RULE
        assert i.prompt_version is None
        if i.location.quote:
            assert len(i.location.quote.split()) <= 30
            assert i.location.paragraph_index is not None
            source = ms.paragraphs[i.location.paragraph_index].text
            assert i.location.quote.rstrip(".… ") in source or i.location.quote.endswith("…")


def test_findings_are_reproducible() -> None:
    """Same input, same output: identical rule codes and fingerprints on two runs."""
    a = run_case(
        "m2_conceptual_en", [("replace", "every entrepreneurial process [1].", "every entrepreneurial process [2].")]
    )[1]
    b = run_case(
        "m2_conceptual_en", [("replace", "every entrepreneurial process [1].", "every entrepreneurial process [2].")]
    )[1]
    assert [(i.rule_code, i.fingerprint) for i in a] == [(i.rule_code, i.fingerprint) for i in b]


# ---------------------------------------------------------------- A01 structure


def test_a01_heading_text_without_styles_is_still_detected() -> None:
    """Headings typed as plain paragraphs are matched by text (English and Bahasa Melayu dictionary)."""
    spec = load_spec("m3_quant_ms")
    blocks = [("p", v) if k in ("h1", "h2") else (k, v) for k, v in spec.blocks]
    config = load_config()
    ms = parse_docx(render(blocks, {}), config)
    kinds = {s.kind for s in ms.sections}
    assert {"introduction", "methodology", "results", "discussion", "conclusion", "references"} <= kinds
    issues = module_by_code("A01").run(ms, load_profile("journal_c"), CheckSettings(config=config))
    assert "A01.no_heading_styles" in codes(issues)


# ---------------------------------------------------------------- A02 length


def test_a02_total_words_over_limit() -> None:
    _, issues, _, _ = run_case("m1_quant_en", profile_changes={"word_limit": {"max": 1000}})
    hits = [i for i in issues if i.rule_code == "A02.total_over_max"]
    assert len(hits) == 1 and hits[0].params["limit"] == 1000


def test_a02_word_count_follows_the_profile_counting_rule() -> None:
    """Excluding references and tables from the count lowers the total below the limit."""
    ms, _, _, _ = run_case("m1_quant_en")
    limit = ms.word_counts["total_all"] - 50
    _, counted, _, _ = run_case("m1_quant_en", profile_changes={"word_limit": {"max": limit}})
    _, excluded, _, _ = run_case(
        "m1_quant_en", profile_changes={"word_limit": {"max": limit, "counts_references": False, "counts_tables": False}}
    )
    assert "A02.total_over_max" in codes(counted)
    assert "A02.total_over_max" not in codes(excluded)


def test_a02_graphical_abstract_reminder() -> None:
    _, issues, _, _ = run_case("m4_slr_en", profile_changes={"graphical_abstract_required": True})
    assert "A02.graphical_abstract_reminder" in codes(issues)


def test_a02_title_and_keyword_limits() -> None:
    _, issues, _, _ = run_case("m1_quant_en", profile_changes={"title": {"max_words": 5}, "keywords": {"min": 8}})
    assert {"A02.title_words_over", "A02.keywords_too_few"} <= set(codes(issues))


def test_a02_missing_highlights_when_required() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en", profile_changes={"highlights": {"required": True, "min_items": 3, "max_items": 5}}
    )
    assert "A02.highlights_missing" in codes(issues)


# ---------------------------------------------------------------- certainty from profile provenance


def test_low_confidence_requirement_gives_check_not_fail() -> None:
    """Section 6.4: Medium or Low confidence values produce 'Check', never a confirmed failure."""
    prov = Provenance(
        confidence="Low",
        confirmed_by_user=False,
        method="auto_extracted",
        url="https://example.org/guide",
        source_sentence="Abstracts should be about 200 words.",
    )
    _, issues, _, _ = run_case(
        "m1_quant_en", profile_changes={"abstract": {"max_words": 100}, "field_provenance": {"abstract": prov.model_dump()}}
    )
    hit = next(i for i in issues if i.rule_code == "A02.abstract_over_max")
    assert hit.certainty == Certainty.CHECK
    assert hit.profile_provenance and hit.profile_provenance.get("url") == "https://example.org/guide"


def test_unknown_requirement_is_not_checked() -> None:
    """Integrity rule 1: no default limits. Without a word limit in the profile, no length finding."""
    _, issues, _, _ = run_case("m1_quant_en", profile_changes={"word_limit": {"max": None}, "abstract": {"max_words": None}})
    assert not [c for c in codes(issues) if c.startswith("A02.total") or c == "A02.abstract_over_max"]


# ---------------------------------------------------------------- A03 structured abstract


def test_a03_unstructured_abstract_for_a_journal_that_requires_structure() -> None:
    _, issues, _, _ = run_case("m2_conceptual_en", profile="journal_a")
    assert "A03.structured_abstract_missing" in codes(issues)


# ---------------------------------------------------------------- A04 declarations


def test_a04_ethics_only_required_when_human_participants() -> None:
    """The conceptual paper has no participants, so ethics approval and consent are not asked for."""
    _, issues, _, _ = run_case(
        "m2_conceptual_en", profile_changes={"required_declarations": ["Ethics approval", "Informed consent"]}
    )
    assert not [c for c in codes(issues) if c.startswith("A04")]


def test_a04_declaration_found_without_heading() -> None:
    """A funding statement without its own heading is still recognised by its wording."""
    _, issues, _, _ = run_case("m4_slr_en", [("delete", "Funding")])
    assert "A04.declaration_missing.funding" not in codes(issues)


# ---------------------------------------------------------------- A05 citations


def test_a05_author_spelling_and_duplicates() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en",
        [
            ("replace", "The Fornell and Larcker", "The Fornel and Larcker"),
            ("insert_after", "Fornell, C., & Larcker", ("p", load_spec("m1_quant_en").blocks[-1][1])),
        ],
    )
    found = set(codes(issues))
    assert "A05.author_spelling_mismatch" in found
    assert "A05.duplicate_reference" in found


# ---------------------------------------------------------------- A06 reference format


def test_a06_numeric_list_out_of_order() -> None:
    spec = load_spec("m2_conceptual_en")
    ref2 = next(v for k, v in spec.blocks if isinstance(v, str) and v.startswith("2. Frey"))
    _, issues, _, _ = run_case("m2_conceptual_en", [("move_after", ref2[:20], "3. Rogers")])
    assert "A06.order_numeric" in codes(issues)


def test_a06_citation_type_differs_from_profile() -> None:
    """An author-date manuscript sent to a numbered-style journal."""
    _, issues, _, _ = run_case("m1_quant_en", profile="journal_b")
    assert "A06.citation_type_mismatch" in codes(issues)


# ---------------------------------------------------------------- A07 reference statistics


def test_a07_statistics_values() -> None:
    ms, _, settings, prof = run_case("m1_quant_en")
    stats = compute_reference_stats(ms, prof, settings)
    years = [int(r.year) for r in ms.references if r.year]
    assert stats["total"] == len(ms.references) == 16
    assert stats["recent"]["5"]["count"] == sum(2022 <= y <= 2026 for y in years)
    assert stats["recent"]["10"]["count"] == sum(2017 <= y <= 2026 for y in years)
    assert sum(v["count"] for v in stats["types"].values()) == 16


def test_a07_is_statistics_only_by_default() -> None:
    """Agreed default: no score deductions from reference age unless the admin sets a threshold."""
    _, issues, _, _ = run_case("m1_quant_en")
    assert not [c for c in codes(issues) if c.startswith("A07")]


def test_a07_threshold_when_configured() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en", config_changes={"thresholds": {"reference_stats": {"issue_thresholds": {"min_pct_last_5_years": 50}}}}
    )
    assert [c for c in codes(issues) if c.startswith("A07.low_recent")]


def test_a07_self_citation_counts_the_users_names() -> None:
    ms, _, settings, prof = run_case("m1_quant_en", author_names=["Joseph F. Hair"])
    stats = compute_reference_stats(ms, prof, settings)
    assert stats["self_citations"]["count"] >= 1


# ---------------------------------------------------------------- A08 figures and tables


def test_a08_caption_numbering_gap() -> None:
    _, issues, _, _ = run_case(
        "m4_slr_en",
        [
            ("replace", "Table 1. Included studies by accounting task", "Table 2. Included studies by accounting task"),
            ("replace", "Table 1 groups", "Table 2 groups"),
        ],
    )
    assert "A08.numbering_gap" in codes(issues)


# ---------------------------------------------------------------- A09 acronyms


def test_a09_defined_after_first_use() -> None:
    _, issues, _, _ = run_case(
        "m2_conceptual_en",
        [
            ("replace", "Small and medium-sized enterprises (SMEs) and start-ups", "SMEs and start-ups"),
            ("replace", "support for SMEs could", "support for small and medium-sized enterprises (SMEs) could"),
        ],
    )
    assert "A09.defined_after_use" in codes(issues)


# ---------------------------------------------------------------- A10 numeric consistency


def test_a10_matching_numbers_are_not_flagged() -> None:
    _, issues, _, _ = run_case("m1_quant_en")
    assert not [c for c in codes(issues) if c.startswith("A10")]


# ---------------------------------------------------------------- A11 spelling


def test_a11_any_spelling_accepts_consistent_uk() -> None:
    _, issues, _, _ = run_case("m1_quant_en", profile_changes={"spelling": "any"})
    assert not [c for c in codes(issues) if c.startswith("A11")]


def test_a11_bm_italics_check_can_be_switched_off() -> None:
    _, issues, _, _ = run_case(
        "m3_quant_ms",
        [("replace", "(<i>online</i>)", "(online)")],
        config_changes={"thresholds": {"spelling": {"bm_italic_check_enabled": False}}},
    )
    assert "A11.bm_english_not_italic" not in codes(issues)


# ---------------------------------------------------------------- A12 style


def test_a12_findings_are_labelled_style_not_ai_detection() -> None:
    _, issues, _, _ = run_case(
        "m4_slr_en",
        [
            (
                "replace",
                "The small number of outcome studies is the main gap.",
                "It is important to note that the main gap is outcomes.",
            )
        ],
    )
    hits = [i for i in issues if i.rule_code == "A12.stock_phrase"]
    assert hits and all(i.category == "writing_quality" for i in hits)
    for i in hits:
        assert "probab" not in str(i.params).lower() and "ai-generated" not in str(i.params).lower()


# ---------------------------------------------------------------- A13 blind review


def test_a13_single_blind_allows_author_names() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en",
        [("insert_after", "Artificial Intelligence Adoption among", ("p", "Aminah Rahman and Lim Wei Jie"))],
        profile="journal_d",
    )
    assert not [c for c in codes(issues) if c.startswith("A13")]


def test_a13_email_and_orcid_in_double_blind() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en",
        [
            (
                "insert_after",
                "Artificial Intelligence Adoption among",
                ("p", "Corresponding author: author@example.org, ORCID 0000-0002-1825-0097"),
            )
        ],
    )
    assert {"A13.email_in_text", "A13.orcid_in_text"} <= set(codes(issues))


# ---------------------------------------------------------------- A14 duplication and prior papers


def test_a14_overlap_with_uploaded_prior_paper() -> None:
    spec = load_spec("m1_quant_en")
    long_pars = [v for k, v in spec.blocks if k == "p" and isinstance(v, str) and len(v.split()) > 40][:3]
    sentences = [s.strip() + "." for p in long_pars for s in p.split(". ") if len(s.split()) > 8]
    _, issues, _, _ = run_case("m1_quant_en", prior_papers=[PriorPaperText(label="My 2023 paper", sentences=sentences)])
    hits = [i for i in issues if i.rule_code == "A14.overlap_prior_paper"]
    assert hits
    assert all("plagiar" not in str(i.params).lower() for i in hits)


def test_a14_no_overlap_with_unrelated_prior_paper() -> None:
    _, issues, _, _ = run_case(
        "m1_quant_en",
        prior_papers=[
            PriorPaperText(
                label="Unrelated", sentences=["Rainfall in the northern states rose sharply during the monsoon season."]
            )
        ],
    )
    assert "A14.overlap_prior_paper" not in codes(issues)
