"""Phase 3: reference parsing (B1), verification against Crossref and OpenAlex (B2, B4), retraction check (B3),
caching and API etiquette (B5) and wording (B6).

All database answers come from copies saved on 11 December 2026 (tests/fixtures/refs). Nothing reaches the network.
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.checks.refs.lookup import CR_SELECT, crossref_candidate
from app.checks.refs.match import compare, container_matches, title_similarity
from app.checks.refs.modules import ReferenceVerificationCheck, RetractionCheck
from app.checks.refs.verify import Verifier, _retraction, verify_references
from app.connectors.http import parse_retry_after
from app.core.yaml_config import ConfigBundle
from app.main import create_app
from app.models.db import new_session
from app.models.issue import EvidenceType
from app.models.orm import ApiCacheEntry, IssueRecord, ModuleProgress, ReviewRun
from app.models.refcheck import Candidate, ReferenceVerification
from app.models.settings import CheckSettings
from app.parsing.references import expand_pages, parse_reference
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.refs_fakes import REFS, FakeBibliographicWeb, make_refs_client
from tests.test_rules_units import run_case

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PROFILES = Path(__file__).resolve().parent / "fixtures" / "profiles"

DAVIS = (
    "Davis, F. D. (1989). Perceived usefulness, perceived ease of use, and user acceptance of information "
    "technology. MIS Quarterly, 13(3), 319–340. https://doi.org/10.2307/249008"
)
WAKEFIELD = (
    "Wakefield, A. J., Murch, S. H., Anthony, A., et al. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific "
    "colitis, and pervasive developmental disorder in children. The Lancet, 351(9103), 637–641. "
    "https://doi.org/10.1016/S0140-6736(97)11096-0"
)
LIU = (
    "Liu, J., Wang, H.-Z., & Sun, Y. (2018). Inhibition of CXCR4 by MicroRNA-1192 reduces the activation of Th17 "
    "cells and expression of inflammation factors in a mouse model of vulvovaginal candidiasis. Cellular Physiology "
    "and Biochemistry, 50(3), 893–910. https://doi.org/10.1159/000494475"
)
HALIM = (
    "Halim, R., & Teoh, K. (2019). Digital readiness and cloud accounting adoption among Malaysian microenterprises. "
    "Journal of Asian Small Business Studies, 7(2), 45–61."
)


def check(raw: str, config: ConfigBundle, web: FakeBibliographicWeb | None = None) -> Any:
    web = web or FakeBibliographicWeb()
    with make_refs_client(web, config) as client:
        return Verifier(client, None, config).check(parse_reference(raw, 0, 0))


# B1 parsing ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "fields"),
    [
        (DAVIS, {"authors": ["Davis"], "year": "1989", "volume": "13", "issue": "3", "pages": "319-340",
                 "source": "MIS Quarterly", "doi": "10.2307/249008", "type_guess": "journal"}),
        ("4. Davis FD. Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
         "MIS Q. 1989;13(3):319-40. doi:10.2307/249008",
         {"year": "1989", "volume": "13", "issue": "3", "pages": "319-340", "doi": "10.2307/249008"}),
        ("Braun, V. and Clarke, V. (2006) 'Using thematic analysis in psychology', Qualitative Research in Psychology, "
         "3(2), pp. 77-101. doi:10.1191/1478088706qp063oa",
         {"title": "Using thematic analysis in psychology", "volume": "3", "issue": "2", "pages": "77-101"}),
        ("[1] F. D. Davis, “Perceived usefulness, perceived ease of use, and user acceptance of information "
         "technology,” MIS Quarterly, vol. 13, no. 3, pp. 319–340, 1989.",
         {"authors": ["Davis"], "volume": "13", "issue": "3", "pages": "319-340", "year": "1989"}),
        ("Rogers, E. M. (2003). Diffusion of innovations (5th ed.). Free Press.",
         {"type_guess": "book", "edition": "5", "publisher": "Free Press"}),
    ],
)  # fmt: skip
def test_rules_parser_fields(raw: str, fields: dict[str, Any]) -> None:
    entry = parse_reference(raw, 0, 0)
    for key, value in fields.items():
        assert getattr(entry, key) == value, (key, getattr(entry, key))
    assert entry.parsed_by == "rules"


def test_page_ranges_are_expanded() -> None:
    assert expand_pages("319", "40") == "319-340"
    assert expand_pages("1094", "1100") == "1094-1100"


# Matching -----------------------------------------------------------------------------------------------------------


def test_title_similarity_handles_markup_articles_and_retraction_prefix() -> None:
    assert title_similarity("The processes of technological innovation", "processes of technological innovation") == 100
    assert title_similarity("Attention is all you need", "<i>Attention</i> is all you need") == 100
    assert title_similarity("Ileal-lymphoid-nodular hyperplasia", "RETRACTED: Ileal-lymphoid-nodular hyperplasia") == 100
    assert title_similarity("Firm resources", "Something else entirely") < 60


def test_journal_abbreviations_match() -> None:
    assert container_matches("MIS Q", "MIS Quarterly")
    assert container_matches("Acad Manage Rev", "Academy of Management Review")
    assert container_matches("Technol Forecast Soc Change", "Technological Forecasting and Social Change")
    assert container_matches("MIS Quarterly", "Journal of Management") is False


def test_same_title_by_another_author_is_not_the_cited_work(config: ConfigBundle) -> None:
    """A book review carries the book's title; author agreement is required on a search hit."""
    entry = parse_reference("Tornatzky, L. G., & Fleischer, M. (1990). The processes of technological innovation. "
                            "Lexington Books.", 0, 0)  # fmt: skip
    review = crossref_candidate(
        {"title": ["The processes of technological innovation"], "author": [{"family": "Drazin"}],
         "issued": {"date-parts": [[1991]]}, "DOI": "10.2307/2393393"}, None)  # fmt: skip
    assert not compare(entry, review, config["references"]["verification"], by_doi=False).same_work


