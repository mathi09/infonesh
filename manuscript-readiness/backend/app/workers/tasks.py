"""Background tasks and the job dispatcher used by the API."""

from __future__ import annotations

import sys
import threading

from app.connectors.service import execute_job
from app.core import runtime_settings
from app.core.config import get_settings
from app.workers.celery_app import celery_app
from app.workers.pipeline import execute_run
from app.workers.retention import purge_expired


@celery_app.task(name="app.workers.tasks.run_review_task")
def run_review_task(run_id: str) -> None:
    """Execute a review run in the worker."""
    runtime_settings.maybe_refresh()  # settings changed on the Admin page
    execute_run(run_id)


@celery_app.task(name="app.workers.tasks.purge_expired_task")
def purge_expired_task() -> int:
    """Nightly retention purge."""
    runtime_settings.maybe_refresh()  # settings changed on the Admin page
    return purge_expired()


@celery_app.task(name="app.workers.tasks.connector_job_task")
def connector_job_task(job_id: str) -> None:
    """Run a Journal Connector job in the worker."""
    runtime_settings.maybe_refresh()  # settings changed on the Admin page
    execute_job(job_id)


@celery_app.task(name="app.workers.tasks.refresh_profiles_task")
def refresh_profiles_task(scope: str = "shared") -> str:
    """Scheduled refresh: 'shared' (monthly, with a report) or 'stale' (daily, profiles past the refresh period)."""
    runtime_settings.maybe_refresh()  # settings changed on the Admin page
    from app.connectors.refresh import refresh_profiles

    return refresh_profiles(scope)


def enqueue_connector_job(job_id: str) -> None:
    """Dispatch a connector job the same way as review runs."""
    backend = get_settings().job_backend
    if backend == "celery":
        connector_job_task.delay(job_id)
    elif backend == "thread":
        threading.Thread(target=execute_job, args=(job_id,), daemon=True).start()
    else:
        execute_job(job_id)


def enqueue_run(run_id: str) -> None:
    """Dispatch a run: celery (default), thread (no Redis needed) or sync (tests)."""
    backend = get_settings().job_backend
    if backend == "celery":
        run_review_task.delay(run_id)
    elif backend == "thread":
        threading.Thread(target=execute_run, args=(run_id,), daemon=True).start()
    else:
        execute_run(run_id)


def _run_in_order(run_ids: list[str]) -> None:
    for run_id in run_ids:
        execute_run(run_id)


def enqueue_runs(run_ids: list[str]) -> None:
    """Dispatch a batch. Celery spreads the runs over the worker's processes; the thread backend runs them one after
    another in a single thread, so a batch does not start ten reviews at once on a development machine."""
    backend = get_settings().job_backend
    if backend == "celery":
        for run_id in run_ids:
            run_review_task.delay(run_id)
    elif backend == "thread":
        threading.Thread(target=_run_in_order, args=(list(run_ids),), daemon=True).start()
    else:
        _run_in_order(run_ids)


if __name__ == "__main__":  # pragma: no cover
    if "purge" in sys.argv:
        print(purge_expired())
