# Planted-error detection summary

Generated 2026-12-13 by the pytest run. Synthetic manuscripts only.

Each planted error is applied on its own to the clean manuscript. Reference lookups use saved Crossref and
OpenAlex answers (tests/fixtures/refs), so no test calls the live APIs.

**Modules built in Phases 1 to 7 (rule checks A1 to A14, reference checks B2 and B3): 45 of 45 planted errors detected (100%).** Planted errors for modules scheduled in later phases: 0.

## Clean versions

| Fixture | Issues on the clean version | Codes |
|---|---|---|
| m1_quant_en | 1 | B2.not_found_other |
| m2_conceptual_en | 0 | - |
| m3_quant_ms | 0 | - |
| m4_slr_en | 0 | - |

The one finding on the clean m1_quant_en is expected: Hair et al. (2022), a book, is in neither Crossref nor
OpenAlex in the form cited, so B2 reports it as a Suggestion to check (B2.not_found_other). Books are often
missing from both databases, which is why this code is not a Major finding.

## AI modules (C1 to C13)

AI findings are model judgement, so their detection rate cannot be measured offline. The tests replace the AI
provider with a scripted stand-in (tests/ai_fakes.py) and check prompt rendering, schema validity, quote
verification (exact, fuzzy, not found), the Unverified and discard modes, the severity ceiling, per-module
failure, the monthly limit, cost logging and the report output (tests/test_ai_review.py). The rule-based part
of "a hypothesis without supporting argument" is counted above (A01 and the hypothesis checks); whether the
argument is strong enough is C4's judgement and needs a live model to evaluate.

## By error type

| Error type | Detected | Rate |
|---|---|---|
| abstract_over_limit | 1 / 1 | 100% |
| acronym_defined_twice | 1 / 1 | 100% |
| author_name_double_blind | 1 / 1 | 100% |
| citation_order | 1 / 1 | 100% |
| docx_metadata_author | 1 / 1 | 100% |
| doi_format_mixed | 1 / 1 | 100% |
| duplicate_paragraph | 1 / 1 | 100% |
| duplicate_sentence | 1 / 1 | 100% |
| em_dash_density | 1 / 1 | 100% |
| english_term_not_italic | 1 / 1 | 100% |
| et_al_misuse | 2 / 2 | 100% |
| figure_cited_late | 1 / 1 | 100% |
| figure_not_cited | 1 / 1 | 100% |
| grant_number | 1 / 1 | 100% |
| highlight_too_long | 1 / 1 | 100% |
| hypothesis_without_argument | 1 / 1 | 100% |
| keywords_too_many | 1 / 1 | 100% |
| missing_cited_reference | 3 / 3 | 100% |
| missing_declaration | 3 / 3 | 100% |
| missing_figure | 1 / 1 | 100% |
| missing_section | 1 / 1 | 100% |
| n_mismatch | 2 / 2 | 100% |
| nonexistent_reference | 1 / 1 | 100% |
| reference_order | 1 / 1 | 100% |
| self_identifying_phrase | 2 / 2 | 100% |
| spelling_mixed | 1 / 1 | 100% |
| spelling_variant | 2 / 2 | 100% |
| stock_phrase | 3 / 3 | 100% |
| structured_heading_missing | 1 / 1 | 100% |
| table_not_cited | 1 / 1 | 100% |
| uncited_reference | 1 / 1 | 100% |
| undefined_acronym | 3 / 3 | 100% |
| year_mismatch | 1 / 1 | 100% |

## By module

| Module | Planted errors | Detected |
|---|---|---|
| A01 | 1 | 1 |
| A02 | 3 | 3 |
| A03 | 1 | 1 |
| A04 | 3 | 3 |
| A05 | 7 | 7 |
| A06 | 3 | 3 |
| A07 | 0 (no planted error; covered by unit tests) | 0 |
| A08 | 4 | 4 |
| A09 | 4 | 4 |
| A10 | 3 | 3 |
| A11 | 4 | 4 |
| A12 | 4 | 4 |
| A13 | 5 | 5 |
| A14 | 2 | 2 |
| B2 | 1 | 1 |
| B3 | 0 (no planted error; covered by unit tests) | 0 |

## Every planted error