# B2 / B4 classification ----------------------------------------------------------------------------------------------


def test_verified_by_doi(config: ConfigBundle) -> None:
    r = check(DAVIS, config)
    assert (r.status, r.found_in, r.method) == ("verified", "crossref", "doi")
    assert r.match.doi == "10.2307/249008" and r.match.retrieved_at


def test_doi_missing_shows_the_doi_found(config: ConfigBundle) -> None:
    r = check(DAVIS.replace(" https://doi.org/10.2307/249008", ""), config)
    assert r.status == "doi_missing" and r.match.doi == "10.2307/249008" and r.method == "search"


def test_minor_mismatch_lists_the_differences(config: ConfigBundle) -> None:
    r = check(DAVIS.replace("13(3), 319–340", "12(3), 319–340").replace("(1989)", "(1990)"), config)
    assert r.status == "minor_mismatch"
    assert {d.field for d in r.differences} == {"volume", "year"}
    year = next(d for d in r.differences if d.field == "year")
    assert (year.reference, year.database) == ("1990", "1989")


def test_wrong_doi_is_reported_with_the_right_one(config: ConfigBundle) -> None:
    r = check(DAVIS.replace("249008", "249009"), config)
    assert r.status == "minor_mismatch" and r.doi_problem == "not_registered" and r.match.doi == "10.2307/249008"


def test_not_found_uses_the_required_wording(config: ConfigBundle) -> None:
    r = check(HALIM, config)
    assert r.status == "not_found" and r.found_in is None
    en = json.loads(Path("app/i18n/en.json").read_text())
    assert en["issues"]["B2"]["not_found"]["problem"].startswith(
        "Not found in Crossref or OpenAlex: please check this reference"
    )


def test_no_text_ever_calls_a_reference_fabricated() -> None:
    for lang in ("en", "ms"):
        catalogue = Path(f"app/i18n/{lang}.json").read_text().lower()
        assert not re.search(r"fabricat|palsu|rekaan|fake", catalogue)


def test_openalex_fallback_by_doi(config: ConfigBundle) -> None:
    """A DataCite DOI (arXiv) is not in Crossref; OpenAlex has it."""
    r = check(
        "Vaswani, A., Shazeer, N., Parmar, N., et al. (2017). Attention is all you need. arXiv. "
        "https://doi.org/10.48550/arXiv.1706.03762",
        config,
    )
    assert (r.status, r.found_in, r.method) == ("verified", "openalex", "doi")


