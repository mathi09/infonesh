"""Shared API dependencies: database session, signed-in user, admin check, bilingual errors."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import session_user
from app.core.config import get_settings
from app.core.i18n import available_locales, t
from app.models.db import get_db
from app.models.orm import User


def api_error(status: int, key: str, **params: Any) -> HTTPException:
    """An HTTP error whose message is given in every available language."""
    return HTTPException(
        status_code=status,
        detail={
            "message_key": key,
            "params": params,
            "message": {loc: t(key, loc, **params) for loc in available_locales()},
        },
    )


def _dev_user(db: Session) -> User:
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == settings.dev_user_email))
    if user is None:
        user = User(email=settings.dev_user_email, role="master_admin")
        db.add(user)
        db.commit()
    return user


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """The signed-in user, or None. With DEV_USER_LOGIN (development and tests only) a request without a session
    acts as the development Master Admin."""
    settings = get_settings()
    found = session_user(db, request.cookies.get(settings.session_cookie_name))
    if found is not None:
        user, sess = found
        request.state.session_id = sess.id
        return user
    if settings.dev_user_login and not settings.is_production:
        request.state.session_id = None
        return _dev_user(db)
    return None


def current_user(user: User | None = Depends(optional_user)) -> User:
    """The signed-in user; 401 when there is no valid session."""
    if user is None:
        raise api_error(401, "auth.required")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    """The signed-in user, who must be a Master Admin."""
    if user.role != "master_admin":
        raise api_error(403, "auth.admin_only")
    return user
