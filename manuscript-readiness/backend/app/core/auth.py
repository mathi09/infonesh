"""Passwords, sessions and one-time tokens.

- Passwords are hashed with Argon2id (argon2-cffi defaults, which follow RFC 9106's recommended settings).
- A session is a random 256-bit value in an HttpOnly cookie. The database keeps only its SHA-256 hash, so a copy of
  the database cannot be used to sign in.
- Email verification and password reset use single-use random tokens with an expiry; only their hashes are stored.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.orm import AuthToken, User, UserSession

_hasher = PasswordHasher()
MAX_PASSWORD_LENGTH = 256
# A hash used when the email is unknown, so a failed sign-in takes the same time either way.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; they are stored in UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def normalise_email(email: str) -> str:
    return email.strip().lower()


def password_problem(password: str, email: str, settings: Settings) -> str | None:
    """An i18n key when the password is not acceptable; None when it is."""
    if len(password) < settings.password_min_length:
        return "auth.password_too_short"
    if len(password) > MAX_PASSWORD_LENGTH:
        return "auth.password_too_long"
    if password.strip().lower() in {normalise_email(email), normalise_email(email).split("@")[0]}:
        return "auth.password_is_email"
    if len(set(password)) < 4:
        return "auth.password_too_simple"
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(user: User | None, password: str) -> bool:
    """True when the password matches. Takes about the same time for unknown users."""
    stored = user.password_hash if user is not None and user.password_hash else _DUMMY_HASH
    try:
        ok = _hasher.verify(stored, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    return ok and user is not None and bool(user.password_hash)


def needs_rehash(user: User) -> bool:
    return bool(user.password_hash) and _hasher.check_needs_rehash(user.password_hash or "")


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------------------------------------------- sessions


def create_session(db: Session, user: User, settings: Settings) -> str:
    """Start a session and return the cookie value (shown only once)."""
    token = secrets.token_urlsafe(32)
    db.add(UserSession(user_id=user.id, token_hash=_digest(token), expires_at=now() + timedelta(days=settings.session_days)))
    user.last_login_at = now()
    return token


def session_user(db: Session, token: str | None) -> tuple[User, UserSession] | None:
    """The user of a valid, unexpired session; None otherwise."""
    if not token or len(token) > 200:
        return None
    sess = db.scalar(select(UserSession).where(UserSession.token_hash == _digest(token)))
    if sess is None or sess.revoked_at is not None or _aware(sess.expires_at) <= now():
        return None
    user = db.get(User, sess.user_id)
    if user is None or not user.is_active:
        return None
    if (now() - _aware(sess.last_seen_at)) > timedelta(minutes=5):
        sess.last_seen_at = now()
        db.commit()
    return user, sess


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    db.execute(update(UserSession).where(UserSession.token_hash == _digest(token)).values(revoked_at=now()))


def revoke_all_sessions(db: Session, user_id: str, keep_session_id: str | None = None) -> None:
    """Sign out every browser of this user (after a password change or reset, or when an admin disables the account)."""
    q = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if keep_session_id:
        q = q.where(UserSession.id != keep_session_id)
    db.execute(q.values(revoked_at=now()))


# ------------------------------------------------------------------------------------------------ one-time tokens


def issue_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    """A new single-use token. Earlier unused tokens of the same purpose stop working."""
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None))
        .values(used_at=now())
    )
    token = secrets.token_urlsafe(32)
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=_digest(token), expires_at=now() + lifetime))
    return token


def use_token(db: Session, token: str, purpose: str) -> User | None:
    """The user of a valid token, which is then used up; None when the token is unknown, used or expired."""
    if not token or len(token) > 200:
        return None
    rec = db.scalar(select(AuthToken).where(AuthToken.token_hash == _digest(token), AuthToken.purpose == purpose))
    if rec is None or rec.used_at is not None or _aware(rec.expires_at) <= now():
        return None
    rec.used_at = now()
    return db.get(User, rec.user_id)