| Fixture | Id | Error type | Expected | Result | Other codes raised |
|---|---|---|---|---|---|
| m1_quant_en | m1-p01 | missing_cited_reference | A05.citation_without_reference | Detected | B2.not_found_other |
| m1_quant_en | m1-p02 | uncited_reference | A05.reference_not_cited | Detected | B2.not_found_other |
| m1_quant_en | m1-p03 | abstract_over_limit | A02.abstract_over_max | Detected | B2.not_found_other |
| m1_quant_en | m1-p04 | structured_heading_missing | A03.heading_missing | Detected | B2.not_found_other |
| m1_quant_en | m1-p05 | figure_not_cited | A08.not_cited | Detected | B2.not_found_other |
| m1_quant_en | m1-p06 | undefined_acronym | A09.undefined | Detected | B2.not_found_other |
| m1_quant_en | m1-p07 | n_mismatch | A10.sample_size_mismatch | Detected | B2.not_found_other |
| m1_quant_en | m1-p08 | hypothesis_without_argument | A10.hypothesis_label_mismatch | Detected | B2.not_found_other |
| m1_quant_en | m1-p09 | author_name_double_blind | A13.author_name_in_text | Detected | B2.not_found_other |
| m1_quant_en | m1-p10 | docx_metadata_author | A13.metadata_identity | Detected | B2.not_found_other |
| m1_quant_en | m1-p11 | nonexistent_reference | B2.not_found | Detected | A06.doi_missing |
| m1_quant_en | m1-p12 | stock_phrase | A12.stock_phrase | Detected | B2.not_found_other |
| m1_quant_en | m1-p13 | spelling_variant | A11.variant_against_preference | Detected | B2.not_found_other |
| m1_quant_en | m1-p14 | et_al_misuse | A05.et_al_misuse | Detected | B2.not_found_other |
| m1_quant_en | m1-p15 | duplicate_sentence | A14.duplicate_sentence | Detected | B2.not_found_other |
| m2_conceptual_en | m2-p01 | missing_declaration | A04.declaration_missing.data_availability | Detected | - |
| m2_conceptual_en | m2-p02 | missing_section | A01.expected_section_missing | Detected | - |
| m2_conceptual_en | m2-p03 | self_identifying_phrase | A13.self_identifying_phrase | Detected | - |
| m2_conceptual_en | m2-p04 | grant_number | A13.grant_number | Detected | - |
| m2_conceptual_en | m2-p05 | citation_order | A06.order_citation_sequence | Detected | - |
| m2_conceptual_en | m2-p06 | missing_cited_reference | A05.citation_without_reference | Detected | - |
| m2_conceptual_en | m2-p07 | acronym_defined_twice | A09.defined_twice | Detected | - |
| m2_conceptual_en | m2-p08 | em_dash_density | A12.em_dash_density | Detected | - |
| m2_conceptual_en | m2-p09 | spelling_variant | A11.variant_against_preference | Detected | - |
| m2_conceptual_en | m2-p10 | missing_figure | A08.cited_missing | Detected | - |
| m3_quant_ms | m3-p01 | english_term_not_italic | A11.bm_english_not_italic | Detected | - |
| m3_quant_ms | m3-p02 | n_mismatch | A10.sample_size_mismatch | Detected | - |
| m3_quant_ms | m3-p03 | stock_phrase | A12.stock_phrase | Detected | - |
| m3_quant_ms | m3-p04 | self_identifying_phrase | A13.self_identifying_phrase | Detected | - |
| m3_quant_ms | m3-p05 | table_not_cited | A08.not_cited | Detected | - |
| m3_quant_ms | m3-p06 | keywords_too_many | A02.keywords_too_many | Detected | - |
| m3_quant_ms | m3-p07 | et_al_misuse | A05.et_al_misuse | Detected | - |
| m3_quant_ms | m3-p08 | missing_cited_reference | A05.citation_without_reference | Detected | - |
| m3_quant_ms | m3-p09 | undefined_acronym | A09.undefined | Detected | - |
| m3_quant_ms | m3-p10 | missing_declaration | A04.declaration_missing.ethics_approval | Detected | - |
| m4_slr_en | m4-p01 | highlight_too_long | A02.highlight_too_long | Detected | - |
| m4_slr_en | m4-p02 | reference_order | A06.order_alphabetical | Detected | - |
| m4_slr_en | m4-p03 | doi_format_mixed | A06.doi_format_mixed | Detected | - |
| m4_slr_en | m4-p04 | year_mismatch | A05.year_mismatch | Detected | - |
| m4_slr_en | m4-p05 | undefined_acronym | A09.undefined | Detected | - |
| m4_slr_en | m4-p06 | figure_cited_late | A08.cited_after | Detected | - |
| m4_slr_en | m4-p07 | missing_declaration | A04.declaration_missing.ai_use | Detected | - |
| m4_slr_en | m4-p08 | spelling_mixed | A11.mixed_variants | Detected | - |
| m4_slr_en | m4-p09 | stock_phrase | A12.stock_phrase | Detected | - |
| m4_slr_en | m4-p10 | duplicate_paragraph | A14.duplicate_paragraph | Detected | - |

## Notes

- m1-p08: Rule-based check finds a hypothesis label with no development in the literature review. Judging whether the argument for a hypothesis is adequate is AI module C4 (Phase 4).
- m1-p11: Detected by Crossref and OpenAlex lookup (B2 and B4) in Phase 3.