def test_openalex_fallback_by_title_for_a_book(config: ConfigBundle) -> None:
    r = check("Ries, E. (2011). The lean startup. Crown Business.", config)
    assert r.found_in == "openalex" and r.status in ("verified", "doi_missing")


def test_openalex_fallback_can_be_switched_off(config: ConfigBundle) -> None:
    cfg = ConfigBundle(config)
    cfg["references"] = {**config["references"], "verification": {**config["references"]["verification"],
                                                                     "openalex_fallback": False}}  # fmt: skip
    web = FakeBibliographicWeb()
    r = check("Ries, E. (2011). The lean startup. Crown Business.", cfg, web)
    assert r.status == "not_found" and not web.hits("api.openalex.org")


# B3 retraction --------------------------------------------------------------------------------------------------------


def test_retraction_from_retraction_watch_data(config: ConfigBundle) -> None:
    r = check(WAKEFIELD, config)
    assert r.status == "verified" and r.retraction is not None and r.retraction.status == "retracted"
    notice = next(n for n in r.retraction.notices if n.type == "retraction")
    assert notice.source == "retraction-watch" and notice.date and notice.notice_doi


def _liu_without_retraction(request_path: str) -> tuple[int, Any, dict[str, str]]:
    saved = next(f for f in (REFS / "crossref_work").glob("*.json") if "10.1159/000494475" in f.read_text())
    body = json.loads(saved.read_text())["body"]
    body["message"]["updated-by"] = [u for u in body["message"]["updated-by"] if u["type"] != "retraction"]
    return 200, body, {}


def test_expression_of_concern_alone(config: ConfigBundle) -> None:
    web = FakeBibliographicWeb()
    web.overrides["/works/10.1159/000494475"] = _liu_without_retraction("")
    r = check(LIU, config, web)
    assert r.retraction is not None and r.retraction.status == "expression_of_concern"


def test_expression_of_concern_then_retraction_counts_as_retracted(config: ConfigBundle) -> None:
    assert check(LIU, config).retraction.status == "retracted"


def test_openalex_retraction_flag_without_a_notice(config: ConfigBundle) -> None:
    refs_cfg = config.get("references", {})
    flagged = Candidate(source="openalex", title="A retracted study", is_retracted=True)
    r = _retraction(flagged, refs_cfg)
    assert r is not None and r.status == "retracted" and r.notices[0].source == "openalex"
    assert _retraction(Candidate(source="openalex", title="A sound study", is_retracted=False), refs_cfg) is None


# Issues -------------------------------------------------------------------------------------------------------------


def _with_refs(extra: list[str], config: ConfigBundle) -> tuple[Any, list[Any], CheckSettings]:
    ops: list[tuple[Any, ...]] = [("insert_after", "Hair, J. F., Risher", ("p", raw)) for raw in extra]
    ms, _, settings, prof = run_case("m1_quant_en", ops)
    with make_refs_client(FakeBibliographicWeb(), config) as client:
        settings.reference_verification = ReferenceVerification(
            checks=verify_references(ms.references, client, None, config)
        )
    issues = ReferenceVerificationCheck().run(ms, prof, settings) + RetractionCheck().run(ms, prof, settings)
    return ms, issues, settings


def test_issues_carry_database_evidence_and_anchor_at_the_reference(config: ConfigBundle) -> None:
    _ms, issues, _ = _with_refs([HALIM, WAKEFIELD], config)
    by_code = {i.rule_code: i for i in issues}
    assert {"B2.not_found", "B3.retracted", "B2.not_found_other"} <= set(by_code)
    for i in issues:
        assert i.evidence_type == EvidenceType.DATABASE
        assert i.location.section == "references"
    assert by_code["B3.retracted"].category == "integrity_ethics"
    assert by_code["B2.not_found"].location.quote.startswith("Halim, R.")


