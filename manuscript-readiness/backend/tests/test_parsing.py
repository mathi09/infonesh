"""Parsing: structure detection, language, citations, references and word counts."""

from __future__ import annotations

import pytest

from app.core.yaml_config import ConfigBundle
from app.parsing.parse import parse_docx
from app.parsing.references_basic import parse_reference
from tests.fixtures.build_fixtures import build_one, load_spec

EXPECTED = {
    "m1_quant_en": (
        "en",
        "author_date",
        16,
        {
            "abstract",
            "introduction",
            "literature_review",
            "methodology",
            "results",
            "discussion",
            "conclusion",
            "references",
        },
    ),
    "m2_conceptual_en": (
        "en",
        "numeric",
        12,
        {"abstract", "introduction", "conclusion", "references", "data_availability", "author_contributions", "ai_use"},
    ),
    "m3_quant_ms": (
        "ms",
        "author_date",
        8,
        {
            "abstract",
            "introduction",
            "literature_review",
            "methodology",
            "results",
            "discussion",
            "conclusion",
            "references",
        },
    ),
    "m4_slr_en": (
        "en",
        "author_date",
        9,
        {
            "highlights",
            "abstract",
            "introduction",
            "methodology",
            "results",
            "discussion",
            "conclusion",
            "references",
            "ai_use",
        },
    ),
}


@pytest.mark.parametrize("spec_id", list(EXPECTED))
def test_structure_language_and_references(spec_id: str, config: ConfigBundle) -> None:
    lang, style, n_refs, kinds = EXPECTED[spec_id]
    ms = parse_docx(build_one(load_spec(spec_id), planted=False), config)
    assert ms.language == lang
    assert ms.citation_style_detected == style
    assert len(ms.references) == n_refs
    assert kinds <= {s.kind for s in ms.sections}
    assert ms.structure_confidence >= 0.8
    assert ms.title and ms.keywords


def test_paragraph_indices_are_stable(config: ConfigBundle) -> None:
    """Issues are anchored by paragraph index, so parsing the same file twice must give the same indices."""
    data = build_one(load_spec("m1_quant_en"), planted=False)
    a, b = parse_docx(data, config), parse_docx(data, config)
    assert [(p.index, p.text) for p in a.paragraphs] == [(p.index, p.text) for p in b.paragraphs]


def test_word_counts_by_part(config: ConfigBundle) -> None:
    ms = parse_docx(build_one(load_spec("m4_slr_en"), planted=False), config)
    wc = ms.word_counts
    assert wc["highlights"] > 0 and wc["references"] > 0 and wc["tables"] > 0
    assert wc["total_all"] == sum(v for k, v in wc.items() if k != "total_all")


def test_bm_italic_runs_are_kept(config: ConfigBundle) -> None:
    ms = parse_docx(build_one(load_spec("m3_quant_ms"), planted=False), config)
    p = next(p for p in ms.paragraphs if "(online)" in p.text)
    start = p.text.index("online")
    assert p.italic_coverage(start, start + len("online"))


def test_section_override_relabels_a_heading(config: ConfigBundle) -> None:
    data = build_one(load_spec("m2_conceptual_en"), planted=True)
    ms = parse_docx(data, config)
    assert "conclusion" not in {s.kind for s in ms.sections}
    heading = next(p for p in ms.paragraphs if p.text.startswith("Closing Thoughts"))
    fixed = parse_docx(data, config, overrides=[{"par_index": heading.index, "kind": "conclusion"}])
    assert "conclusion" in {s.kind for s in fixed.sections}


@pytest.mark.parametrize(
    ("raw", "authors", "year", "doi"),
    [
        (
            "Hair, J. F., Risher, J. J., Sarstedt, M., & Ringle, C. M. (2019). When to use and how to report the results "
            "of PLS-SEM. European Business Review, 31(1), 2-24. https://doi.org/10.1108/EBR-11-2018-0203",
            ["Hair", "Risher", "Sarstedt", "Ringle"],
            "2019",
            "10.1108/EBR-11-2018-0203",
        ),
        (
            "Braun, V. and Clarke, V. (2006) 'Using thematic analysis in psychology', Qualitative Research in Psychology, "
            "3(2), pp. 77-101. doi:10.1191/1478088706qp063oa.",
            ["Braun", "Clarke"],
            "2006",
            "10.1191/1478088706qp063oa",
        ),
        (
            "4. Davis FD. Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
            "MIS Q. 1989;13(3):319-40. doi:10.2307/249008",
            ["Davis"],
            "1989",
            "10.2307/249008",
        ),
    ],
)
def test_reference_parsing(raw: str, authors: list[str], year: str, doi: str) -> None:
    r = parse_reference(raw, 0, 0)
    assert r.authors == authors and r.year == year and r.doi == doi
