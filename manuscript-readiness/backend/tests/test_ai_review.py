"""AI review modules C1 to C13 (Phase 4): prompts, schemas, quote verification, failure handling, cost logging.

All tests use the scripted provider in tests/ai_fakes.py; nothing calls an AI service.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.base import AIUnavailable
from app.checks.ai.base import ai_config, cap_severity, manuscript_text
from app.checks.ai.modules import AI_MODULES, ai_module, select_checklists
from app.checks.ai.quotes import clean_quote, locate_quote
from app.checks.ai.schemas import FindingsOutput, GoldenThreadOutput, JournalFitOutput, SimulatedReviewOutput
from app.core.yaml_config import ConfigBundle
from app.main import create_app
from app.models.db import new_session
from app.models.issue import Certainty, EvidenceType, Severity
from app.models.manuscript import Manuscript
from app.models.orm import ManuscriptRecord, ReviewRun, RunTarget, UsageEvent, User
from app.models.settings import ArticleType, CheckSettings
from app.workers.retention import purge_manuscript
from tests.ai_fakes import INVENTED_QUOTE, FakeAIProvider
from tests.fixtures.build_fixtures import load_spec
from tests.fixtures.run_fixture import load_profile, review_spec
from tests.test_api import create_profile, start_run, upload

SCOPE = (
    "The journal publishes research on technology adoption, digital entrepreneurship and information systems in "
    "small and medium enterprises, with a focus on emerging economies in Asia."
)


@pytest.fixture(scope="module")
def m1() -> tuple[Manuscript, CheckSettings]:
    ms, _ = review_spec(load_spec("m1_quant_en"), planted=True)
    from app.core.yaml_config import load_config

    settings = CheckSettings(
        article_type=ArticleType.QUANTITATIVE, manuscript_language=ms.language, current_year=2026, config=load_config()
    )
    return ms, settings


# ---- prompts and schemas -----------------------------------------------------------------------------------


def test_every_module_prompt_renders_without_placeholders(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    profile = load_profile("journal_a").model_copy(update={"aims_and_scope_text": SCOPE})
    for module in AI_MODULES:
        prefix, system, user, sent, scope = module.build_request(ms, profile, settings)
        for part in (prefix, system, user):
            assert "{{" not in part and "}}" not in part, module.code
        assert f"Module {module.code}" in system
        assert sent and scope
        assert module.prompt_id().endswith("/v1+ai_common/v1")


def test_reference_list_is_never_sent(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, _settings = m1
    text, _scope, sent, _cut = manuscript_text(ms, "full", 60000)
    ref_sections = [s for s in ms.sections if s.kind == "references"]
    assert ref_sections and ms.references
    ref_pars = {i for s in ref_sections for i in range(s.start_par, s.end_par)}
    assert not ref_pars & set(sent)
    assert all(r.raw[:40] not in text for r in ms.references if len(r.raw) > 40)


def test_schemas_produce_json_schema_for_structured_output() -> None:
    for schema in (FindingsOutput, GoldenThreadOutput, JournalFitOutput, SimulatedReviewOutput):
        js = schema.model_json_schema()
        assert js["type"] == "object" and js["properties"]
    # Critical is never an AI severity: rule-based checks own the desk-reject triggers.
    with pytest.raises(ValueError):
        FindingsOutput.model_validate({"findings": [{"criterion": "x", "severity": "Critical", "quote": "q",
                                                     "problem": "p", "why_it_matters": "w", "suggested_fix": "f",
                                                     "suggested_rewrite": ""}]})  # fmt: skip


def test_severity_ceiling() -> None:
    assert cap_severity("Major", "Minor") == Severity.MINOR
    assert cap_severity("Suggestion", "Major") == Severity.SUGGESTION
    assert cap_severity("Major", "Major") == Severity.MAJOR


def test_checklists_follow_article_type_and_method_words(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    keys = [k for k, _ in select_checklists(ms, settings)]
    assert "pls_sem" in keys
    slr = settings.model_copy(update={"article_type": ArticleType.SYSTEMATIC_REVIEW})
    assert "slr_prisma" in [k for k, _ in select_checklists(ms, slr)]


# ---- quote verification (integrity rule 2) ---------------------------------------------------------------


def test_quote_location_exact_fuzzy_and_missing(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, _ = m1
    par = next(p for p in ms.paragraphs if len(p.text.split()) > 25 and p.heading_level is None)
    words = par.text.split()
    exact = " ".join(words[3:15])
    hit = locate_quote(ms, exact)
    assert hit is not None and hit.par_index == par.index and hit.score == 100
    assert par.text[hit.start : hit.end].split() == exact.split()
    # Different case and spacing still match exactly.
    assert locate_quote(ms, "  " + exact.upper().replace(" ", "   ")) is not None
    # One wrong letter: fuzzy match above the threshold.
    typo = exact[:-3] + ("x" if exact[-3] != "x" else "y") + exact[-2:]
    fuzzy = locate_quote(ms, typo, threshold=90)
    assert fuzzy is not None and fuzzy.par_index == par.index and 90 <= fuzzy.score < 100
    assert locate_quote(ms, INVENTED_QUOTE) is None
    assert locate_quote(ms, "too short") is None  # below min_quote_characters


def test_clean_quote_strips_marks_and_caps_at_30_words() -> None:
    assert clean_quote('"Hello there world"') == "Hello there world"
    assert len(clean_quote(" ".join(["w"] * 45)).split()) == 30


def _review(code: str, ms: Manuscript, settings: CheckSettings, provider: FakeAIProvider, profile: Any = None) -> Any:
    return ai_module(code).review(ms, profile, settings, provider)


def test_findings_with_real_quotes_are_ai_evidence_with_prompt_version(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    out = _review("C4", ms, settings, FakeAIProvider())
    assert out.status == "done" and out.issues and not out.discarded
    for i in out.issues:
        assert i.evidence_type == EvidenceType.AI
        assert i.certainty == Certainty.CONFIRMED
        assert i.prompt_version == "c04_literature/v1+ai_common/v1"
        assert i.rule_code.startswith("C4.") and i.category == "theory_argument"
        assert i.location.paragraph_index is not None and 0 < len(i.location.quote.split()) <= 30
        assert i.severity in (Severity.MAJOR, Severity.MINOR, Severity.SUGGESTION)


def test_unlocated_quotes_are_marked_unverified_and_logged(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    out = _review("C3", ms, settings, FakeAIProvider(invented_quote_modules={"C3"}))
    assert out.issues and all(i.certainty == Certainty.UNVERIFIED for i in out.issues)
    assert len(out.discarded) == len(out.issues) and out.discarded[0]["module"] == "C3"


def test_unlocated_quotes_can_be_discarded(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    cfg = dict(settings.config)
    cfg["ai_review"] = {**ai_config(settings), "unlocated_quote": "discard"}
    s2 = settings.model_copy(update={"config": ConfigBundle(cfg)})
    out = _review("C3", ms, s2, FakeAIProvider(invented_quote_modules={"C3"}))
    assert out.issues == [] and len(out.discarded) == 2 and out.discarded[0]["mode"] == "discard"


def test_provider_failure_gives_failed_outcome_not_exception(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    out = _review("C2", ms, settings, FakeAIProvider(fail_modules={"C2"}))
    assert out.status == "failed" and out.error_key == "ai.unavailable" and out.issues == []
    assert out.calls and out.calls[0].result is None  # still logged as a call, with no tokens


def test_methods_modules_do_not_apply_to_conceptual_papers(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    conceptual = settings.model_copy(update={"article_type": ArticleType.CONCEPTUAL})
    provider = FakeAIProvider()
    for code in ("C5", "C6"):
        out = _review(code, ms, conceptual, provider)
        assert out.status == "not_applicable" and out.error_key == "ai.not_applicable_article_type"
    assert provider.calls == []


def test_journal_fit_needs_scope_text_and_keeps_only_real_scope_phrases(m1: tuple[Manuscript, CheckSettings]) -> None:
    from app.checks.ai.modules import finish_journal_fit

    ms, settings = m1
    provider = FakeAIProvider()
    bare = load_profile("journal_a")
    out = _review("C10", ms, settings, provider, bare)
    assert out.status == "not_checked" and out.error_key == "ai.no_scope_text" and provider.calls == []
    profile = bare.model_copy(update={"aims_and_scope_text": SCOPE})
    out = _review("C10", ms, settings, provider, profile)
    assert out.status == "done" and out.artifact is not None
    fit = finish_journal_fit(out.artifact, profile, settings)
    assert fit["fit"] == "Moderate"
    assert fit["scope_phrases_matched"] == ["The journal publishes research"]
    assert fit["scope_phrases_dropped"] == 1  # the invented phrase is not in the scope text


def test_golden_thread_marks_missing_steps_and_broken_links(m1: tuple[Manuscript, CheckSettings]) -> None:
    from app.reports.ai_section import render_golden_thread

    ms, settings = m1
    out = _review("C9", ms, settings, FakeAIProvider())
    gt = out.artifact
    assert gt is not None and gt["stages"][0] == "problem" and gt["stages"][-1] == "conclusion"
    row = gt["rows"][0]
    by_stage = {c["stage"]: c for c in row["cells"]}
    assert by_stage["hypothesis"]["status"] == "missing" and by_stage["hypothesis"]["link_to_next"] == "broken"
    assert by_stage["conclusion"]["link_to_next"] == "none"
    assert by_stage["problem"]["quote"] and not by_stage["problem"]["quote_unverified"]
    assert row["problems"] == 1  # the missing hypothesis, whose link is also broken, counts once per cell
    shown = render_golden_thread(gt, "ms")
    assert shown is not None and shown["missing"] == 1 and shown["broken"] == 1
    assert shown["stages"][4]["label"] == "Hipotesis atau proposisi"


def test_simulated_review_carries_the_label(m1: tuple[Manuscript, CheckSettings]) -> None:
    from app.reports.ai_section import render_simulated_review

    ms, settings = m1
    out = _review("C13", ms, settings, FakeAIProvider())
    shown = render_simulated_review(out.artifact, "en")
    assert shown is not None
    assert shown["label"] == "Simulated review for self-assessment. Not a prediction of the editor's decision."
    assert shown["editor"]["desk_reject_risk"] == "Medium"
    assert shown["reviewer_1"]["major"][0]["quote"]
    assert render_simulated_review(out.artifact, "ms")["label"].startswith("Semakan simulasi")  # type: ignore[index]


def test_shared_text_modules_use_the_cached_prefix(m1: tuple[Manuscript, CheckSettings]) -> None:
    ms, settings = m1
    provider = FakeAIProvider()
    for code in ("C9", "C12", "C2"):
        _review(code, ms, settings, provider)
    cached = {c["module"]: c["cached"] for c in provider.calls}
    assert cached == {"C9": True, "C12": True, "C2": False}


# ---- the whole run through the API ---------------------------------------------------------------------


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


def _profile_with_scope(client: TestClient) -> str:
    pid = create_profile(client, "journal_b")
    body = client.get(f"/api/profiles/{pid}").json()
    profile = body["profile"]
    profile["aims_and_scope_text"] = SCOPE
    r = client.put(f"/api/profiles/{pid}", json={"profile": profile, "change_note": "scope"})
    assert r.status_code == 200, r.text
    return pid


def test_full_run_with_ai_review(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    provider = FakeAIProvider(fail_modules={"C7"})
    monkeypatch.setattr("app.workers.ai_stage.get_provider", lambda: provider)
    monkeypatch.setenv("AI_PRICE_INPUT_PER_MTOK_USD", "4")
    monkeypatch.setenv("AI_PRICE_OUTPUT_PER_MTOK_USD", "20")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        ms = upload(client, "m1_quant_en")
        pa, pb = create_profile(client, "journal_a"), _profile_with_scope(client)
        r = start_run(client, ms["id"], [pa, pb])
        assert r.status_code == 200, r.text
        run = r.json()
    finally:
        get_settings.cache_clear()
    statuses = {p["module"]: p["status"] for p in run["progress"]}
    assert statuses["C7"] == "failed"
    assert all(statuses[f"C{n}"] == "done" for n in range(1, 14) if n != 7)  # C10 ran for journal B

    reports = {}
    for j in run["journals"]:
        rep = client.get(f"/api/runs/{run['id']}/report", params={"target_id": j["target_id"], "lang": "en"}).json()
        reports[j["target_id"]] = rep
        ai = rep["ai_review"]
        assert ai["available"] is True and ai["provider"] == "fake"
        assert ai["golden_thread"]["broken"] == 1
        assert ai["simulated_review"]["label"].startswith("Simulated review for self-assessment")
        assert ai["contribution"]["stated_label"] == "The contribution is stated explicitly."
        assert "PLS-SEM" in ai["method_checklists"]
        assert ai["usage"]["calls"] == len(provider.calls) and ai["usage"]["cost_usd"] is not None
        ai_issues = [i for i in rep["issues"] if i["evidence_type"] == "AI"]
        assert ai_issues and all(i["prompt_version"] for i in ai_issues)
        assert all(i["title"] and i["problem"] and i["module_name"] for i in ai_issues)
        assert not any(i["module"] == "C7" for i in ai_issues)
        cats = {c["category"]: c["status"] for c in rep["score"]["categories"]}
        assert cats["theory_argument"] == "scored" and cats["methodology_analysis"] == "scored"
        assert not any(i["evidence_type"] == "AI" and i["severity"] == "Critical" for i in rep["issues"])
        assert not any(i["evidence_type"] == "AI" for i in rep["fix_before_submitting"])
    rep_a, rep_b = (reports[j["target_id"]] for j in run["journals"])
    assert rep_a["ai_review"]["journal_fit"]["status"] == "not_checked"
    assert rep_a["ai_review"]["journal_fit"]["reason"] == "ai.no_scope_text"
    assert {c["category"]: c["status"] for c in rep_a["score"]["categories"]}["journal_fit"] == "not_checked"
    fit_b = rep_b["ai_review"]["journal_fit"]
    assert fit_b["fit"] == "Moderate" and fit_b["fit_label"] == "Moderate fit"
    assert fit_b["scope_phrases_matched"] == ["The journal publishes research"]
    # The run-level findings are copied to each journal with their own ids.
    ids_a = {i["id"] for i in rep_a["issues"] if i["module"] == "C4"}
    ids_b = {i["id"] for i in rep_b["issues"] if i["module"] == "C4"}
    assert ids_a and ids_b and not ids_a & ids_b
    assert any(i["module"] == "C10" for i in rep_b["issues"]) and not any(i["module"] == "C10" for i in rep_a["issues"])

    ms_rep = client.get(f"/api/runs/{run['id']}/report", params={"target_id": run["journals"][0]["target_id"],
                                                                 "lang": "ms"}).json()  # fmt: skip
    assert ms_rep["ai_review"]["golden_thread"]["stages"][0]["label"] == "Masalah"
    assert ms_rep["ai_review"]["simulated_review"]["label"].startswith("Semakan simulasi")

    comp = client.get(f"/api/runs/{run['id']}/comparison", params={"lang": "en"}).json()
    fits = {row["journal_name"]: row["scope_fit"] for row in comp["journals"]}
    assert any(f["status"] == "done" and f["label"] == "Moderate fit" for f in fits.values())
    assert any(f["status"] == "not_checked" for f in fits.values())

    with new_session() as db:
        events = list(db.scalars(select(UsageEvent).where(UsageEvent.run_id == run["id"])))
        by_module = {e.module for e in events}
        assert {f"C{n}" for n in range(1, 14)} <= by_module
        failed = [e for e in events if e.module == "C7"]
        assert failed and failed[0].error_key == "ai.unavailable" and failed[0].tokens_out == 0
        ok = next(e for e in events if e.module == "C4")
        assert ok.tokens_in == 1200 and ok.tokens_out == 300 and ok.ai_cost_usd and ok.ai_cost_usd > 0
        assert ok.prompt_version == "c04_literature/v1+ai_common/v1"
        # Metadata only: no manuscript text in the usage log.
        assert all(len(json.dumps([e.module, e.model, e.prompt_version, e.error_key])) < 200 for e in events)

        # Deleting the manuscript removes AI text that quotes or paraphrases it.
        rec = db.get(ManuscriptRecord, ms["id"])
        assert rec is not None
        purge_manuscript(db, rec)
        run_row = db.get(ReviewRun, run["id"])
        assert run_row is not None and run_row.ai_review is not None
        assert "golden_thread" not in run_row.ai_review and "discarded" not in run_row.ai_review
        for tg in db.scalars(select(RunTarget).where(RunTarget.run_id == run["id"])):
            assert not tg.journal_fit or "reasons" not in tg.journal_fit


def test_ai_unavailable_still_produces_the_report(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> Any:
        raise AIUnavailable("ai.unavailable")

    monkeypatch.setattr("app.workers.ai_stage.get_provider", broken)
    ms = upload(client, "m2_conceptual_en")
    run = start_run(client, ms["id"], [create_profile(client, "journal_a")], article_type="conceptual").json()
    assert run["status"] == "done"
    statuses = {p["module"]: p["status"] for p in run["progress"]}
    assert all(statuses[f"C{n}"] == "not_checked" for n in range(1, 14))
    rep = client.get(f"/api/runs/{run['id']}/report", params={"lang": "en"}).json()
    assert rep["ai_review"]["available"] is False
    assert rep["ai_review"]["reason_label"] == "The AI provider could not be reached."
    assert rep["issues"] and 0 <= rep["score"]["overall"] <= 100


def test_monthly_ai_limit_blocks_the_ai_review(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    provider = FakeAIProvider()
    monkeypatch.setattr("app.workers.ai_stage.get_provider", lambda: provider)
    ms = upload(client, "m2_conceptual_en")
    pid = create_profile(client, "journal_a")
    with new_session() as db:
        from app.core.config import get_settings

        # The development user is the one the test client acts as (other test files add more users).
        user = db.scalar(select(User).where(User.email == get_settings().dev_user_email))
        assert user is not None
        user.monthly_ai_limit_usd = 0.5
        db.add(UsageEvent(user_id=user.id, kind="ai_call", module="C1", ai_cost_usd=0.75))
        db.commit()
        uid = user.id
    try:
        run = start_run(client, ms["id"], [pid], article_type="conceptual").json()
    finally:
        with new_session() as db:
            u = db.get(User, uid)
            assert u is not None
            u.monthly_ai_limit_usd = None
            db.commit()
    statuses = {p["module"]: p["status"] for p in run["progress"]}
    assert statuses["C1"] == "not_checked" and provider.calls == []
    rep = client.get(f"/api/runs/{run['id']}/report", params={"lang": "en"}).json()
    assert rep["ai_review"]["reason"] == "ai.quota_exceeded"


# ---- A1 fallback: AI labels headings only when rule-based detection is uncertain ------------------------


def test_structure_fallback_runs_only_on_low_confidence(client: TestClient) -> None:
    from types import SimpleNamespace

    from app.core.yaml_config import load_config
    from app.models.orm import ManuscriptParse
    from app.workers.structure_stage import ai_structure_fallback, candidates

    up = upload(client, "m1_quant_en", planted=False)
    config = load_config()
    with new_session() as db:
        rec = db.get(ManuscriptRecord, up["id"])
        parse = db.get(ManuscriptParse, up["id"])
        assert rec is not None and parse is not None
        ms = Manuscript.model_validate(parse.data)
        run = SimpleNamespace(id="test-run-a01", owner_id=rec.owner_id)
        provider = FakeAIProvider()
        # Confident detection: no AI call at all.
        same = ai_structure_fallback(db, run, rec, ms, config, lambda: provider)  # type: ignore[arg-type]
        assert same is ms and provider.calls == []
        # Force the low-confidence path by raising the threshold above any possible confidence.
        strict = ConfigBundle({**config, "thresholds": {**config["thresholds"],
                                                        "structure": {**config["thresholds"]["structure"],
                                                                      "low_confidence": 1.01}}})  # fmt: skip
        strict.config_hash = config.config_hash
        new = ai_structure_fallback(db, run, rec, ms, strict, lambda: provider)  # type: ignore[arg-type]
        assert len(provider.calls) == 1
        by_ai = [s for s in new.sections if s.detected_by == "ai"]
        assert {s.kind for s in by_ai} >= {"introduction", "references"}
        assert all(s.heading_par in {i for i, _ in candidates(ms)} for s in by_ai)  # the invented number is ignored
        # Only short paragraphs were sent, never the body text.
        long_par = next(p.text for p in ms.paragraphs if len(p.text.split()) > 30)
        assert provider.calls[0]["prompt_chars"] < sum(len(t) for _, t in candidates(ms)) + 3000
        assert long_par[:60] not in str(provider.calls)
        ev = db.scalars(select(UsageEvent).where(UsageEvent.run_id == "test-run-a01")).one()
        assert ev.module == "A01" and ev.prompt_version == "a01_structure/v1"
        # A user's own correction turns the fallback off.
        rec.section_overrides = [{"par_index": by_ai[0].heading_par, "kind": "other"}]
        provider.calls.clear()
        assert ai_structure_fallback(db, run, rec, ms, strict, lambda: provider) is ms  # type: ignore[arg-type]
        assert provider.calls == []
        db.rollback()


def test_a01_reports_ai_labelled_headings() -> None:
    from app.checks.rules.a01_structure import StructureCheck
    from app.core.yaml_config import load_config

    ms, _ = review_spec(load_spec("m1_quant_en"), planted=False)
    intro = next(s for s in ms.sections if s.kind == "introduction")
    ms.sections = [s.model_copy(update={"detected_by": "ai"}) if s is intro else s for s in ms.sections]
    settings = CheckSettings(article_type=ArticleType.QUANTITATIVE, manuscript_language="en", config=load_config())
    issues = StructureCheck().run(ms, load_profile("journal_a"), settings)
    hit = [i for i in issues if i.rule_code == "A01.ai_headings"]
    assert hit and hit[0].certainty == Certainty.CHECK and hit[0].severity == Severity.SUGGESTION
    assert hit[0].params["count"] == 1