def test_a06_leaves_missing_dois_to_b2_when_the_doi_was_found(config: ConfigBundle) -> None:
    from app.checks.rules.a06_reference_format import ReferenceFormatCheck

    ms, issues, settings = _with_refs([DAVIS.replace(" https://doi.org/10.2307/249008", "")], config)
    assert "B2.doi_missing" in {i.rule_code for i in issues}
    a06 = ReferenceFormatCheck().run(ms, None, settings)
    assert not [i for i in a06 if i.rule_code == "A06.doi_missing" and "Davis" in i.params.get("reference", "")]


def test_verification_not_run_gives_no_database_issues(config: ConfigBundle) -> None:
    ms, _, settings, prof = run_case("m1_quant_en", [("insert_after", "Hair, J. F., Risher", ("p", HALIM))])
    settings.reference_verification = ReferenceVerification(available=False, reason="no_contact_email")
    assert ReferenceVerificationCheck().run(ms, prof, settings) == []


# B5 etiquette, failures and caching ----------------------------------------------------------------------------------


def test_only_reference_metadata_is_sent(config: ConfigBundle) -> None:
    """Section 4.7: bibliographic APIs receive reference metadata, never manuscript text."""
    ms, _, _, _ = run_case("m1_quant_en")
    web = FakeBibliographicWeb()
    with make_refs_client(web, config) as client:
        verify_references(ms.references, client, None, config)
    body = [
        p.text
        for i, p in enumerate(ms.paragraphs)
        if (sec := ms.section_of(i)) is not None and sec.kind not in ("references", "title") and len(p.text.split()) > 12
    ]
    sent = " ".join(str(r.url) for r in web.requests)
    for par in body:
        words = par.split()
        for k in range(0, len(words) - 8, 8):
            assert " ".join(words[k : k + 8]) not in sent.replace("+", " ").replace("%20", " ")


def test_crossref_requests_carry_contact_email_and_honest_user_agent(config: ConfigBundle) -> None:
    web = FakeBibliographicWeb()
    check(DAVIS, config, web)
    req = web.hits("api.crossref.org")[0]
    assert req.url.params["mailto"] and "mailto:" in req.headers["user-agent"]


def test_rate_limit_gives_not_checked_after_retries_and_honours_retry_after(config: ConfigBundle) -> None:
    web = FakeBibliographicWeb()
    web.overrides["/works/10.2307/249008"] = (429, {"message": "slow down"}, {"Retry-After": "7"})
    waits: list[float] = []
    with make_refs_client(web, config) as client:
        client.sleep = waits.append
        r = Verifier(client, None, config).check(parse_reference(DAVIS, 0, 0))
    assert r.status == "not_checked" and r.reason == "crossref_rate_limited"
    assert len(web.hits("api.crossref.org")) == 4 and min(waits) >= 7


def test_service_down_gives_not_checked_never_not_found(config: ConfigBundle) -> None:
    web = FakeBibliographicWeb(down={"api.crossref.org"})
    r = check(HALIM, config, web)
    assert r.status == "not_checked" and r.reason == "crossref_unreachable"


def test_retry_after_header_forms() -> None:
    assert parse_retry_after("12") == 12
    assert parse_retry_after(None) is None and parse_retry_after("soon") is None
    assert parse_retry_after("Thu, 01 Jan 1970 00:00:00 GMT") == 0


def test_answers_are_cached(config: ConfigBundle) -> None:
    web = FakeBibliographicWeb()
    with new_session() as db, make_refs_client(web, config) as client:
        db.execute(text("DELETE FROM api_cache"))
        v = Verifier(client, db, config)
        first = v.check(parse_reference(DAVIS, 0, 0))
        n = len(web.requests)
        second = v.check(parse_reference(DAVIS, 0, 0))
        assert len(web.requests) == n and first.match == second.match
        cached = list(db.scalars(select(ApiCacheEntry)))
        kept = set(CR_SELECT.split(","))
        assert cached and all(set(c.body["message"]) <= kept for c in cached if c.body)  # trimmed before storing
        v.max_age = timedelta(0)
        v.check(parse_reference(DAVIS, 0, 0))
        assert len(web.requests) > n
        db.rollback()


