"""Freshness (Section 6.5): scheduled refreshes, refresh before a review, and the refresh report."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.http import ConnectorNotConfigured, PoliteClient
from app.connectors.service import connect_profile, refresh_due
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle, load_config
from app.models.db import new_session
from app.models.orm import ConnectorJob, JournalProfileRecord, RefreshReport, utcnow

log = get_logger(__name__)
CONNECTED = ("connected", "partial", "not_accessible")


def refresh_one(
    db: Session,
    rec: JournalProfileRecord,
    user_id: str | None,
    settings: Settings,
    config: ConfigBundle,
    client: PoliteClient | None = None,
) -> ConnectorJob:
    """Refresh one profile now (synchronously) and return the finished job."""
    job = ConnectorJob(profile_id=rec.id, user_id=user_id, kind="refresh", status="running")
    db.add(job)
    db.flush()
    try:
        connect_profile(db, job, settings, config, client)
        job.status = "done"
    except ConnectorNotConfigured:
        job.status, job.error_key = "failed", "connector.no_contact_email"
    except Exception:
        log.warning("profile refresh failed", extra={"profile_id": rec.id}, exc_info=True)
        job.status, job.error_key = "failed", "connector.failed"
    job.finished_at = utcnow()
    db.flush()
    return job


def refresh_profiles(scope: str = "shared", db: Session | None = None, client: PoliteClient | None = None) -> str:
    """Refresh 'shared' profiles (monthly) or connected profiles past the refresh period ('stale').

    Writes a RefreshReport listing journals that could not be reached. Returns a one-line summary.
    """
    settings, config = get_settings(), load_config()
    own = db is None
    db = db or new_session()
    try:
        q = select(JournalProfileRecord).where(
            JournalProfileRecord.deleted_at.is_(None), JournalProfileRecord.connector_status.in_(CONNECTED)
        )
        if scope == "shared":
            q = q.where(JournalProfileRecord.visibility == "shared")
        recs = [r for r in db.scalars(q) if scope == "shared" or refresh_due(r, settings)]
        report = RefreshReport()
        db.add(report)
        db.commit()
        results: list[dict[str, Any]] = []
        for rec in recs:
            job = refresh_one(db, rec, None, settings, config, client)
            results.append(
                {
                    "profile_id": rec.id,
                    "journal_name": rec.journal_name,
                    "status": job.status,
                    "outcome": job.outcome,
                    "error_key": job.error_key,
                    "reached": job.status == "done" and job.outcome not in (None, "not_accessible", "not_accessible_no_ai"),
                }
            )
            db.commit()
        report.results = {"scope": scope, "journals": results}
        report.finished_at = utcnow()
        db.commit()
        unreachable = [r["journal_name"] for r in results if not r["reached"]]
        return json.dumps({"scope": scope, "refreshed": len(results), "could_not_reach": unreachable})
    finally:
        if own:
            db.close()
