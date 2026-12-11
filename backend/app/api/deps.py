"""Shared API dependencies: database session, current user, bilingual errors."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def current_user(db: Session = Depends(get_db)) -> User:
    """Phase 1: a single development user. Sign-in arrives in Phase 6; production refuses until then."""
    settings = get_settings()
    if settings.is_production:
        raise api_error(503, "auth.not_available")
    user = db.scalar(select(User).where(User.email == settings.dev_user_email))
    if user is None:
        user = User(email=settings.dev_user_email, role="master_admin")
        db.add(user)
        db.commit()
    return user
