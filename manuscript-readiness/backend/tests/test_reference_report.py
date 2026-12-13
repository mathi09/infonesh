"""The reference part of the report: verification table, counts, retraction rows and the type statistics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.analysis.reference_stats import database_type_group
from app.main import create_app
from app.models.orm import ReviewRun
from app.models.refcheck import Candidate, Difference, ReferenceCheck, ReferenceVerification, RefSnapshot, Retraction, Update
from app.reports.references import reference_section
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.refs_fakes import FakeBibliographicWeb, make_refs_client

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PROFILES = Path(__file__).resolve().parent / "fixtures" / "profiles"


def _run(client: TestClient, lang: str = "en") -> tuple[dict[str, Any], dict[str, Any]]:
    data = build_one(load_spec("m1_quant_en"), planted=True)
    ms = client.post("/api/manuscripts", files={"file": ("m.docx", data, DOCX)}).json()
    profile = json.loads((PROFILES / "journal_a.json").read_text("utf-8"))
    pid = client.post("/api/profiles", json={"profile": profile}).json()["id"]
    run = client.post(
        "/api/runs",
        json={
            "manuscript_id": ms["id"],
            "profile_ids": [pid],
            "article_type": "quantitative",
            "report_language": lang,
            "notice_acknowledged": True,
        },
    ).json()
    assert run["status"] == "done"
    return ms, client.get(f"/api/runs/{run['id']}/report").json()


def test_report_lists_every_reference_with_its_result(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    web = FakeBibliographicWeb()
    monkeypatch.setattr("app.workers.reference_stage.PoliteClient", lambda config=None: make_refs_client(web, config))
    _, report = _run(TestClient(create_app()))
    rv = report["reference_verification"]
    assert rv["available"] is True
    assert sum(rv["counts"].values()) == len(rv["rows"]) == report["reference_stats"]["total"]
    assert rv["counts"]["verified"] > 0 and rv["counts"]["not_found"] > 0
    assert all(r["reference"] for r in rv["rows"])  # the entry text is shown with each result
    for row in rv["rows"]:
        if row["status"] in ("verified", "minor_mismatch", "doi_missing"):
            rec = row["record"]
            assert rec["source_label"] in ("Crossref", "OpenAlex") and rec["retrieved_at"]  # source and date
        if row["status"] == "not_found":
            assert row["summary"] == "Not found in Crossref or OpenAlex: please check this reference"
            assert row["record"] is None
        if row["status"] == "doi_missing":
            assert row["suggested_doi"] and row["suggested_doi_url"].startswith("https://doi.org/")
    # the planted fake reference (Halim 2021) is one of the not-found rows
    assert any("Halim" in r["reference"] and r["status"] == "not_found" for r in rv["rows"])
    assert "fabricat" not in json.dumps(rv).lower()
    features = {f["feature"] for f in report["not_available"]}
    assert not features & {"reference_verification", "retraction_check", "reference_charts"}
    stats = report["reference_stats"]
    assert stats["type_source"]["database"] > 0
    assert stats["type_source"]["database"] + stats["type_source"]["reference_text"] == stats["total"]


def test_report_in_malay_uses_the_malay_wording(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    web = FakeBibliographicWeb()
    monkeypatch.setattr("app.workers.reference_stage.PoliteClient", lambda config=None: make_refs_client(web, config))
    _, report = _run(TestClient(create_app()), lang="ms")
    rv = report["reference_verification"]
    assert rv["title"] == "Pengesahan rujukan"
    nf = next(r for r in rv["rows"] if r["status"] == "not_found")
    assert nf["summary"] == "Tidak ditemui dalam Crossref atau OpenAlex: sila semak rujukan ini"


def test_without_contact_email_the_section_says_not_checked() -> None:
    _, report = _run(TestClient(create_app()))  # tests run with CONTACT_EMAIL empty
    rv = report["reference_verification"]
    assert rv["available"] is False and "CONTACT_EMAIL" in rv["reason"] and rv["rows"] == []
    assert report["reference_stats"]["type_source"]["database"] == 0  # types fall back to the reference text


def test_deleting_the_manuscript_deletes_the_reference_results(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    web = FakeBibliographicWeb()
    monkeypatch.setattr("app.workers.reference_stage.PoliteClient", lambda config=None: make_refs_client(web, config))
    client = TestClient(create_app())
    ms, report = _run(client)
    assert client.delete(f"/api/manuscripts/{ms['id']}").status_code == 200
    after = client.get(f"/api/runs/{report['run']['id']}/report").json()["reference_verification"]
    assert after["available"] is False and after["rows"] == [] and "deleted" in after["reason"]


def _verification() -> ReferenceVerification:
    notice = Update(
        type="retraction", label="Retraction", source="retraction-watch", date="2010-02-06T00:00:00", notice_doi="10.1/r"
    )
    match = Candidate(source="crossref", doi="10.1/a", title="A study", authors=["Lee"], years=[1998], retrieved_at="x")
    return ReferenceVerification(
        checks=[
            ReferenceCheck(
                ref_index=0,
                status="verified",
                found_in="crossref",
                method="doi",
                match=match,
                retraction=Retraction(status="retracted", notices=[notice], source="crossref"),
            ),
            ReferenceCheck(
                ref_index=1,
                status="minor_mismatch",
                found_in="openalex",
                method="search",
                match=Candidate(source="openalex", title="B", years=[2001], type="book"),
                differences=[Difference(field="year", reference="2000", database="2001")],
            ),
            ReferenceCheck(ref_index=2, status="not_checked", reason="crossref_rate_limited"),
        ],
        entries=[RefSnapshot(index=i, raw=f"Entry {i}") for i in range(3)],
    )


def test_retraction_rows_name_the_notice_and_its_source() -> None:
    run = ReviewRun(reference_checks=_verification().model_dump(mode="json"), content_purged=False)
    rv = reference_section(run, "en")
    assert rv["counts"] == {"verified": 1, "minor_mismatch": 1, "doi_missing": 0, "not_found": 0, "not_checked": 1}
    assert rv["retractions"]["retracted"] == 1
    row = rv["rows"][0]
    assert row["retraction"]["status_label"] == "Retracted"
    n = row["retraction"]["notices"][0]
    assert (
        n["source_label"] == "Retraction Watch" and n["date"] == "2010-02-06" and n["notice_url"] == "https://doi.org/10.1/r"
    )
    assert row["summary"] == "Found in Crossref by DOI"
    assert rv["rows"][1]["differences"][0]["field_label"] == "Year"
    assert "slow down" in rv["rows"][2]["summary"]


def test_database_type_is_used_only_when_clear() -> None:
    v = _verification()
    assert database_type_group(v.checks[1]) == "books"  # OpenAlex "book"
    article = ReferenceCheck(
        ref_index=3, status="verified", match=Candidate(source="openalex", type="article"), found_in="openalex"
    )
    assert database_type_group(article) is None  # OpenAlex "article" also covers conference papers
    assert database_type_group(v.checks[2]) is None  # not checked


def test_database_text_is_cleaned_for_display() -> None:
    v = _verification()
    v.checks[0].match.title = "Cloud <i>adoption</i> &amp;amp; readiness"  # type: ignore[union-attr]
    v.checks[0].match.container = "Technology &amp; Applications"  # type: ignore[union-attr]
    rv = reference_section(ReviewRun(reference_checks=v.model_dump(mode="json"), content_purged=False), "en")
    rec = rv["rows"][0]["record"]
    assert rec["title"] == "Cloud adoption & readiness" and rec["container"] == "Technology & Applications"
