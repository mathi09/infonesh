"""The run pipeline: one failing module must not stop the report."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.checks.registry import module_by_code
from app.main import create_app
from app.models.db import new_session
from app.models.orm import IssueRecord, ModuleProgress, ReviewRun
from tests.fixtures.build_fixtures import build_one, load_spec

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PROFILES = Path(__file__).resolve().parent / "fixtures" / "profiles"


def test_failing_module_is_isolated(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    client = TestClient(create_app())
    data = build_one(load_spec("m1_quant_en"), planted=True)
    ms = client.post("/api/manuscripts", files={"file": ("m.docx", data, DOCX)}).json()
    profile = json.loads((PROFILES / "journal_a.json").read_text("utf-8"))
    pid = client.post("/api/profiles", json={"profile": profile}).json()["id"]

    def boom(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(module_by_code("A05"), "run", boom)
    run = client.post(
        "/api/runs",
        json={"manuscript_id": ms["id"], "profile_ids": [pid], "article_type": "quantitative", "notice_acknowledged": True},
    ).json()
    assert run["status"] == "done"
    with new_session() as db:
        progress = {p.module_code: p for p in db.scalars(select(ModuleProgress).where(ModuleProgress.run_id == run["id"]))}
        assert progress["A05"].status == "failed" and progress["A05"].error_key == "module.failed"
        assert progress["A06"].status == "done" and progress["A13"].status == "done"
        codes = {r.rule_code for r in db.scalars(select(IssueRecord).where(IssueRecord.run_id == run["id"]))}
        assert not any(c.startswith("A05") for c in codes)
        assert any(c.startswith("A13") for c in codes)
        assert db.get(ReviewRun, run["id"]).config_hash
    report = client.get(f"/api/runs/{run['id']}/report").json()
    failed = [p for p in report["progress"] if p["status"] == "failed"]
    assert [p["module"] for p in failed] == ["A05"] and failed[0]["error"]
