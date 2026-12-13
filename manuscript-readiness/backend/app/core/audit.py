"""Audit log: who did what, for admin actions and sign-in events.

Entries never hold manuscript content, passwords, tokens or API key values. A changed secret is recorded as
"changed" or "cleared" only.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.ratelimit import client_ip
from app.models.orm import AuditLog, User

log = logging.getLogger(__name__)


def record(
    db: Session,
    action: str,
    actor: User | None = None,
    *,
    target_type: str | None = None,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
    request: Request | None = None,
    actor_email: str | None = None,
) -> None:
    """Add an audit entry to the session (the caller commits with its own change)."""
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            actor_email=actor.email if actor else actor_email,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details or None,
            ip=client_ip(request) if request is not None else None,
        )
    )
    log.info("audit %s target=%s:%s", action, target_type, target_id)
