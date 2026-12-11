"""Phase 6 sign-in: registration, email verification, sessions, password reset and change, roles, rate limits,
cross-site request check, and that one user cannot see another user's manuscripts."""

from __future__ import annotations

import base64
import email
import re
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core import auth, ratelimit
from app.core.config import get_settings
from app.core.crypto import EncryptionKeyError
from app.main import _refuse_unsafe_production, create_app
from app.models.db import new_session
from app.models.orm import AuditLog, User, UserSession
from tests.fixtures.build_fixtures import build_one, load_spec

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PASSWORD = "correct horse battery"


@pytest.fixture()
def signin_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Sign-in switched on (no development user), verification required, small limits, an empty outbox."""
    s = get_settings()
    monkeypatch.setattr(s, "dev_user_login", False)
    monkeypatch.setattr(s, "require_email_verification", True)
    monkeypatch.setattr(s, "rate_limit_login", "5/900")
    monkeypatch.setattr(s, "rate_limit_register", "100/3600")
    monkeypatch.setattr(s, "rate_limit_email", "100/3600")
    monkeypatch.setattr(s, "smtp_host", "")
    ratelimit.reset()
    outbox = Path(s.storage_dir) / "outbox"
    for f in outbox.glob("*.eml") if outbox.is_dir() else []:
        f.unlink()
    yield outbox
    ratelimit.reset()


def new_email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.org"


def mails_to(outbox: Path, address: str) -> list[email.message.Message]:
    out = []
    for f in sorted(outbox.glob("*.eml")):
        msg = email.message_from_bytes(f.read_bytes())
        if msg["To"] == address:
            out.append(msg)
    return out


def body(msg: email.message.Message) -> str:
    payload = msg.get_payload(decode=True)
    assert isinstance(payload, bytes)
    return payload.decode("utf-8")


def token_from(msg: email.message.Message) -> str:
    m = re.search(r"token=([A-Za-z0-9_\-]+)", body(msg))
    assert m, body(msg)
    return m.group(1)


def make_user(role: str = "user", password: str = PASSWORD, verified: bool = True) -> str:
    address = new_email()
    with new_session() as db:
        u = User(email=address, role=role, password_hash=auth.hash_password(password), locale="en")
        if verified:
            u.email_verified_at = auth.now()
        db.add(u)
        db.commit()
    return address


def signed_in(address: str, password: str = PASSWORD) -> TestClient:
    c = TestClient(create_app())
    r = c.post("/api/auth/login", json={"email": address, "password": password})
    assert r.status_code == 200, r.text
    return c


def key_of(r: Any) -> str:
    return r.json()["detail"]["message_key"]


# ------------------------------------------------------------------------------------------- register and verify


def test_register_verify_login_logout(signin_env: Path) -> None:
    c = TestClient(create_app())
    address = new_email()
    r = c.post("/api/auth/register", json={"email": address.upper(), "password": PASSWORD, "locale": "ms"})
    assert r.status_code == 202 and r.json() == {"status": "check_email"}

    r = c.post("/api/auth/login", json={"email": address, "password": PASSWORD})
    assert r.status_code == 403 and key_of(r) == "auth.email_not_verified"

    mails = mails_to(signin_env, address)
    assert len(mails) == 1
    assert "sahkan" in mails[0]["Subject"].lower()  # the email is in the language chosen at sign-up
    r = c.post("/api/auth/verify-email", json={"token": token_from(mails[0])})
    assert r.status_code == 200
    r = c.post("/api/auth/verify-email", json={"token": token_from(mails[0])})
    assert r.status_code == 400 and key_of(r) == "auth.token_invalid"  # single use

    r = c.post("/api/auth/login", json={"email": address, "password": PASSWORD})
    assert r.status_code == 200
    me = c.get("/api/auth/me").json()
    assert me["email"] == address and me["role"] == "user" and me["email_verified"] and me["locale"] == "ms"
    assert "password_hash" not in me

    assert c.post("/api/auth/logout").status_code == 200
    r = c.get("/api/auth/me")
    assert r.status_code == 401 and key_of(r) == "auth.required"


def test_register_existing_email_gives_same_reply(signin_env: Path) -> None:
    address = make_user()
    c = TestClient(create_app())
    r = c.post("/api/auth/register", json={"email": address, "password": "another password 1"})
    assert r.status_code == 202 and r.json() == {"status": "check_email"}
    with new_session() as db:
        assert len(db.scalars(select(User).where(User.email == address)).all()) == 1
    mails = mails_to(signin_env, address)
    assert len(mails) == 1 and "sign-up attempt" in mails[0]["Subject"]
    assert "token=" not in body(mails[0])
    # The existing password still works.
    signed_in(address)


@pytest.mark.parametrize(
    ("password", "key"),
    [("short", "auth.password_too_short"), ("aaaaaaaaaaaaaa", "auth.password_too_simple"), ("x" * 300, None)],
)
def test_password_rules(signin_env: Path, password: str, key: str | None) -> None:
    r = TestClient(create_app()).post("/api/auth/register", json={"email": new_email(), "password": password})
    assert r.status_code == 422
    if key:
        assert key_of(r) == key


def test_password_may_not_be_the_email(signin_env: Path) -> None:
    address = new_email()
    r = TestClient(create_app()).post("/api/auth/register", json={"email": address, "password": address})
    assert r.status_code == 422 and key_of(r) == "auth.password_is_email"


def test_invalid_email_refused(signin_env: Path) -> None:
    r = TestClient(create_app()).post("/api/auth/register", json={"email": "not-an-email", "password": PASSWORD})
    assert r.status_code == 422 and key_of(r) == "auth.invalid_email"


def test_resend_verification(signin_env: Path) -> None:
    c = TestClient(create_app())
    address = new_email()
    c.post("/api/auth/register", json={"email": address, "password": PASSWORD})
    first = token_from(mails_to(signin_env, address)[0])
    assert c.post("/api/auth/resend-verification", json={"email": address}).status_code == 202
    mails = mails_to(signin_env, address)
    assert len(mails) == 2
    # The earlier link stops working once a new one is sent.
    assert c.post("/api/auth/verify-email", json={"token": first}).status_code == 400
    newest = next(token_from(m) for m in mails if token_from(m) != first)
    assert c.post("/api/auth/verify-email", json={"token": newest}).status_code == 200
    # Unknown addresses get the same reply and no email.
    unknown = new_email()
    assert c.post("/api/auth/resend-verification", json={"email": unknown}).json() == {"status": "check_email"}
    assert mails_to(signin_env, unknown) == []


# --------------------------------------------------------------------------------------------------- sign in


def test_passwords_are_hashed_and_sessions_store_only_a_hash(signin_env: Path) -> None:
    address = make_user()
    c = signed_in(address)
    cookie = c.cookies.get(get_settings().session_cookie_name)
    assert cookie
    with new_session() as db:
        user = db.scalar(select(User).where(User.email == address))
        assert user is not None and user.password_hash and user.password_hash.startswith("$argon2id$")
        assert PASSWORD not in user.password_hash
        hashes = [s.token_hash for s in db.scalars(select(UserSession).where(UserSession.user_id == user.id))]
        assert hashes and cookie not in hashes


def test_session_cookie_flags(signin_env: Path) -> None:
    address = make_user()
    r = TestClient(create_app()).post("/api/auth/login", json={"email": address, "password": PASSWORD})
    header = r.headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header and "path=/" in header
    assert "secure" not in header  # public address is http:// in tests; https:// turns Secure on


def test_wrong_password_and_unknown_email_get_the_same_error(signin_env: Path) -> None:
    address = make_user()
    c = TestClient(create_app())
    a = c.post("/api/auth/login", json={"email": address, "password": "wrong password!"})
    b = c.post("/api/auth/login", json={"email": new_email(), "password": "wrong password!"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()
    with new_session() as db:
        user = db.scalar(select(User).where(User.email == address))
        assert user is not None
        assert db.scalar(select(AuditLog).where(AuditLog.action == "auth.login_failed", AuditLog.actor_id == user.id))


def test_login_rate_limit(signin_env: Path) -> None:
    address = make_user()
    c = TestClient(create_app())
    codes = [c.post("/api/auth/login", json={"email": address, "password": "wrong password!"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    r = c.post("/api/auth/login", json={"email": address, "password": PASSWORD})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert key_of(r) == "auth.rate_limited" and set(r.json()["detail"]["message"]) == {"en", "ms"}


def test_disabled_account_cannot_sign_in_and_loses_sessions(signin_env: Path) -> None:
    admin = signed_in(make_user("master_admin"))
    address = make_user()
    c = signed_in(address)
    uid = c.get("/api/auth/me").json()["id"]
    assert admin.patch(f"/api/admin/users/{uid}", json={"is_active": False}).status_code == 200
    assert c.get("/api/auth/me").status_code == 401
    r = TestClient(create_app()).post("/api/auth/login", json={"email": address, "password": PASSWORD})
    assert r.status_code == 403 and key_of(r) == "auth.account_disabled"


def test_requests_without_session_are_refused(signin_env: Path) -> None:
    c = TestClient(create_app())
    for path in ("/api/manuscripts", "/api/runs", "/api/profiles", "/api/admin/overview"):
        r = c.get(path)
        assert r.status_code == 401, path
    assert c.get("/api/health").status_code == 200


# ---------------------------------------------------------------------------------------- reset and change


def test_forgot_and_reset_password(signin_env: Path) -> None:
    address = make_user()
    old_browser = signed_in(address)
    c = TestClient(create_app())
    assert c.post("/api/auth/forgot-password", json={"email": address}).status_code == 202
    mails = mails_to(signin_env, address)
    assert len(mails) == 1
    token = token_from(mails[0])
    r = c.post("/api/auth/reset-password", json={"token": token, "password": "short"})
    assert r.status_code == 422  # the link stays usable for a better password
    r = c.post("/api/auth/reset-password", json={"token": token, "password": "a brand new passphrase"})
    assert r.status_code == 200
    assert c.post("/api/auth/reset-password", json={"token": token, "password": "another new passphrase"}).status_code == 400
    assert old_browser.get("/api/auth/me").status_code == 401  # every session ends after a reset
    assert TestClient(create_app()).post("/api/auth/login", json={"email": address, "password": PASSWORD}).status_code == 401
    signed_in(address, "a brand new passphrase")
    assert any("password was changed" in m["Subject"] for m in mails_to(signin_env, address))


def test_forgot_password_unknown_email_same_reply_no_mail(signin_env: Path) -> None:
    unknown = new_email()
    r = TestClient(create_app()).post("/api/auth/forgot-password", json={"email": unknown})
    assert r.status_code == 202 and r.json() == {"status": "check_email"}
    assert mails_to(signin_env, unknown) == []


def test_change_password_keeps_this_browser_and_ends_others(signin_env: Path) -> None:
    address = make_user()
    here, other = signed_in(address), signed_in(address)
    r = here.post("/api/auth/change-password", json={"current_password": "wrong one!!", "new_password": "new pass phrase"})
    assert r.status_code == 400 and key_of(r) == "auth.current_password_wrong"
    r = here.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "new pass phrase"})
    assert r.status_code == 200
    assert here.get("/api/auth/me").status_code == 200
    assert other.get("/api/auth/me").status_code == 401


def test_account_settings(signin_env: Path) -> None:
    c = signed_in(make_user())
    r = c.patch("/api/auth/me", json={"locale": "ms", "email_notifications": False, "display_name": "  Dr. Test  "})
    assert r.status_code == 200
    me = r.json()
    assert me["locale"] == "ms" and me["email_notifications"] is False and me["display_name"] == "Dr. Test"
    assert c.patch("/api/auth/me", json={"locale": "xx"}).status_code == 422


# ------------------------------------------------------------------------------------------- roles and access


def test_user_cannot_open_admin_pages(signin_env: Path) -> None:
    c = signed_in(make_user())
    for path in ("/api/admin/overview", "/api/admin/users", "/api/admin/usage", "/api/admin/settings", "/api/admin/audit"):
        r = c.get(path)
        assert r.status_code == 403 and key_of(r) == "auth.admin_only", path
    assert signed_in(make_user("master_admin")).get("/api/admin/overview").status_code == 200


def test_users_see_only_their_own_manuscripts(signin_env: Path) -> None:
    alice, bob = signed_in(make_user()), signed_in(make_user())
    data = build_one(load_spec("m1_quant_en"), planted=True)
    r = alice.post("/api/manuscripts", files={"file": ("mine.docx", data, DOCX)})
    assert r.status_code == 200, r.text
    mid = r.json()["id"]
    assert alice.get(f"/api/manuscripts/{mid}").status_code == 200
    assert bob.get(f"/api/manuscripts/{mid}").status_code == 404
    assert all(m["id"] != mid for m in bob.get("/api/manuscripts").json())
    assert bob.delete(f"/api/manuscripts/{mid}").status_code == 404
    assert alice.get(f"/api/manuscripts/{mid}").status_code == 200


def test_upload_rate_limit_per_user(signin_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "rate_limit_upload", "1/3600")
    c = signed_in(make_user())
    data = build_one(load_spec("m2_conceptual_en"), planted=False)
    assert c.post("/api/manuscripts", files={"file": ("a.docx", data, DOCX)}).status_code == 200
    r = c.post("/api/manuscripts", files={"file": ("b.docx", data, DOCX)})
    assert r.status_code == 429 and key_of(r) == "auth.rate_limited"
    # Another user has their own allowance.
    assert signed_in(make_user()).post("/api/manuscripts", files={"file": ("c.docx", data, DOCX)}).status_code == 200


# ------------------------------------------------------------------------------------ cross-site and startup


def test_cross_site_post_is_refused(signin_env: Path) -> None:
    address = make_user()
    c = TestClient(create_app())
    r = c.post("/api/auth/login", json={"email": address, "password": PASSWORD}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and key_of(r) == "auth.bad_origin"
    r = c.post("/api/auth/login", json={"email": address, "password": PASSWORD}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    ok = c.post(
        "/api/auth/login", json={"email": address, "password": PASSWORD}, headers={"Origin": "http://localhost:3000"}
    )
    assert ok.status_code == 200
    # Reading is not affected.
    assert c.get("/api/auth/me", headers={"Origin": "https://evil.example"}).status_code == 200


def test_security_headers(signin_env: Path) -> None:
    r = TestClient(create_app()).get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"


def test_production_refuses_development_user() -> None:
    key = base64.b64encode(bytes(32)).decode()
    s = get_settings().model_copy(update={"app_env": "production", "dev_user_login": True, "encryption_key": key})
    with pytest.raises(RuntimeError, match="DEV_USER_LOGIN"):
        _refuse_unsafe_production(s)
    ok = s.model_copy(update={"dev_user_login": False})
    _refuse_unsafe_production(ok)


@pytest.mark.parametrize("bad", ["not base64 at all!", "cdHxmMG6Zt5vDnEo-pr1wQ_dxjX2GTkWCGl0hRMSnUw=", "c2hvcnQ="])
def test_start_up_refuses_a_malformed_encryption_key(bad: str) -> None:
    """A wrong key must stop the server at start-up, not at the first upload or saved setting."""
    s = get_settings().model_copy(update={"encryption_key": bad})
    with pytest.raises(EncryptionKeyError, match="ENCRYPTION_KEY"):
        _refuse_unsafe_production(s)


def test_development_user_only_when_switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings()
    monkeypatch.setattr(s, "dev_user_login", True)
    assert TestClient(create_app()).get("/api/auth/me").json()["role"] == "master_admin"
    monkeypatch.setattr(s, "app_env", "production")
    assert TestClient(_app_without_check()).get("/api/auth/me").status_code == 401


def _app_without_check() -> Any:
    """create_app() refuses to start in production with DEV_USER_LOGIN on; build the routes anyway to prove the
    request-level check also refuses."""
    import app.main as main

    original = main._refuse_unsafe_production
    main._refuse_unsafe_production = lambda settings: None  # type: ignore[assignment]
    try:
        return main.create_app()
    finally:
        main._refuse_unsafe_production = original


def test_create_admin_command(monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    from app.cli import main

    address = new_email()
    monkeypatch.setattr("sys.stdin", io.StringIO("admin pass phrase 1\n"))
    assert main(["create-admin", address, "--password-stdin"]) == 0
    with new_session() as db:
        u = db.scalar(select(User).where(User.email == address))
        assert u is not None and u.role == "master_admin" and u.email_verified_at is not None and u.is_active
        assert auth.verify_password(u, "admin pass phrase 1")
    # Running it again for an existing account keeps the password and only confirms the role.
    assert main(["create-admin", address]) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO("short\n"))
    assert main(["create-admin", new_email(), "--password-stdin"]) == 2