def test_reference_list_limit(config: ConfigBundle) -> None:
    cfg = ConfigBundle(config)
    cfg["references"] = {**config["references"], "verification": {**config["references"]["verification"],
                                                                     "max_references": 1}}  # fmt: skip
    refs = [parse_reference(DAVIS, 0, 0), parse_reference(HALIM, 1, 1)]
    with make_refs_client(FakeBibliographicWeb(), cfg) as client:
        out = verify_references(refs, client, None, cfg)
    assert out[0].status == "verified" and (out[1].status, out[1].reason) == ("not_checked", "over_limit")


# Pipeline -----------------------------------------------------------------------------------------------------------


def test_pipeline_stores_encrypted_results_and_database_issues(monkeypatch, config: ConfigBundle) -> None:  # type: ignore[no-untyped-def]
    web = FakeBibliographicWeb()
    monkeypatch.setattr("app.workers.reference_stage.PoliteClient", lambda config=None: make_refs_client(web, config))
    client = TestClient(create_app())
    data = build_one(load_spec("m1_quant_en"), planted=True)
    ms = client.post("/api/manuscripts", files={"file": ("m.docx", data, DOCX)}).json()
    profile = json.loads((PROFILES / "journal_a.json").read_text("utf-8"))
    pid = client.post("/api/profiles", json={"profile": profile}).json()["id"]
    run = client.post(
        "/api/runs",
        json={"manuscript_id": ms["id"], "profile_ids": [pid], "article_type": "quantitative", "notice_acknowledged": True},
    ).json()
    assert run["status"] == "done"
    with new_session() as db:
        progress = {p.module_code: p for p in db.scalars(select(ModuleProgress).where(ModuleProgress.run_id == run["id"]))}
        assert {progress[c].status for c in ("B1", "B2", "B3", "B4")} == {"done"}
        assert progress["B2"].progress_done == progress["B2"].progress_total > 10
        records = list(db.scalars(select(IssueRecord).where(IssueRecord.run_id == run["id"])))
        b2 = [r for r in records if r.rule_code == "B2.not_found"]
        assert b2 and all(r.evidence_type == "Database" for r in b2)
        stored = ReferenceVerification.model_validate(db.get(ReviewRun, run["id"]).reference_checks)
        assert stored.available and len(stored.checks) > 10
        raw = db.execute(text("SELECT reference_checks FROM review_runs WHERE id = :i"), {"i": run["id"]}).scalar()
        assert "Perceived usefulness" not in raw and "Halim" not in raw  # encrypted at rest
    report = client.get(f"/api/runs/{run['id']}/report").json()
    b2_progress = next(p for p in report["progress"] if p["module"] == "B2")
    assert b2_progress["status"] == "done" and b2_progress["done"] == b2_progress["total"]


# B1 AI fallback ---------------------------------------------------------------------------------------------------------

GARBLED = (
    "Hassan, Mohd Nor Azman and Rahman, Siti Aishah 2018 Penerimaan teknologi awan oleh PKS di Malaysia "
    "Jurnal Pengurusan Perniagaan Malaysia jilid 12 bil 3 ms 45-60"
)


def _ai_answer(user: str) -> dict[str, Any]:
    n = len(re.findall(r"^\[\d+\]", user, flags=re.MULTILINE))
    item = {
        "authors": ["Hassan", "Rahman", "Smith"],  # "Smith" is not in the entry
        "year": "2018",
        "title": "Penerimaan teknologi awan oleh PKS di Malaysia",
        "source": "Jurnal Pengurusan Perniagaan Malaysia",
        "volume": "12",
        "issue": "3",
        "pages": "45-60",
        "doi": "10.1234/jppm.2018.003",  # not in the entry: must be dropped
        "publisher": None,
        "type": "journal",
    }
    return {"references": [{"number": i + 1, **item} for i in range(n)]}


