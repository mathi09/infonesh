"""Reference verification step of a review run (B2 Crossref, B4 OpenAlex fallback, data for B3 retractions).

Runs once per run, before the checks, because the results do not depend on the journal. Only reference metadata
(authors, year, title, source, DOI) leaves the server. Without a contact email the step is shown as "Not checked".
"""

from __future__ import annotations

import traceback
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.checks.refs.verify import verify_references
from app.connectors.http import ConnectorNotConfigured, PoliteClient
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.models.orm import ModuleProgress, utcnow
from app.models.refcheck import ReferenceVerification

log = get_logger(__name__)
COMMIT_EVERY = 5


def _row(db: Session, run_id: str, code: str) -> ModuleProgress:
    row = db.get(ModuleProgress, (run_id, code))
    if row is None:
        row = ModuleProgress(run_id=run_id, module_code=code)
        db.add(row)
    return row


def mark_not_checked(db: Session, run_id: str, codes: list[str], reason: str) -> None:
    """Show the steps as "Not checked" with the reason (no fake success)."""
    for code in codes:
        row = _row(db, run_id, code)
        row.status, row.error_key, row.finished_at = "not_checked", f"refcheck.reason.{reason}", utcnow()
    db.commit()


def parse_step(db: Session, run_id: str, owner_id: str, ms: Manuscript, config: ConfigBundle) -> None:
    """B1: the rules parsed the references at upload. Entries they could not read go to GROBID (PDF input, if
    GROBID_URL is set), then to the AI (if configured)."""
    from app.ai.base import AIUnavailable
    from app.ai.providers import get_provider, record_usage
    from app.parsing.references_ai import improve_references, needs_ai
    from app.parsing.references_grobid import improve_with_grobid

    row = _row(db, run_id, "B1")
    row.status, row.started_at = "running", utcnow()
    row.progress_total = len(ms.references)
    db.commit()
    threshold = float(config.get_path("references:parsing.ai_fallback_below", 0.6))
    grobid_error = None
    if ms.source_format == "pdf" and get_settings().grobid_url and any(needs_ai(r, threshold) for r in ms.references):
        grobid_error = improve_with_grobid(ms.references, config).error_key
    weak = [r for r in ms.references if needs_ai(r, threshold)]
    if weak:
        try:
            provider = get_provider()
        except AIUnavailable:
            row.error_key = "refcheck.ai_not_configured"
        else:
            outcome = improve_references(ms.references, provider, config)
            for result in outcome.results:
                record_usage(db, user_id=owner_id, module="B1", prompt=outcome.prompt, result=result, run_id=run_id)  # type: ignore[arg-type]
            row.error_key = outcome.error_key
    row.error_key = grobid_error or row.error_key
    row.progress_done = sum(1 for r in ms.references if not needs_ai(r, threshold))
    row.status, row.finished_at = "done", utcnow()
    db.commit()


def verify_run_references(
    db: Session,
    run_id: str,
    ms: Manuscript,
    config: ConfigBundle,
    client_factory: Callable[[], PoliteClient] | None = None,
) -> ReferenceVerification:
    """Look up every reference and record progress on the B2 and B4 rows."""
    b2, b4 = _row(db, run_id, "B2"), _row(db, run_id, "B4")
    refs = ms.references
    try:
        client = client_factory() if client_factory else PoliteClient(config=config)
    except ConnectorNotConfigured:
        mark_not_checked(db, run_id, ["B2", "B3", "B4"], "no_contact_email")
        return ReferenceVerification(available=False, reason="no_contact_email")
    now = utcnow()
    for row in (b2, b4):
        row.status, row.started_at, row.progress_done, row.progress_total = "running", now, 0, len(refs)
    db.commit()

    def progress(done: int, total: int) -> None:
        b2.progress_done, b2.progress_total = done, total
        if done % COMMIT_EVERY == 0 or done == total:
            db.commit()

    try:
        with client:
            checks = verify_references(refs, client, db, config, progress=progress)
    except Exception:  # noqa: BLE001 - a lookup problem must not stop the review
        db.rollback()
        log.error("reference verification failed: %s", traceback.format_exc(limit=3).splitlines()[-1])
        for row in (b2, b4):
            row.status, row.error_key, row.finished_at = "failed", "module.failed", utcnow()
        db.commit()
        return ReferenceVerification(available=False, reason="failed")
    unchecked = sum(c.status == "not_checked" for c in checks)
    via_openalex = sum(c.found_in == "openalex" for c in checks)
    b2.status, b2.finished_at = "done", utcnow()
    b2.error_key = "refcheck.some_not_checked" if unchecked else None
    b4.status, b4.finished_at = "done", utcnow()
    b4.progress_done, b4.progress_total = via_openalex, len(refs)
    db.commit()
    log.info("references: %d checked, %d not checked, %d via OpenAlex", len(checks) - unchecked, unchecked, via_openalex)
    return ReferenceVerification(checks=checks)
