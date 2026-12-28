"""Monthly AI spending limits per user (Section 9: the Master Admin can set monthly limits per user).

Spending is the sum of the estimated cost of the user's AI calls since the first day of the current month (UTC).
Cost is known only when AI prices are configured (AI_PRICE_*); without prices a limit cannot be measured, and the
admin page says so.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orm import UsageEvent, User


def month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def ai_spent_this_month(db: Session, user_id: str, now: datetime | None = None) -> float:
    total = db.scalar(
        select(func.coalesce(func.sum(UsageEvent.ai_cost_usd), 0.0)).where(
            UsageEvent.user_id == user_id, UsageEvent.created_at >= month_start(now)
        )
    )
    return float(total or 0.0)


def ai_quota_block(db: Session, user_id: str, now: datetime | None = None) -> str | None:
    """An i18n key when the user has reached the monthly AI limit; None when AI may be used."""
    user = db.get(User, user_id)
    if user is None or user.monthly_ai_limit_usd is None:
        return None
    if ai_spent_this_month(db, user_id, now) >= user.monthly_ai_limit_usd:
        return "ai.quota_exceeded"
    return None
