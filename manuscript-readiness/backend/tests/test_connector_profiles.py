"""Journal profiles built by the connector, end to end through the API, with the fake web and a fake AI.

Covers requirement extraction with provenance (6.4), confirmed values across refreshes, change tracking and
notices (6.5), the manual and template routes (6.3 step 5, 6.6), refresh before a review, the multi-journal
comparison (Section 8) and the Claude provider's error handling.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.anthropic_provider import AnthropicProvider
from app.ai.base import AIRefused, AIUnavailable
from app.connectors.requirements import ExtractionOutput, SourceText, verify
from app.core.config import get_settings
from app.core.yaml_config import ConfigBundle
from app.main import create_app
from app.models.db import new_session
from app.models.issue import Certainty
from app.models.orm import FetchedPage, UsageEvent
from app.models.profile import JournalProfile
from app.models.settings import ArticleType, CheckSettings
from app.workers.pipeline import review_manuscript
from tests.connector_fakes import CONTACT, FakeProvider, Reply, fake_settings, make_client, page, standard_web
from tests.fixtures.build_fixtures import build_one, load_spec

PROFILES = Path(__file__).resolve().parent / "fixtures" / "profiles"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SPRINGER_HOME = "http://www.springer.com/business+%26+management/business+for+professionals/journal/11187"
GUIDE_URL = "https://link.springer.com/journal/11187/submission-guidelines"
INVENTED = "A structured abstract with the headings Purpose, Design and Findings is required."


def _page_no(user: str, fragment: str) -> int:
    pages = {int(n): url for n, url in re.findall(r"\[Page (\d+)\] URL: (\S+)", user)}
    return next(n for n, u in pages.items() if fragment in u)


def springer_answer(user: str) -> dict[str, Any]:
    """What a model might answer for the Springer guidelines: mostly right, one invented, one wrong number."""
    g = _page_no(user, "submission-guidelines")
    m = re.search(r"no longer than ([\d,]+) words, including references", user)
    limit = m.group(1) if m else "8,000"
    sentence = f"Texts should, normally, be no longer than {limit} words, including references."

    def v(field: str, value: str, src: str, conf: str = "High") -> dict[str, Any]:
        return {"field": field, "value": value, "source_sentence": src, "page_number": g, "confidence": conf,
                "confidence_reason": "stated"}  # fmt: skip

    return {
        "values": [
            v("word_limit.max", limit.replace(",", ""), sentence, "Medium"),
            v("word_limit.counts_references", "true", sentence),
            v("abstract.max_words", "250", "Please provide an abstract of 150 to 250 words."),
            v("keywords.min", "4", "Please provide 4 to 6 keywords which can be used for indexing purposes."),
            v("keywords.max", "6", "Please provide 4 to 6 keywords which can be used for indexing purposes."),
            v(
                "required_declarations",
                "data_availability",
                "All original research must include a data availability statement.",
            ),
            v("abstract.structured", "true", INVENTED),  # not on the page: must be dropped
            v("title.max_words", "15", "Please provide an abstract of 150 to 250 words."),  # number not in sentence
        ]
    }


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, config: ConfigBundle) -> SimpleNamespace:
    web = standard_web()
    settings = get_settings()
    monkeypatch.setattr(settings, "contact_email", CONTACT)
    monkeypatch.setattr(settings, "render_js_pages", False)

    def factory(*_a: Any, **_k: Any):  # type: ignore[no-untyped-def]
        return make_client(web, config, settings)

    monkeypatch.setattr("app.connectors.service.PoliteClient", factory)
    monkeypatch.setattr("app.api.journals.PoliteClient", factory)
    provider = FakeProvider(springer_answer)
    monkeypatch.setattr("app.connectors.service.get_provider", lambda _s: provider)
    return SimpleNamespace(web=web, provider=provider, settings=settings)


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture(autouse=True)
def _fresh_profiles() -> None:
    """Connecting reuses a profile with the same ISSN: start every test without earlier profiles."""
    from sqlalchemy import update

    from app.models.orm import JournalProfileRecord, utcnow

    with new_session() as db:
        db.execute(update(JournalProfileRecord).where(JournalProfileRecord.deleted_at.is_(None)).values(deleted_at=utcnow()))
        db.commit()


def candidate(issn: str, title: str, publisher: str, homepage: str | None) -> dict[str, Any]:
    return {"title": title, "publisher": publisher, "issn_print": issn, "homepage_url": homepage}


def connect(client: TestClient, cand: dict[str, Any], **extra: Any) -> dict[str, Any]:
    r = client.post("/api/journals/connect", json={"candidate": cand, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def profile(client: TestClient, pid: str) -> dict[str, Any]:
    r = client.get(f"/api/profiles/{pid}")
    assert r.status_code == 200, r.text
    return r.json()["profile"]


def springer(client: TestClient) -> dict[str, Any]:
    return connect(
        client, candidate("0921-898X", "Small Business Economics", "Springer Science+Business Media", SPRINGER_HOME)
    )


# ---------------------------------------------------------------- without a contact email


def test_connector_refuses_without_contact_email(client: TestClient) -> None:
    r = client.get("/api/journals/search", params={"q": "Technovation"})
    assert r.status_code == 503
    assert r.json()["detail"]["message_key"] == "connector.no_contact_email"
    status = client.get("/api/journals/status").json()
    assert status["connector_configured"] is False


# ---------------------------------------------------------------- search, connect, extract


def test_search_through_api(client: TestClient, env: SimpleNamespace) -> None:
    r = client.get("/api/journals/search", params={"q": "0921-898X"})
    assert r.status_code == 200, r.text
    [c] = r.json()["candidates"]
    assert c["title"] == "Small Business Economics"


def test_connect_extracts_requirements_with_provenance(client: TestClient, env: SimpleNamespace) -> None:
    out = springer(client)
    job = client.get(f"/api/journals/jobs/{out['job']['id']}").json()
    assert job["status"] == "done" and job["outcome"] == "connected"
    p = profile(client, out["profile_id"])
    prov = p["field_provenance"]

    assert p["word_limit"]["max"] == 8000 and p["word_limit"]["counts_references"] is True
    assert prov["word_limit.max"]["url"] == GUIDE_URL
    assert prov["word_limit.max"]["retrieved_at"]
    assert prov["word_limit.max"]["confidence"] == "Medium" and prov["word_limit.max"]["method"] == "auto_extracted"
    assert "8,000 words" in prov["word_limit.max"]["source_sentence"]
    assert p["keywords"] == p["keywords"] | {"min": 4, "max": 6}
    assert p["required_declarations"] == ["data_availability"]

    assert p["abstract"]["structured"] in (None, False)  # invented value dropped
    dropped = {d["field"]: d["reason"] for d in p["extraction"]["dropped"]}
    assert dropped["abstract.structured"] == "source_sentence_not_found"
    assert prov["title.max_words"]["confidence"] == "Low"  # 15 is not in its sentence
    assert "number_not_in_source_sentence" in prov["title.max_words"]["notes"]

    assert p["extraction"]["prompt_version"] == "requirement_extraction/v1"
    assert p["last_verified_date"] and p["verified_by"]
    pages = {s["page_type"]: s for s in p["source_pages"]}
    assert pages["author_guidelines"]["url"] == GUIDE_URL and pages["author_guidelines"]["content_hash"]
    with new_session() as db:
        ev = db.scalars(select(UsageEvent).where(UsageEvent.module == "connector.extraction")).all()[-1]
        assert ev.prompt_version == "requirement_extraction/v1" and ev.tokens_in == 1000 and ev.tokens_out == 200


def test_no_text_sent_to_ai_beyond_public_pages(client: TestClient, env: SimpleNamespace) -> None:
    springer(client)
    _system, user = env.provider.calls[-1]
    assert "Small Business Economics" in user and GUIDE_URL in user  # only the journal's public pages


def test_unchanged_pages_skip_extraction(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    n = len(env.provider.calls)
    r = client.post(f"/api/profiles/{pid}/refresh")
    assert r.status_code == 200, r.text
    assert len(env.provider.calls) == n  # same content hash: no new AI call


def test_medium_confidence_gives_check_not_fail(client: TestClient, env: SimpleNamespace, config: ConfigBundle) -> None:
    from app.parsing.parse import parse_docx

    p = JournalProfile.model_validate(profile(client, springer(client)["profile_id"]))
    p = p.model_copy(update={"word_limit": p.word_limit.model_copy(update={"max": 100})})
    ms = parse_docx(build_one(load_spec("m1_quant_en"), planted=True), config)
    settings = CheckSettings(run_id="t", article_type=ArticleType.QUANTITATIVE, report_language="en",
                             manuscript_language="en", config=config)  # fmt: skip
    over = [i for i in review_manuscript(ms, p, settings) if i.rule_code == "A02.total_over_max"]
    assert over and over[0].certainty == Certainty.CHECK  # Medium: "Check", never "Fail"
    confirmed = p.model_copy(deep=True)
    confirmed.field_provenance["word_limit.max"].confirmed_by_user = True
    over = [i for i in review_manuscript(ms, confirmed, settings) if i.rule_code == "A02.total_over_max"]
    assert over[0].certainty == Certainty.CONFIRMED


# ---------------------------------------------------------------- confirmation, changes, notices


def upload(client: TestClient, spec_id: str = "m1_quant_en") -> str:
    data = build_one(load_spec(spec_id), planted=True)
    r = client.post("/api/manuscripts", files={"file": (f"{spec_id}.docx", data, DOCX)})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def run_review(client: TestClient, ms_id: str, profile_ids: list[str]) -> dict[str, Any]:
    r = client.post("/api/runs", json={"manuscript_id": ms_id, "profile_ids": profile_ids, "article_type": "quantitative",
                                       "report_language": "en", "notice_acknowledged": True})  # fmt: skip
    assert r.status_code == 200, r.text
    return client.get(f"/api/runs/{r.json()['id']}").json()


def change_guidelines(env: SimpleNamespace, new_limit: str = "7,000") -> None:
    body = page("springer_11187_submission_guidelines.html").replace(b"8,000 words", new_limit.encode() + b" words")
    env.web.add(GUIDE_URL, Reply(body=body))


def test_guideline_change_is_tracked_and_reviewers_notified(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    run_review(client, upload(client), [pid])
    change_guidelines(env)
    assert client.post(f"/api/profiles/{pid}/refresh").status_code == 200
    p = profile(client, pid)
    assert p["word_limit"]["max"] == 7000
    changes = client.get(f"/api/profiles/{pid}/changes").json()
    latest = changes[0]["changes"]
    wl = next(c for c in latest if c["field"] == "word_limit.max")
    assert wl["old"] == 8000 and wl["new"] == 7000 and "7,000 words" in wl["source_sentence"]
    notes = client.get("/api/notifications").json()
    assert any(n["kind"] == "profile_changed" and n["params"]["profile_id"] == pid for n in notes)
    n = next(n for n in notes if n["params"]["profile_id"] == pid)
    assert client.post(f"/api/notifications/{n['id']}/read").status_code == 200


def test_confirmed_value_survives_refresh_until_its_sentence_changes(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    assert client.post(f"/api/profiles/{pid}/confirm", json={"fields": ["word_limit.max"]}).status_code == 200
    env.web.add(
        "https://link.springer.com/journal/11187/aims-and-scope",
        Reply(body=page("springer_11187_aims_and_scope.html") + b"<p>New aims text.</p>"),
    )
    client.post(f"/api/profiles/{pid}/refresh")
    p = profile(client, pid)
    assert p["word_limit"]["max"] == 8000 and p["field_provenance"]["word_limit.max"]["confirmed_by_user"] is True
    change_guidelines(env, "9,000")
    client.post(f"/api/profiles/{pid}/refresh")
    p = profile(client, pid)
    assert p["word_limit"]["max"] == 9000  # the sentence changed, so the new value replaces the confirmed one
    assert p["field_provenance"]["word_limit.max"]["confirmed_by_user"] is False


def test_manual_value_is_never_overwritten(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    p = profile(client, pid)
    p["keywords"]["max"] = 5
    r = client.put(f"/api/profiles/{pid}", json={"profile": p, "visibility": "private", "change_note": "editor said 5"})
    assert r.status_code == 200, r.text
    change_guidelines(env, "6,500")
    client.post(f"/api/profiles/{pid}/refresh")
    p = profile(client, pid)
    assert p["keywords"]["max"] == 5 and p["field_provenance"]["keywords.max"]["method"] == "manual"


# ---------------------------------------------------------------- blocked sites, manual route, templates

EMERALD = candidate("1462-6004", "Journal of Small Business and Enterprise Development", "Emerald Publishing Limited",
                    "http://www.emeraldinsight.com/1462-6004.htm")  # fmt: skip
PASTED = (
    "Author guidelines. Articles submitted to the journal should be between 4000 and 7000 words in length, "
    "including all text, references and appendices. Authors must supply a structured abstract of no more than "
    "250 words, set out under 4 to 7 sub-headings: Purpose; Design/methodology/approach; Findings; Originality."
)


def pasted_answer(user: str) -> dict[str, Any]:
    sent = ("Articles submitted to the journal should be between 4000 and 7000 words in length, including all text, "
            "references and appendices.")  # fmt: skip
    return {"values": [{"field": "word_limit.max", "value": "7000", "source_sentence": sent, "page_number": 1,
                        "confidence": "High", "confidence_reason": "stated"}]}  # fmt: skip


def test_blocked_site_marks_journal_and_manual_text_completes_it(client: TestClient, env: SimpleNamespace) -> None:
    out = connect(client, EMERALD)
    pid = out["profile_id"]
    job = client.get(f"/api/journals/jobs/{out['job']['id']}").json()
    assert job["outcome"] in ("not_accessible", "not_accessible_no_ai")
    assert profile(client, pid)["connector"]["blocked_sites"]
    env.provider.answer = pasted_answer
    r = client.post(f"/api/profiles/{pid}/manual-text", json={"text": PASTED})
    assert r.status_code == 200, r.text
    p = profile(client, pid)
    assert p["word_limit"]["max"] == 7000
    assert p["field_provenance"]["word_limit.max"]["url"].startswith("manual_paste")
    assert any(s["page_type"] == "manual" for s in p["source_pages"])


def test_manual_text_too_short(client: TestClient, env: SimpleNamespace) -> None:
    pid = connect(client, EMERALD)["profile_id"]
    r = client.post(f"/api/profiles/{pid}/manual-text", json={"text": "Too short."})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "connector.manual_too_short"


def test_manual_text_without_ai_keeps_the_text(client: TestClient, env: SimpleNamespace) -> None:
    pid = connect(client, EMERALD)["profile_id"]
    env.provider.error = AIUnavailable("ai.not_configured", "no key")
    r = client.post(f"/api/profiles/{pid}/manual-text", json={"text": PASTED})
    job = client.get(f"/api/journals/jobs/{r.json()['id']}").json()
    assert job["outcome"] == "pasted_no_ai"
    assert any(s["step"] == "extraction" and s["status"] == "not_available" for s in job["steps"])
    assert PASTED in profile(client, pid)["source_text"]


def test_manual_upload_pdf_refuses_wrong_type(client: TestClient, env: SimpleNamespace) -> None:
    pid = connect(client, EMERALD)["profile_id"]
    r = client.post(f"/api/profiles/{pid}/manual-file", files={"file": ("guide.exe", b"MZ...", "application/octet-stream")})
    assert r.status_code == 415


def test_template_fills_empty_fields_as_check(client: TestClient, env: SimpleNamespace) -> None:
    templates = client.get("/api/journals/templates").json()
    assert any(t["id"] == "elsevier" for t in templates)
    pid = connect(
        client, candidate("0166-4972", "Technovation", "Elsevier BV", "https://www.journals.elsevier.com/technovation")
    )["profile_id"]
    r = client.post(f"/api/profiles/{pid}/template", json={"template_id": "elsevier"})
    assert r.status_code == 200, r.text
    p = profile(client, pid)
    hl = p["field_provenance"]["highlights.max_characters_each"]
    assert p["highlights"]["max_characters_each"] == 85
    assert hl["method"] == "template" and hl["confidence"] == "Low" and hl["confirmed_by_user"] is False


def test_sources_endpoint_lists_every_page_with_status(client: TestClient, env: SimpleNamespace) -> None:
    pid = connect(client, EMERALD)["profile_id"]
    rows = client.get(f"/api/profiles/{pid}/sources").json()["pages"]
    assert rows and all(r["retrieved_at"] and r["access_status"] for r in rows)
    assert any(r["access_status"] in ("bot_challenge", "blocked") for r in rows)


# ---------------------------------------------------------------- reviews: refresh first, rerun, comparison


def test_review_refreshes_connected_journal_first(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    with new_session() as db:
        from app.models.orm import JournalProfileRecord

        rec = db.get(JournalProfileRecord, pid)
        rec.last_fetched_at = rec.last_fetched_at.replace(year=rec.last_fetched_at.year - 1)
        db.commit()
    before = len(env.web.hits("link.springer.com"))
    run = run_review(client, upload(client), [pid])
    assert run["status"] == "done"
    steps = {p["module"]: p["status"] for p in run["progress"]}
    assert steps["journal_refresh"] == "done"
    assert len(env.web.hits("link.springer.com")) > before


def test_recent_fetch_is_not_repeated_before_review(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    before = len(env.web.hits("link.springer.com"))
    run_review(client, upload(client), [pid])
    assert len(env.web.hits("link.springer.com")) == before


def test_rerun_uses_newest_profile_version(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    run = run_review(client, upload(client), [pid])
    change_guidelines(env, "6,000")
    client.post(f"/api/profiles/{pid}/refresh")
    r = client.post(f"/api/runs/{run['id']}/rerun", json={"notice_acknowledged": True})
    assert r.status_code == 200, r.text
    assert r.json()["journals"][0]["profile_version"] > run["journals"][0]["profile_version"]


def _manual_profile(client: TestClient, name: str) -> str:
    body = {"profile": json.loads((PROFILES / f"{name}.json").read_text("utf-8")), "visibility": "private"}
    r = client.post("/api/profiles", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_multi_journal_comparison(client: TestClient) -> None:
    ids = [_manual_profile(client, n) for n in ("journal_a", "journal_b", "journal_c")]
    short = json.loads((PROFILES / "journal_a.json").read_text("utf-8"))
    short["journal_name"], short["word_limit"]["max"] = "Journal D (short papers)", 1000
    r = client.post("/api/profiles", json={"profile": short, "visibility": "private"})
    assert r.status_code == 200, r.text
    ids.append(r.json()["id"])
    run = run_review(client, upload(client), ids)
    r = client.get(f"/api/runs/{run['id']}/comparison", params={"lang": "en"})
    assert r.status_code == 200, r.text
    comp = r.json()
    rows = comp["journals"]
    assert len(rows) == 4
    assert [len(x["changes"]) for x in rows] == sorted(len(x["changes"]) for x in rows)  # fewest changes first
    assert [x["rank"] for x in rows] == [1, 2, 3, 4]
    assert "not estimate the chance of acceptance" in comp["notice"]
    for x in rows:
        assert x["effort"] in ("Low", "Medium", "High")
        assert x["scope_fit"]["status"] == "not_checked"  # no AI provider in the tests
        assert set(x["compliance_counts"]) >= {"pass", "check", "fail"}
        for ch in x["changes"]:
            assert ch["label"] and "{" not in ch["label"] and ch["certainty"] in ("required", "check")
    labels = [c["label"] for x in rows for c in x["changes"]]
    assert "Change from author-date citations to numbered citations" in labels
    assert any(lbl.startswith("Shorten the abstract by at least") for lbl in labels)
    cut = next(c for x in rows for c in x["changes"] if c["key"] == "cut_words")
    assert cut["label"].startswith("Cut at least") and "limit 1,000" in cut["label"]
    ms = client.get(f"/api/runs/{run['id']}/comparison", params={"lang": "ms"}).json()
    assert ms["notice"] != comp["notice"]
    export = client.get(f"/api/runs/{run['id']}/export.json").json()
    assert export["comparison"]["journals"][0]["journal_name"] == rows[0]["journal_name"]


def test_report_journal_panel_shows_not_checked_for_manual_profile(client: TestClient) -> None:
    pid = _manual_profile(client, "journal_a")
    run = run_review(client, upload(client), [pid])
    rep = client.get(f"/api/runs/{run['id']}/report").json()
    panel = rep["journal"]
    assert {i["status"] for i in panel["indexing"]} == {"not_checked"}
    assert all(i["status_label"] == "Not checked" for i in panel["indexing"])
    assert panel["legitimacy_warnings"] == []
    assert all(n["feature"] not in ("multi_journal_comparison", "indexing_checks") for n in rep["not_available"])


# ---------------------------------------------------------------- extraction checks (unit)


def test_verbatim_text_must_be_on_the_page() -> None:
    from datetime import UTC, datetime

    page_text = "Aims and scope. The journal publishes research on small business and entrepreneurship."
    src = [SourceText("https://j.example/aims", datetime.now(UTC), page_text, "aims_scope")]
    out = ExtractionOutput.model_validate({"values": [
        {"field": "aims_and_scope_text", "value": "The journal publishes research on small business and entrepreneurship.",
         "source_sentence": "The journal publishes research on small business and entrepreneurship.", "page_number": 1,
         "confidence": "High", "confidence_reason": "verbatim"},
        {"field": "ai_use_policy_text", "value": "Authors may not use generative AI.",
         "source_sentence": "Authors may not use generative AI.", "page_number": 1, "confidence": "High",
         "confidence_reason": "x"},
        {"field": "keywords.max", "value": "6", "source_sentence": "Aims and scope.", "page_number": 2,
         "confidence": "High", "confidence_reason": "x"},
    ]})  # fmt: skip
    accepted, dropped = verify(out, src, 90)
    assert set(accepted) == {"aims_and_scope_text"}
    reasons = {d["field"]: d["reason"] for d in dropped}
    assert reasons == {"ai_use_policy_text": "source_sentence_not_found", "keywords.max": "page_number_out_of_range"}


def test_conflicting_values_become_low_confidence() -> None:
    from datetime import UTC, datetime

    text = "Papers should not exceed 8000 words. The maximum length is 9000 words including references."
    src = [SourceText("https://j.example/g", datetime.now(UTC), text, "author_guidelines")]
    out = ExtractionOutput.model_validate({"values": [
        {"field": "word_limit.max", "value": "8000", "source_sentence": "Papers should not exceed 8000 words.",
         "page_number": 1, "confidence": "High", "confidence_reason": "x"},
        {"field": "word_limit.max", "value": "9000",
         "source_sentence": "The maximum length is 9000 words including references.", "page_number": 1,
         "confidence": "High", "confidence_reason": "x"},
    ]})  # fmt: skip
    accepted, _ = verify(out, src, 90)
    f = accepted["word_limit.max"]
    assert f.provenance.confidence == "Low" and any(n.startswith("conflicting_values") for n in f.notes)


def test_list_marker_is_dropped_from_source_sentence() -> None:
    from datetime import UTC, datetime

    text = "Manuscript length\n- Texts should, normally, be no longer than 8,000 words, including references."
    src = [SourceText("https://j.example/g", datetime.now(UTC), text, "author_guidelines")]
    sentence = "- Texts should, normally, be no longer than 8,000 words, including references."
    out = ExtractionOutput.model_validate({"values": [
        {"field": "word_limit.max", "value": "8000", "source_sentence": sentence, "page_number": 1,
         "confidence": "Medium", "confidence_reason": "x"},
    ]})  # fmt: skip
    accepted, _ = verify(out, src, 90)
    assert accepted["word_limit.max"].provenance.source_sentence.startswith("Texts should")


# ---------------------------------------------------------------- Claude provider (no network)


class _FakeMessages:
    def __init__(self, behaviour: Any):
        self.behaviour = behaviour
        self.kwargs: list[dict[str, Any]] = []

    def parse(self, **kw: Any) -> Any:
        self.kwargs.append(kw)
        if isinstance(self.behaviour, Exception):
            raise self.behaviour
        return self.behaviour


def _fake_sdk(behaviour: Any) -> SimpleNamespace:
    m = _FakeMessages(behaviour)
    return SimpleNamespace(messages=m, beta=SimpleNamespace(messages=m))


def _response(stop: str = "end_turn", parsed: Any = None) -> SimpleNamespace:
    return SimpleNamespace(stop_reason=stop, parsed_output=parsed, model="claude-test",
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5))  # fmt: skip


def test_claude_not_configured_without_key_or_model() -> None:
    with pytest.raises(AIUnavailable) as e:
        AnthropicProvider(fake_settings(ai_model="", anthropic_api_key="x"))
    assert e.value.key == "ai.not_configured"
    with pytest.raises(AIUnavailable):
        AnthropicProvider(fake_settings(ai_model="claude-opus-5-5", anthropic_api_key=""))


def test_claude_request_has_no_temperature_and_uses_fallback() -> None:
    sdk = _fake_sdk(_response(parsed=ExtractionOutput(values=[])))
    prov = AnthropicProvider(fake_settings(ai_model="claude-opus-5-5", ai_temperature=0.2, ai_effort="high"), client=sdk)
    res = prov.complete_json("s", "u", ExtractionOutput)
    kw = sdk.messages.kwargs[0]
    assert "temperature" not in kw
    assert kw["fallbacks"] == "default" and kw["output_config"] == {"effort": "high"}
    assert res.tokens_in == 10 and res.model == "claude-test"


def test_claude_refusal_and_errors() -> None:
    import anthropic

    s = fake_settings(ai_model="claude-opus-5-5")
    with pytest.raises(AIRefused):
        AnthropicProvider(s, client=_fake_sdk(_response(stop="refusal"))).complete_json("s", "u", ExtractionOutput)
    req = httpx.Request("POST", "https://api.anthropic.example/v1/messages")
    for status, exc_type, key in [
        (401, anthropic.AuthenticationError, "ai.auth_failed"),
        (404, anthropic.NotFoundError, "ai.model_not_found"),
        (429, anthropic.RateLimitError, "ai.rate_limited"),
    ]:
        err = exc_type("x", response=httpx.Response(status, request=req), body=None)
        with pytest.raises(AIUnavailable) as e:
            AnthropicProvider(s, client=_fake_sdk(err)).complete_json("s", "u", ExtractionOutput)
        assert e.value.key == key


def test_claude_truncated_output_is_retried_once() -> None:
    sdk = _fake_sdk(_response(stop="max_tokens"))
    from app.ai.base import AIInvalidOutput

    with pytest.raises(AIInvalidOutput) as e:
        AnthropicProvider(fake_settings(ai_model="claude-opus-5-5"), client=sdk).complete_json("s", "u", ExtractionOutput)
    assert e.value.key == "ai.output_truncated" and len(sdk.messages.kwargs) == 2


def test_pages_stored_for_profile(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    with new_session() as db:
        rows = db.scalars(select(FetchedPage).where(FetchedPage.profile_id == pid)).all()
        assert any(r.raw_key and r.content_hash for r in rows)


def test_requirements_view_states(client: TestClient, env: SimpleNamespace) -> None:
    pid = springer(client)["profile_id"]
    r = client.get(f"/api/profiles/{pid}/requirements")
    assert r.status_code == 200, r.text
    body = r.json()
    rows = {x["field"]: x for x in body["rows"]}
    assert body["guidelines_read"] is True and body["extraction"]["prompt_version"] == "requirement_extraction/v1"
    assert rows["word_limit.max"]["state"] == "check" and rows["word_limit.max"]["value"] == 8000
    assert "8,000 words" in rows["word_limit.max"]["source_sentence"] and rows["word_limit.max"]["url"] == GUIDE_URL
    assert rows["abstract.max_words"]["state"] == "auto"
    assert rows["abstract.structured"]["state"] == "not_stated"  # the invented value was dropped
    assert rows["highlights.required"]["state"] == "not_stated"
    client.post(f"/api/profiles/{pid}/confirm", json={"fields": ["word_limit.max"]})
    rows = {x["field"]: x for x in client.get(f"/api/profiles/{pid}/requirements").json()["rows"]}
    assert rows["word_limit.max"]["state"] == "confirmed"


def test_requirements_view_for_manual_profile(client: TestClient) -> None:
    pid = _manual_profile(client, "journal_a")
    rows = {x["field"]: x for x in client.get(f"/api/profiles/{pid}/requirements").json()["rows"]}
    assert rows["word_limit.max"]["state"] == "manual"
    assert all(x["state"] in ("manual", "not_provided") for x in rows.values())


def test_failed_first_retrieval_offers_manual_route(
    client: TestClient, env: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new profile is "pending" while its first retrieval runs; if that job fails it becomes "not accessible"."""
    from app.models.orm import JournalProfileRecord

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("simulated crash")

    monkeypatch.setattr("app.connectors.service.retrieve", boom)
    out = springer(client)
    job = client.get(f"/api/journals/jobs/{out['job']['id']}").json()
    assert job["status"] == "failed"
    with new_session() as db:
        assert db.get(JournalProfileRecord, out["profile_id"]).connector_status == "not_accessible"


