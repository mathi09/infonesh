"""Celery application and schedule: nightly retention purge, daily refresh of stale journal profiles,
monthly refresh of every shared profile (with a report of journals that could not be reached)."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging()
_settings = get_settings()

celery_app = Celery(
    "manuscript_readiness", broker=_settings.redis_url, backend=_settings.redis_url, include=["app.workers.tasks"]
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    beat_schedule={
        "retention-purge-nightly": {"task": "app.workers.tasks.purge_expired_task", "schedule": crontab(hour=2, minute=17)},
        "profiles-refresh-stale-daily": {
            "task": "app.workers.tasks.refresh_profiles_task",
            "schedule": crontab(hour=3, minute=41),
            "args": ("stale",),
        },
        "profiles-refresh-shared-monthly": {
            "task": "app.workers.tasks.refresh_profiles_task",
            "schedule": crontab(day_of_month=1, hour=4, minute=23),
            "args": ("shared",),
        },
    },
)
