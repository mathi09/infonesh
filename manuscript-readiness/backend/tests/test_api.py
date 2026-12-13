"""End-to-end API flow with the synchronous job backend and a temporary database."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core import storage
from app.main import create_app
from app.models.db import new_session
from app.models.orm import IssueRecord, ManuscriptRecord, PriorPaper, utcnow
from app.workers.retention import purge_expired
from tests.fixtures.build_fixtures import build_one, load_spec

PROFILES = Path(__file__).resolve().parent / "fixtures" / "profiles"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


def upload(client: TestClient, spec_id: str, planted: bool = True, version_of: str | None = None) -> dict[str, Any]:
    data = build_one(load_spec(spec_id), planted=planted)
    form = {"version_of": version_of} if version_of else {}
    r = client.post("/api/manuscripts", files={"file": (f"{spec_id}.docx", data, DOCX)}, data=form)
    assert r.status_code == 200, r.text
    return r.json()


def create_profile(client: TestClient, name: str) -> str:
    body = {"profile": json.loads((PROFILES / f"{name}.json").read_text("utf-8")), "visibility": "private"}
    r = client.post("/api/profiles", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def start_run(client: TestClient, manuscript_id: str, profile_ids: list[str], **extra: Any) -> Any:
    body = {
        "manuscript_id": manuscript_id,
        "profile_ids": profile_ids,
        "article_type": "quantitative",
        "report_language": "en",
        "author_names": ["Aminah Rahman", "Lim Wei Jie"],
        "notice_acknowledged": True,
    }
    body.update(extra)
    return client.post("/api/runs", json=body)


def test_health_and_meta(client: TestClient) -> None:
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta?lang=ms").json()
    assert set(meta["locales"]) >= {"en", "ms"}
    assert "iThenticate" in meta["notices"]["similarity"] and "Turnitin" in meta["notices"]["similarity"]
    later = {m["code"]: m for m in meta["modules"]}
    assert later["C13"]["phase"] == 4 and later["A01"]["phase"] == 1


def test_upload_rejects_macro_and_wrong_types(client: TestClient) -> None:
    good = build_one(load_spec("m2_conceptual_en"), planted=False)
    for name, data, key in [
        ("paper.docm", good, "upload.macro_rejected"),
        ("paper.pdf", b"%PDF-1.7", "upload.not_a_pdf"),
        ("paper.txt", b"hello", "upload.wrong_type"),
        ("paper.docx", b"not a zip", "upload.not_a_docx"),
    ]:
        r = client.post("/api/manuscripts", files={"file": (name, data, DOCX)})
        assert r.status_code == 415
        detail = r.json()["detail"]
        assert detail["message_key"] == key
        assert detail["message"]["en"] and detail["message"]["ms"]


def test_full_review_flow(client: TestClient) -> None:
    ms = upload(client, "m1_quant_en")
    assert ms["structure"]["language"] == "en"
    pa, pb = create_profile(client, "journal_a"), create_profile(client, "journal_b")

    assert start_run(client, ms["id"], [pa], notice_acknowledged=False).status_code == 400
    assert start_run(client, ms["id"], []).status_code == 422
    assert start_run(client, ms["id"], [pa], article_type="poem").status_code == 422

    r = start_run(client, ms["id"], [pa, pb])
    assert r.status_code == 200, r.text
    run = r.json()
    assert run["status"] == "done"
    statuses = {p["module"]: p["status"] for p in run["progress"]}
    assert all(statuses[f"A{n:02d}"] == "done" for n in range(1, 15))
    # No contact email in the test settings: reference lookups are shown as "Not checked", never as done.
    assert statuses["B1"] == "done"
    assert statuses["B2"] == statuses["B3"] == statuses["B4"] == "not_checked"
    # No AI provider in the test settings: every AI module is "Not checked" and the report is still produced.
    assert all(statuses[f"C{n}"] == "not_checked" for n in range(1, 14))

    reports = []
    for j in run["journals"]:
        rep = client.get(f"/api/runs/{run['id']}/report", params={"target_id": j["target_id"], "lang": "en"}).json()
        reports.append(rep)
        assert 0 <= rep["score"]["overall"] <= 100
        assert "acceptance" in rep["score"]["heuristic_notice"].lower()
        assert rep["journal"]["indexing"]
        assert rep["ai_review"]["available"] is False and rep["ai_review"]["reason"] == "ai.not_configured"
        cats = {c["category"]: c["status"] for c in rep["score"]["categories"]}
        assert cats["theory_argument"] == cats["journal_fit"] == "not_checked"
        for issue in rep["issues"]:
            assert issue["evidence_type"] == "Rule"
            assert issue["title"] and issue["problem"]
            assert "\u2014" not in issue["problem"] + issue["why_it_matters"] + issue["suggested_fix"]
    a_codes = {i["rule_code"] for i in reports[0]["issues"]}
    b_codes = {i["rule_code"] for i in reports[1]["issues"]}
    assert "A03.heading_missing" in a_codes  # journal A wants a structured abstract
    assert "A06.citation_type_mismatch" in b_codes  # journal B uses numbered citations
    assert any(i["rule_code"].startswith("A13.metadata_identity") for i in reports[0]["fix_before_submitting"])

    ms_report = client.get(f"/api/runs/{run['id']}/report", params={"lang": "ms"}).json()
    assert ms_report["issues"][0]["title"] != reports[0]["issues"][0]["title"]

    export = client.get(f"/api/runs/{run['id']}/export.json")
    assert export.status_code == 200 and "attachment" in export.headers["content-disposition"]
    assert len(export.json()["reports"]) == 2

    issue = reports[0]["issues"][0]
    url = f"/api/runs/{run['id']}/issues/{issue['id']}"
    assert client.patch(url, json={"status": "Ignored"}).status_code == 422
    r = client.patch(url, json={"status": "Ignored", "reason": "The journal editor allowed this."})
    assert r.status_code == 200
    after = client.get(f"/api/runs/{run['id']}/report", params={"target_id": run["journals"][0]["target_id"]}).json()
    assert after["score"]["overall"] >= reports[0]["score"]["overall"]

    cleaned = client.get(f"/api/manuscripts/{ms['id']}/cleaned")
    assert cleaned.status_code == 200 and b"Aminah Rahman" not in cleaned.content


def test_manuscript_is_encrypted_at_rest(client: TestClient) -> None:
    ms = upload(client, "m2_conceptual_en", planted=False)
    with new_session() as db:
        rec = db.get(ManuscriptRecord, ms["id"])
        raw = (storage._root() / rec.storage_key).read_bytes()
    assert b"word/document.xml" not in raw and raw[:2] != b"PK"
    assert storage.load_decrypted(rec.storage_key)[:2] == b"PK"


def test_delete_now_purges_content_but_keeps_metadata(client: TestClient) -> None:
    ms = upload(client, "m1_quant_en")
    pa = create_profile(client, "journal_a")
    run = start_run(client, ms["id"], [pa]).json()
    assert client.delete(f"/api/manuscripts/{ms['id']}").status_code == 200
    with new_session() as db:
        rec = db.get(ManuscriptRecord, ms["id"])
        assert rec.deleted_at is not None and rec.storage_key is None
        rows = list(db.scalars(select(IssueRecord).where(IssueRecord.run_id == run["id"])))
        assert rows and all(r.quote is None and r.params is None for r in rows)
    rep = client.get(f"/api/runs/{run['id']}/report").json()
    assert rep["run"]["content_purged"] is True
    assert all(not i["location"]["quote"] for i in rep["issues"])
    assert client.get(f"/api/manuscripts/{ms['id']}/cleaned").status_code == 410
    assert start_run(client, ms["id"], [pa]).status_code == 410


def test_retention_purges_expired_manuscripts(client: TestClient) -> None:
    ms = upload(client, "m3_quant_ms", planted=False)
    with new_session() as db:
        rec = db.get(ManuscriptRecord, ms["id"])
        rec.expires_at = utcnow() - timedelta(days=1)
        db.commit()
    assert purge_expired() >= 1
    with new_session() as db:
        assert db.get(ManuscriptRecord, ms["id"]).deleted_at is not None


def test_new_version_of_a_manuscript(client: TestClient) -> None:
    v1 = upload(client, "m4_slr_en", planted=True)
    v2 = upload(client, "m4_slr_en", planted=False, version_of=v1["id"])
    assert v2["version_no"] == 2 and v2["version_group_id"] == v1["version_group_id"]


def test_section_relabelling(client: TestClient) -> None:
    ms = upload(client, "m2_conceptual_en")  # planted: 'Closing Thoughts' is not recognised as the conclusion
    detail = client.get(f"/api/manuscripts/{ms['id']}").json()
    heading = next(h for h in detail["headings"] if h["text"].startswith("Closing Thoughts"))
    r = client.put(f"/api/manuscripts/{ms['id']}/sections", json=[{"par_index": heading["par_index"], "kind": "conclusion"}])
    assert r.status_code == 200
    assert "conclusion" in [s["kind"] for s in r.json()["structure"]["sections"]]
    bad = client.put(f"/api/manuscripts/{ms['id']}/sections", json=[{"par_index": 0, "kind": "poetry"}])
    assert bad.status_code == 422


def test_profile_versions_and_manual_provenance(client: TestClient) -> None:
    pid = create_profile(client, "journal_c")
    data = client.get(f"/api/profiles/{pid}").json()
    prof = data["profile"]
    assert prof["field_provenance"]["word_limit.max"]["method"] == "manual"
    prof["word_limit"]["max"] = 6000
    r = client.put(f"/api/profiles/{pid}", json={"profile": prof, "visibility": "private", "change_note": "test"})
    assert r.status_code == 200
    again = client.get(f"/api/profiles/{pid}").json()
    assert len(again["versions"]) == 2 and again["profile"]["word_limit"]["max"] == 6000
    bad = client.post("/api/profiles", json={"profile": {"journal_name": "X", "spelling": "Klingon"}})
    assert bad.status_code == 422 and bad.json()["detail"]["message_key"] == "profile.invalid"


def test_prior_papers(client: TestClient) -> None:
    data = build_one(load_spec("m1_quant_en"), planted=False)
    r = client.post("/api/prior-papers", files={"file": ("old.docx", data, DOCX)}, data={"label": "Old paper"})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    with new_session() as db:
        paper = db.get(PriorPaper, pid)
        assert len(paper.sentences) > 20 and all(isinstance(x, str) and x for x in paper.sentences)
        assert not any("doi" in x.lower() for x in paper.sentences)  # the reference list is left out
    assert any(p["id"] == pid for p in client.get("/api/prior-papers").json())
    assert client.delete(f"/api/prior-papers/{pid}").status_code == 200
