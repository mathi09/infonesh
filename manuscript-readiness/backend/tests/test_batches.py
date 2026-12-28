"""Phase 7: batch review for supervisors."""

from __future__ import annotations

import io
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select, text

from app.core import ratelimit
from app.core.config import get_settings
from app.main import create_app
from app.models.db import new_session
from app.models.orm import ManuscriptRecord, ReviewRun
from tests.test_api import create_profile, upload
from tests.test_auth import make_user, signed_in


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture()
def limits(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    s = get_settings()
    ratelimit.reset()
    yield s
    ratelimit.reset()


def items(*pairs: tuple[str, str, str | None]) -> list[dict[str, Any]]:
    return [{"manuscript_id": m, "article_type": a, "label": label} for m, a, label in pairs]


def start(client: TestClient, profile_ids: list[str], batch_items: list[dict[str, Any]], **extra: Any) -> Any:
    body = {
        "name": "MBA cohort, research methods",
        "profile_ids": profile_ids,
        "report_language": "en",
        "items": batch_items,
        "notice_acknowledged": True,
    }
    body.update(extra)
    return client.post("/api/batches", json=body)


def test_batch_compares_manuscripts_for_each_journal(client: TestClient) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    m2 = upload(client, "m2_conceptual_en", planted=False)["id"]
    m4 = upload(client, "m4_slr_en")["id"]
    pa, pb = create_profile(client, "journal_a"), create_profile(client, "journal_b")
    r = start(
        client,
        [pa, pb],
        items((m1, "quantitative", "Student A"), (m2, "conceptual", "Student B"), (m4, "systematic_review", None)),
    )
    assert r.status_code == 200, r.text
    batch = client.get(f"/api/batches/{r.json()['id']}").json()
    assert batch["total"] == 3 and batch["finished"] == 3 and batch["status"] == "done"
    assert [m["label"] for m in batch["manuscripts"]] == ["Student A", "Student B", "m4_slr_en.docx"]
    assert len(batch["journals"]) == 2
    for j in batch["journals"]:
        scores = [row["overall_score"] for row in j["rows"]]
        assert all(s is not None for s in scores) and scores == sorted(scores, reverse=True)
        assert j["reviewed"] == 3
        for row in j["rows"]:
            assert set(row["severity_counts"]) == {"Critical", "Major", "Minor", "Suggestion"}
            assert row["fix_before_submitting"] == row["severity_counts"]["Critical"]
        assert j["common_issues"], "planted errors repeat across the fixtures, so some issues must be shared"
        assert all(g["manuscript_count"] >= 2 for g in j["common_issues"]), "the list holds shared issues only"
        counts = [g["manuscript_count"] for g in j["common_issues"]]
        assert counts == sorted(counts, reverse=True)
        assert all(g["occurrences"] >= g["manuscript_count"] for g in j["common_issues"])
    # The clean conceptual paper is the most ready for journal A.
    assert batch["journals"][0]["rows"][0]["label"] == "Student B"
    # Each manuscript has its own full report, linked back to the batch.
    run_id = batch["manuscripts"][0]["run_id"]
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["batch"] == {"id": batch["id"], "name": "MBA cohort, research methods", "label": "Student A"}
    assert client.get(f"/api/runs/{run_id}/report").status_code == 200
    listed = client.get("/api/batches").json()
    entry = next(b for b in listed if b["id"] == batch["id"])
    assert entry["total"] == 3 and entry["finished"] == 3 and len(entry["journals"]) == 2
    # Malay labels on request.
    ms = client.get(f"/api/batches/{batch['id']}", params={"lang": "ms"}).json()
    assert ms["manuscripts"][0]["status_label"] == "Selesai"


def test_batch_labels_and_name_are_encrypted_at_rest(client: TestClient) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    pa = create_profile(client, "journal_a")
    r = start(client, [pa], items((m1, "quantitative", "Nur Aisyah binti Rahman")), name="Supervision group Zeta")
    assert r.status_code == 200
    with new_session() as db:
        raw = db.execute(text("SELECT batch_label FROM review_runs WHERE batch_id = :b"), {"b": r.json()["id"]}).scalar()
        name = db.execute(text("SELECT name FROM review_batches WHERE id = :b"), {"b": r.json()["id"]}).scalar()
    assert raw and "Aisyah" not in raw
    assert name and "Zeta" not in name


def test_batch_input_checks(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    m2 = upload(client, "m2_conceptual_en")["id"]
    pa = create_profile(client, "journal_a")
    assert start(client, [pa], []).status_code == 422
    assert start(client, [pa], items((m1, "quantitative", None)), notice_acknowledged=False).status_code == 400
    dup = start(client, [pa], items((m1, "quantitative", None), (m1, "quantitative", None)))
    assert dup.status_code == 422 and dup.json()["detail"]["message_key"] == "batch.duplicate_manuscript"
    assert start(client, [pa], items((m1, "poetry", None))).status_code == 422
    assert start(client, [pa], items(("nope", "quantitative", None))).status_code == 404
    assert start(client, [], items((m1, "quantitative", None))).status_code == 422
    long = start(client, [pa], items((m1, "quantitative", "x" * 121)))
    assert long.status_code == 422 and long.json()["detail"]["message_key"] == "batch.text_too_long"
    monkeypatch.setattr(get_settings(), "max_batch_size", 1)
    too_many = start(client, [pa], items((m1, "quantitative", None), (m2, "conceptual", None)))
    assert too_many.status_code == 422 and too_many.json()["detail"]["message_key"] == "batch.too_many"
    monkeypatch.setattr(get_settings(), "max_batch_size", 10)
    client.delete(f"/api/manuscripts/{m2}")
    assert start(client, [pa], items((m2, "conceptual", None))).status_code == 410


def test_batch_counts_against_the_hourly_ai_limit(client: TestClient, limits: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "rate_limit_ai", "3/3600")
    ms = [upload(client, s)["id"] for s in ("m1_quant_en", "m2_conceptual_en", "m4_slr_en", "m3_quant_ms")]
    pa = create_profile(client, "journal_a")
    four = start(client, [pa], items(*[(m, "quantitative", None) for m in ms]))
    assert four.status_code == 422 and four.json()["detail"]["message_key"] == "batch.over_hourly_limit"
    assert start(client, [pa], items((ms[0], "quantitative", None), (ms[1], "conceptual", None))).status_code == 200
    # Two more would make four in the hour: refused, and the refusal uses none of the allowance ...
    refused = start(client, [pa], items((ms[2], "systematic_review", None), (ms[3], "quantitative", None)))
    assert refused.status_code == 429
    # ... so one more single review still fits.
    single = client.post(
        "/api/runs",
        json={"manuscript_id": ms[2], "profile_ids": [pa], "article_type": "systematic_review", "notice_acknowledged": True},
    )
    assert single.status_code == 200, single.text


def test_batch_export_holds_scores_not_manuscript_text(client: TestClient) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    m4 = upload(client, "m4_slr_en")["id"]
    pa, pb = create_profile(client, "journal_a"), create_profile(client, "journal_b")
    r = start(client, [pa, pb], items((m1, "quantitative", '=HYPERLINK("http://x")'), (m4, "systematic_review", "Lee")))
    assert r.status_code == 200
    x = client.get(f"/api/batches/{r.json()['id']}/export.xlsx")
    assert x.status_code == 200 and "spreadsheetml" in x.headers["content-type"]
    assert x.headers["content-disposition"] == 'attachment; filename="batch-comparison.xlsx"'
    wb = load_workbook(io.BytesIO(x.content))
    assert len(wb.sheetnames) == 4  # a comparison sheet and a shared-issues sheet per journal
    cells = [c for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
    assert not any(c.data_type == "f" for c in cells), "a label must never become a formula"
    texts = " ".join(str(c.value) for c in cells)
    assert '=HYPERLINK("http://x")' in texts and "Lee" in texts
    report = client.get(f"/api/runs/{r.json()['manuscripts'][0]['run_id']}/report").json()
    quotes = [i["location"]["quote"] for i in report["issues"] if i["location"].get("quote")]
    assert quotes and not any(q in texts for q in quotes)


def test_delete_batch_removes_manuscripts_labels_and_name(client: TestClient) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    m2 = upload(client, "m2_conceptual_en")["id"]
    pa = create_profile(client, "journal_a")
    batch_id = start(client, [pa], items((m1, "quantitative", "Student A"), (m2, "conceptual", "Student B"))).json()["id"]
    d = client.delete(f"/api/batches/{batch_id}")
    assert d.status_code == 200 and d.json()["manuscripts_deleted"] == 2
    assert client.get(f"/api/batches/{batch_id}").status_code == 404
    assert batch_id not in [b["id"] for b in client.get("/api/batches").json()]
    with new_session() as db:
        for mid in (m1, m2):
            assert db.get(ManuscriptRecord, mid).deleted_at is not None
        runs = list(db.scalars(select(ReviewRun).where(ReviewRun.batch_id == batch_id)))
        assert runs and all(r.batch_label is None and r.content_purged for r in runs)


def test_retention_clears_the_batch_name_once_no_manuscript_is_left(client: TestClient) -> None:
    m1 = upload(client, "m1_quant_en")["id"]
    pa = create_profile(client, "journal_a")
    batch_id = start(client, [pa], items((m1, "quantitative", "Student A"))).json()["id"]
    assert client.delete(f"/api/manuscripts/{m1}").status_code == 200
    b = client.get(f"/api/batches/{batch_id}").json()
    assert b["name"] == "Untitled batch" and b["manuscripts"][0]["label"] == "Untitled batch"


def test_other_users_cannot_see_or_use_a_batch(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "dev_user_login", False)
    owner, other = signed_in(make_user()), signed_in(make_user())
    from tests.fixtures.build_fixtures import build_one, load_spec

    docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    mid = owner.post("/api/manuscripts", files={"file": ("a.docx", build_one(load_spec("m1_quant_en"), True), docx)})
    pid = create_profile(owner, "journal_a")
    batch_id = start(owner, [pid], items((mid.json()["id"], "quantitative", "Student A"))).json()["id"]
    assert other.get(f"/api/batches/{batch_id}").status_code == 404
    assert other.get(f"/api/batches/{batch_id}/export.xlsx").status_code == 404
    assert other.delete(f"/api/batches/{batch_id}").status_code == 404
    assert other.get("/api/batches").json() == []
    # Nor can another user put someone else's manuscript into their own batch.
    other_pid = create_profile(other, "journal_a")
    assert start(other, [other_pid], items((mid.json()["id"], "quantitative", None))).status_code == 404
