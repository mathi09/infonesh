"""Phase 6 Master Admin: users, usage metadata (never manuscript content), settings and API keys, config editor,
indexing list uploads, shared library and audit log."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core import ratelimit, runtime_settings
from app.core.config import get_settings
from app.main import create_app
from app.models.db import new_session
from app.models.orm import AuditLog, SystemSetting, User
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.test_auth import DOCX, make_user, signed_in


@pytest.fixture()
def admin_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    """Sign-in on, and a private copy of /config so the config editor never touches the real files."""
    s = get_settings()
    monkeypatch.setattr(s, "dev_user_login", False)
    monkeypatch.setattr(s, "rate_limit_login", "100/900")
    ratelimit.reset()
    cfg = tmp_path / "config"
    shutil.copytree(s.config_dir, cfg, ignore=shutil.ignore_patterns(".history"))
    monkeypatch.setattr(s, "config_dir", cfg)
    yield cfg
    # Admin values must not leak into other tests.
    with new_session() as db:
        db.execute(delete(SystemSetting))
        db.commit()
        runtime_settings.apply(db, s)


def test_admin_sees_metadata_never_manuscript_content(admin_env: Path) -> None:
    owner = signed_in(make_user())
    secret_name = "confidential-draft-xyz.docx"
    r = owner.post("/api/manuscripts", files={"file": (secret_name, build_one(load_spec("m1_quant_en"), True), DOCX)})
    assert r.status_code == 200
    admin = signed_in(make_user("master_admin"))
    blobs = [admin.get(p).text for p in ("/api/admin/overview", "/api/admin/users", "/api/admin/usage", "/api/admin/audit")]
    for text in blobs:
        assert "confidential-draft-xyz" not in text
    users = admin.get("/api/admin/users").json()
    me = next(u for u in users if u["id"] == owner.get("/api/auth/me").json()["id"])
    assert me["manuscripts_stored"] == 1 and "password_hash" not in me
    # The admin cannot open another user's manuscript either.
    assert admin.get(f"/api/manuscripts/{r.json()['id']}").status_code == 404


def test_change_role_limit_and_guard_rails(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    my_id = admin.get("/api/auth/me").json()["id"]
    user = signed_in(make_user())
    uid = user.get("/api/auth/me").json()["id"]

    r = admin.patch(f"/api/admin/users/{uid}", json={"monthly_ai_limit_usd": 5})
    assert r.status_code == 200 and r.json()["monthly_ai_limit_usd"] == 5
    r = admin.patch(f"/api/admin/users/{uid}", json={"monthly_ai_limit_usd": None})
    assert r.json()["monthly_ai_limit_usd"] is None
    assert user.get("/api/auth/me").json()["monthly_ai_limit_usd"] is None

    assert admin.patch(f"/api/admin/users/{my_id}", json={"role": "user"}).status_code == 409
    assert admin.patch(f"/api/admin/users/{my_id}", json={"is_active": False}).status_code == 409
    assert admin.patch(f"/api/admin/users/{uid}", json={"role": "owner"}).status_code == 422

    assert admin.patch(f"/api/admin/users/{uid}", json={"role": "master_admin"}).status_code == 200
    assert user.get("/api/admin/overview").status_code == 200
    with new_session() as db:
        entry = db.scalars(select(AuditLog).where(AuditLog.action == "admin.user_changed", AuditLog.target_id == uid)).all()
        assert entry and any("role" in (e.details or {}) for e in entry)


def test_last_active_admin_stays(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    with new_session() as db:
        others = db.scalars(select(User).where(User.role == "master_admin", User.is_active.is_(True))).all()
        keep = admin.get("/api/auth/me").json()["id"]
        for u in others:
            if u.id != keep:
                u.role = "user"
        db.commit()
    second = signed_in(make_user("master_admin"))
    sid = second.get("/api/auth/me").json()["id"]
    # With two active admins, one may demote the other (an admin can never demote or disable themselves).
    assert admin.patch(f"/api/admin/users/{sid}", json={"role": "user"}).status_code == 200


def test_send_reset_email(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    address = make_user()
    with new_session() as db:
        uid = db.scalar(select(User.id).where(User.email == address))
    outbox = Path(get_settings().storage_dir) / "outbox"
    before = set(outbox.glob("*.eml")) if outbox.is_dir() else set()
    r = admin.post(f"/api/admin/users/{uid}/send-reset")
    assert r.status_code == 202 and "token" not in r.text
    new = [f for f in outbox.glob("*.eml") if f not in before]
    assert len(new) == 1 and address in new[0].read_text()


def test_settings_keys_are_masked_and_applied(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    s = get_settings()
    before_email = s.contact_email
    r = admin.put(
        "/api/admin/settings",
        json={
            "changes": {
                "contact_email": "editor@example.org",
                "anthropic_api_key": "sk-test-SECRET-123",
                "ai_max_tokens": "9000",
            }
        },
    )
    assert r.status_code == 200, r.text
    assert set(r.json()["changed"]) == {"contact_email", "anthropic_api_key", "ai_max_tokens"}
    assert "SECRET" not in r.text
    rows = {x["key"]: x for x in admin.get("/api/admin/settings").json()}
    assert rows["anthropic_api_key"]["is_set"] and rows["anthropic_api_key"]["source"] == "admin"
    assert "value" not in rows["anthropic_api_key"]
    assert rows["contact_email"]["value"] == "editor@example.org"
    assert s.contact_email == "editor@example.org" and s.ai_max_tokens == 9000
    assert s.anthropic_api_key == "sk-test-SECRET-123"
    # The secret's value never reaches the audit log.
    with new_session() as db:
        for e in db.scalars(select(AuditLog).where(AuditLog.action == "admin.setting_changed")):
            assert "SECRET" not in str(e.details)
        stored = db.get(SystemSetting, "anthropic_api_key")
        assert stored is not None
    # Clearing falls back to the .env value.
    r = admin.put("/api/admin/settings", json={"changes": {"contact_email": None, "anthropic_api_key": ""}})
    assert r.status_code == 200
    assert s.contact_email == before_email and s.anthropic_api_key == ""


@pytest.mark.parametrize(
    ("changes", "key"),
    [
        ({"ai_max_tokens": "lots"}, "admin.settings.invalid_number"),
        ({"retention_days": "0"}, "admin.settings.out_of_range"),
        ({"contact_email": "nobody"}, "admin.settings.invalid_email"),
        ({"ai_provider": "skynet"}, "admin.settings.invalid_choice"),
        ({"database_url": "sqlite://"}, "admin.settings.unknown"),
    ],
)
def test_settings_validation(admin_env: Path, changes: dict[str, str], key: str) -> None:
    admin = signed_in(make_user("master_admin"))
    r = admin.put("/api/admin/settings", json={"changes": changes})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == key


def test_config_editor_validates_and_keeps_history(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    names = [f["name"] for f in admin.get("/api/admin/config").json()]
    assert "scoring.yaml" in names and "stock_phrases.en.yaml" in names
    original = admin.get("/api/admin/config/stock_phrases.en.yaml").json()["text"]

    r = admin.put("/api/admin/config/stock_phrases.en.yaml", json={"text": "phrases: [unclosed"})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "admin.config_yaml"
    r = admin.put("/api/admin/config/stock_phrases.en.yaml", json={"text": "- just\n- a list\n"})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "admin.config_not_mapping"
    assert (admin_env / "stock_phrases.en.yaml").read_text(encoding="utf-8") == original

    changed = original + "\n# edited on the Admin page\n"
    r = admin.put("/api/admin/config/stock_phrases.en.yaml", json={"text": changed, "note": "test"})
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == changed and len(body["history"]) == 1
    old = admin.get(f"/api/admin/config/stock_phrases.en.yaml/history/{body['history'][0]['id']}").json()
    assert old["text"] == original
    assert admin.get("/api/admin/config/../../etc/passwd").status_code == 404
    assert admin.get("/api/admin/config/secrets.yaml").status_code == 404
    assert admin.get("/api/admin/config/scoring.yaml/history/..%2Fscoring.yaml").status_code == 404
    with new_session() as db:
        assert db.scalar(
            select(AuditLog).where(AuditLog.action == "admin.config_saved", AuditLog.target_id == "stock_phrases.en.yaml")
        )


def test_indexing_list_upload_and_removal(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    types = {t["list_type"] for t in admin.get("/api/admin/indexing-lists").json()["types"]}
    assert "sjr" in types
    csv = "Rank;Title;Issn;SJR;SJR Best Quartile\n1;Journal of Testing;12345679, 87654326;1.2;Q1\n2;Other;22223339;0.3;Q3\n"
    r = admin.post(
        "/api/admin/indexing-lists",
        data={"list_type": "sjr", "file_date": "2026-05-01", "note": "test file"},
        files={"file": ("scimagojr 2025.csv", csv.encode(), "text/csv")},
    )
    assert r.status_code == 200, r.text
    lst = r.json()
    assert lst["row_count"] == 2 and lst["active"] and lst["file_name"] == "scimagojr 2025.csv"
    bad = admin.post(
        "/api/admin/indexing-lists", data={"list_type": "sjr"}, files={"file": ("x.exe", b"MZ", "application/octet-stream")}
    )
    assert bad.status_code == 415
    wrong = admin.post(
        "/api/admin/indexing-lists", data={"list_type": "sjr"}, files={"file": ("x.csv", b"a;b\n1;2\n", "text/csv")}
    )
    assert wrong.status_code == 422 and wrong.json()["detail"]["message_key"] == "admin.list_format"
    r = admin.delete(f"/api/admin/indexing-lists/{lst['id']}")
    assert r.status_code == 200 and r.json()["active"] is False


def test_shared_library_and_unshare(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    from tests.test_api import create_profile

    pid = create_profile(admin, "journal_a")
    prof = admin.get(f"/api/profiles/{pid}").json()
    r = admin.put(f"/api/profiles/{pid}", json={"profile": prof["profile"], "visibility": "shared", "change_note": "share"})
    assert r.status_code == 200, r.text
    lib = admin.get("/api/admin/profiles").json()
    assert any(p["id"] == pid for p in lib["profiles"])
    assert admin.post(f"/api/admin/profiles/{pid}/unshare").status_code == 200
    assert all(p["id"] != pid for p in admin.get("/api/admin/profiles").json()["profiles"])


def test_refresh_all_needs_contact_email(admin_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "contact_email", "")
    admin = signed_in(make_user("master_admin"))
    r = admin.post("/api/admin/profiles/refresh-all")
    assert r.status_code == 409 and r.json()["detail"]["message_key"] == "connector.not_configured"


def test_audit_log_lists_admin_and_sign_in_events(admin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    admin.put("/api/admin/settings", json={"changes": {"ai_model": "test-model"}})
    data = admin.get("/api/admin/audit", params={"limit": 50}).json()
    actions = {e["action"] for e in data["entries"]}
    assert "admin.setting_changed" in actions and "auth.login" in actions
    only = admin.get("/api/admin/audit", params={"action": "admin."}).json()
    assert all(e["action"].startswith("admin.") for e in only["entries"])


def test_usage_reports_cost_per_user_and_module(admin_env: Path) -> None:
    from app.models.orm import UsageEvent

    address = make_user()
    with new_session() as db:
        uid = db.scalar(select(User.id).where(User.email == address))
        db.add(UsageEvent(user_id=uid, kind="rule_review", word_count=6000, ai_cost_usd=0.0))
        db.add(UsageEvent(user_id=uid, kind="ai_call", module="C5", tokens_in=1000, tokens_out=200, ai_cost_usd=0.012))
        db.commit()
    admin = signed_in(make_user("master_admin"))
    data = admin.get("/api/admin/usage").json()
    row = next(r for r in data["rows"] if r["user_id"] == uid)
    assert row["runs"] == 1 and row["words"] == 6000 and row["ai_calls"] == 1 and row["ai_cost_usd"] == 0.012
    assert any(m["module"] == "C5" for m in data["modules_this_month"])
    TestClient(create_app())  # the app still builds after the usage queries


def test_guideline_change_email_respects_each_users_choice(admin_env: Path) -> None:
    """Section 6.5: recent reviewers are told by email too, unless they switched email notices off."""
    from types import SimpleNamespace

    from app.connectors.service import _email_change_notice

    keeps, declines = make_user(), make_user()
    outbox = Path(get_settings().storage_dir) / "outbox"
    before = set(outbox.glob("*.eml")) if outbox.is_dir() else set()
    with new_session() as db:
        ids = {e: db.scalar(select(User.id).where(User.email == e)) for e in (keeps, declines)}
        db.get(User, ids[declines]).email_notifications = False
        db.commit()
        rec = SimpleNamespace(id="profile-1", journal_name="Journal of Test Studies")
        _email_change_notice(db, rec, set(ids.values()), ["word_limit.max"], get_settings())
    new = [f for f in outbox.glob("*.eml") if f not in before]
    assert len(new) == 1
    text = new[0].read_text()
    assert keeps in text and declines not in text and "Journal of Test Studies" in text and "/profiles/profile-1" in text