def test_new_profile_is_pending_until_retrieval_finishes(
    client: TestClient, env: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.connectors.service as service
    from app.models.orm import JournalProfileRecord

    seen: list[str] = []
    real = service.retrieve

    def spy(db: Any, *a: Any, **k: Any) -> Any:
        seen.append(db.get(JournalProfileRecord, a[3]).connector_status)  # a[3] is the profile id
        return real(db, *a, **k)

    monkeypatch.setattr(service, "retrieve", spy)
    out = springer(client)
    assert seen == ["pending"]
    with new_session() as db:
        assert db.get(JournalProfileRecord, out["profile_id"]).connector_status in ("connected", "partial")


def test_open_access_status_carries_source_and_date(client: TestClient, env: SimpleNamespace) -> None:
    out = springer(client)
    prov = profile(client, out["profile_id"])["field_provenance"]["open_access.is_oa"]
    assert prov["method"] == "database" and prov["retrieved_at"]
    assert prov["url"].startswith("https://openalex.org/") and prov["source_sentence"].startswith("OpenAlex")


def test_declaration_codes_are_named_in_the_report_language() -> None:
    from app.reports.builder import _code_list_label

    assert _code_list_label(["data_availability", "funding"], "en") == "Data availability statement, " + _code_list_label(
        ["funding"], "en"
    )
    assert "data_availability" not in (_code_list_label(["data_availability"], "ms") or "")
    assert _code_list_label(["APA 7"], "en") is None and _code_list_label(8000, "en") is None
