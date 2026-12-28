"""Accounts: register, verify email, sign in and out, password reset and change, account settings.

Answers never reveal whether an email address has an account: registration, resend and "forgot password" give the
same reply either way, and a wrong email and a wrong password get the same error.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import api_error, current_user
from app.core import audit, auth, mailer, ratelimit
from app.core.config import get_settings
from app.core.i18n import available_locales
from app.core.quotas import ai_spent_this_month
from app.models.db import get_db
from app.models.orm import User

router = APIRouter(prefix="/api/auth", tags=["auth"])

_EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,63}$")


class RegisterIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=auth.MAX_PASSWORD_LENGTH + 1)
    display_name: str | None = Field(default=None, max_length=120)
    locale: str = "en"


class EmailIn(BaseModel):
    email: str = Field(max_length=320)


class TokenIn(BaseModel):
    token: str = Field(max_length=200)


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=auth.MAX_PASSWORD_LENGTH + 1)


class ResetIn(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(max_length=auth.MAX_PASSWORD_LENGTH + 1)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=auth.MAX_PASSWORD_LENGTH + 1)
    new_password: str = Field(max_length=auth.MAX_PASSWORD_LENGTH + 1)


class AccountIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    locale: str | None = None
    email_notifications: bool | None = None


def _valid_email(email: str) -> str:
    email = auth.normalise_email(email)
    if not _EMAIL_RE.match(email):
        raise api_error(422, "auth.invalid_email")
    return email


def _locale(value: str | None, fallback: str = "en") -> str:
    return value if value in available_locales() else fallback


def _check_password(password: str, email: str) -> None:
    problem = auth.password_problem(password, email, get_settings())
    if problem:
        raise api_error(422, problem, minimum=get_settings().password_min_length)


def _page(path: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}{path}"


def _link(path: str, token: str) -> str:
    return f"{_page(path)}?token={token}"


def _send_verification(db: Session, user: User) -> None:
    settings = get_settings()
    token = auth.issue_token(db, user, "verify_email", timedelta(hours=settings.verify_token_hours))
    db.commit()
    mailer.send(user.email, "verify", user.locale, url=_link("/verify", token), hours=settings.verify_token_hours)


def _send_reset(db: Session, user: User) -> None:
    settings = get_settings()
    token = auth.issue_token(db, user, "reset_password", timedelta(minutes=settings.reset_token_minutes))
    db.commit()
    mailer.send(user.email, "reset", user.locale, url=_link("/reset-password", token), minutes=settings.reset_token_minutes)


def _set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )


def _clear_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        settings.session_cookie_name, path="/", secure=settings.secure_cookies, httponly=True, samesite="lax"
    )


def account_view(db: Session, user: User) -> dict[str, Any]:
    """What the browser may know about the signed-in account."""
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": user.display_name,
        "locale": user.locale,
        "email_verified": user.email_verified_at is not None,
        "email_notifications": user.email_notifications,
        "monthly_ai_limit_usd": user.monthly_ai_limit_usd,
        "ai_spent_this_month_usd": round(ai_spent_this_month(db, user.id), 4),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=202)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    """Create an account and send the verification email. The reply is the same when the email is already taken."""
    settings = get_settings()
    ratelimit.enforce("register", ratelimit.client_ip(request), settings.rate_limit_register)
    email = _valid_email(body.email)
    _check_password(body.password, email)
    locale = _locale(body.locale)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        # Tell the owner of the address, not the person filling in the form.
        if ratelimit.hit("email", email, settings.rate_limit_email) is None:
            mailer.send(existing.email, "account_exists", existing.locale, url=_page("/forgot-password"))
        return {"status": "check_email"}
    user = User(
        email=email,
        role="user",
        password_hash=auth.hash_password(body.password),
        display_name=(body.display_name or "").strip() or None,
        locale=locale,
    )
    if not settings.require_email_verification:
        user.email_verified_at = auth.now()
    db.add(user)
    db.flush()
    audit.record(db, "auth.registered", user, target_type="user", target_id=user.id, request=request)
    db.commit()
    if settings.require_email_verification:
        ratelimit.hit("email", email, settings.rate_limit_email)
        _send_verification(db, user)
        return {"status": "check_email"}
    return {"status": "registered"}


@router.post("/verify-email")
def verify_email(body: TokenIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    user = auth.use_token(db, body.token, "verify_email")
    if user is None:
        raise api_error(400, "auth.token_invalid")
    if user.email_verified_at is None:
        user.email_verified_at = auth.now()
    audit.record(db, "auth.email_verified", user, target_type="user", target_id=user.id, request=request)
    db.commit()
    return {"status": "verified"}


@router.post("/resend-verification", status_code=202)
def resend_verification(body: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    settings = get_settings()
    ratelimit.enforce("email_ip", ratelimit.client_ip(request), settings.rate_limit_email)
    email = auth.normalise_email(body.email)
    user = db.scalar(select(User).where(User.email == email))
    if (
        user is not None
        and user.is_active
        and user.email_verified_at is None
        and ratelimit.hit("email", email, settings.rate_limit_email) is None
    ):
        _send_verification(db, user)
    return {"status": "check_email"}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    email = auth.normalise_email(body.email)
    ratelimit.enforce("login_ip", ratelimit.client_ip(request), settings.rate_limit_login)
    ratelimit.enforce("login_email", email, settings.rate_limit_login)
    user = db.scalar(select(User).where(User.email == email))
    if not auth.verify_password(user, body.password):
        if user is not None:
            audit.record(db, "auth.login_failed", user, target_type="user", target_id=user.id, request=request)
            db.commit()
        raise api_error(401, "auth.bad_credentials")
    assert user is not None
    if not user.is_active:
        raise api_error(403, "auth.account_disabled")
    if settings.require_email_verification and user.email_verified_at is None:
        raise api_error(403, "auth.email_not_verified")
    if auth.needs_rehash(user):
        user.password_hash = auth.hash_password(body.password)
    token = auth.create_session(db, user, settings)
    audit.record(db, "auth.login", user, target_type="user", target_id=user.id, request=request)
    db.commit()
    _set_cookie(response, token)
    return account_view(db, user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, str]:
    auth.revoke_session(db, request.cookies.get(get_settings().session_cookie_name))
    db.commit()
    _clear_cookie(response)
    return {"status": "signed_out"}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return account_view(db, user)


@router.patch("/me")
def update_me(body: AccountIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    if body.display_name is not None:
        user.display_name = body.display_name.strip() or None
    if body.locale is not None:
        if body.locale not in available_locales():
            raise api_error(422, "auth.invalid_locale")
        user.locale = body.locale
    if body.email_notifications is not None:
        user.email_notifications = body.email_notifications
    db.commit()
    return account_view(db, user)


@router.post("/forgot-password", status_code=202)
def forgot_password(body: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    settings = get_settings()
    ratelimit.enforce("email_ip", ratelimit.client_ip(request), settings.rate_limit_email)
    email = auth.normalise_email(body.email)
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.is_active and ratelimit.hit("email", email, settings.rate_limit_email) is None:
        _send_reset(db, user)
    return {"status": "check_email"}


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    user = auth.use_token(db, body.token, "reset_password")
    if user is None or not user.is_active:
        db.rollback()
        raise api_error(400, "auth.token_invalid")
    problem = auth.password_problem(body.password, user.email, get_settings())
    if problem:
        db.rollback()  # the link stays usable so the person can try a better password
        raise api_error(422, problem, minimum=get_settings().password_min_length)
    user.password_hash = auth.hash_password(body.password)
    if user.email_verified_at is None:
        user.email_verified_at = auth.now()  # the reset link proves the address works
    auth.revoke_all_sessions(db, user.id)
    audit.record(db, "auth.password_reset", user, target_type="user", target_id=user.id, request=request)
    db.commit()
    mailer.send(user.email, "password_changed", user.locale)
    return {"status": "password_reset"}


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, str]:
    settings = get_settings()
    ratelimit.enforce("login_email", user.email, settings.rate_limit_login)
    if not auth.verify_password(user, body.current_password):
        raise api_error(400, "auth.current_password_wrong")
    _check_password(body.new_password, user.email)
    user.password_hash = auth.hash_password(body.new_password)
    auth.revoke_all_sessions(db, user.id, keep_session_id=getattr(request.state, "session_id", None))
    audit.record(db, "auth.password_changed", user, target_type="user", target_id=user.id, request=request)
    db.commit()
    mailer.send(user.email, "password_changed", user.locale)
    return {"status": "password_changed"}