def test_ai_fallback_keeps_only_values_found_in_the_entry(config: ConfigBundle) -> None:
    from app.parsing.references_ai import improve_references, needs_ai
    from tests.connector_fakes import FakeProvider

    strong, weak = parse_reference(DAVIS, 0, 0), parse_reference(GARBLED, 1, 1)
    assert not needs_ai(strong, 0.6) and needs_ai(weak, 0.6)
    provider = FakeProvider(_ai_answer)
    out = improve_references([strong, weak], provider, config)
    assert out.sent == 1 and out.improved == 1 and out.dropped_values == 2
    assert weak.parsed_by == "ai" and weak.prompt_version == "reference_parsing/v1"
    assert weak.authors == ["Hassan", "Rahman"] and weak.doi is None
    assert (weak.year, weak.volume, weak.issue, weak.pages) == ("2018", "12", "3", "45-60")
    assert strong.parsed_by == "rules"
    _, user = provider.calls[0]
    assert GARBLED in user and "Perceived usefulness" not in user  # only the weak entry is sent


def test_ai_fallback_failure_leaves_the_rules_result(config: ConfigBundle) -> None:
    from app.ai.base import AIUnavailable
    from app.parsing.references_ai import improve_references
    from tests.connector_fakes import FakeProvider

    weak = parse_reference(GARBLED, 0, 0)
    before = weak.model_dump()
    out = improve_references([weak], FakeProvider(error=AIUnavailable("ai.rate_limited")), config)
    assert out.error_key == "ai.rate_limited" and weak.model_dump() == before


def test_pipeline_uses_the_ai_fallback_and_logs_cost(monkeypatch, config: ConfigBundle) -> None:  # type: ignore[no-untyped-def]
    from app.models.orm import UsageEvent
    from tests.connector_fakes import FakeProvider

    web = FakeBibliographicWeb()
    monkeypatch.setattr("app.workers.reference_stage.PoliteClient", lambda config=None: make_refs_client(web, config))
    monkeypatch.setattr("app.ai.providers.get_provider", lambda settings=None: FakeProvider(_ai_answer))
    spec = load_spec("m1_quant_en")
    from tests.fixtures.build_fixtures import apply_ops, render

    blocks, meta = list(spec.blocks), dict(spec.metadata)
    apply_ops(blocks, meta, [("insert_after", "Hair, J. F., Risher", ("p", GARBLED))])
    client = TestClient(create_app())
    ms = client.post("/api/manuscripts", files={"file": ("m.docx", render(blocks, meta), DOCX)}).json()
    pid = client.post("/api/profiles", json={"profile": json.loads((PROFILES / "journal_a.json").read_text())}).json()["id"]
    run = client.post(
        "/api/runs",
        json={"manuscript_id": ms["id"], "profile_ids": [pid], "article_type": "quantitative", "notice_acknowledged": True},
    ).json()
    with new_session() as db:
        b1 = db.get(ModuleProgress, (run["id"], "B1"))
        assert b1.status == "done" and b1.error_key is None and b1.progress_done == b1.progress_total
        usage = list(db.scalars(select(UsageEvent).where(UsageEvent.run_id == run["id"], UsageEvent.module == "B1")))
        assert len(usage) == 1 and usage[0].prompt_version == "reference_parsing/v1" and usage[0].tokens_in == 1000
        hassan = [
            r
            for r in db.scalars(select(IssueRecord).where(IssueRecord.run_id == run["id"]))
            if r.rule_code.startswith("B2") and (r.quote or "").startswith("Hassan")
        ]
        assert hassan and all(r.prompt_version == "reference_parsing/v1" for r in hassan)


def test_nightly_job_purges_old_cached_answers() -> None:
    from datetime import UTC, datetime

    from app.connectors.cache import purge_api_cache

    with new_session() as db:
        db.execute(text("DELETE FROM api_cache"))
        old = datetime.now(UTC) - timedelta(days=40)
        db.add(ApiCacheEntry(key="old", url="https://api.crossref.org/works/x", http_status=200, body={}, retrieved_at=old))
        db.add(ApiCacheEntry(key="new", url="https://api.crossref.org/works/y", http_status=200, body={},
                             retrieved_at=datetime.now(UTC)))  # fmt: skip
        db.commit()
        assert purge_api_cache(db, timedelta(days=30)) == 1
        assert [r.key for r in db.scalars(select(ApiCacheEntry))] == ["new"]
