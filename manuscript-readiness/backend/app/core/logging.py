"""Logging with run ids. Never log manuscript text: only ids, codes and counts."""

from __future__ import annotations

import logging
from contextvars import ContextVar

run_id_var: ContextVar[str] = ContextVar("run_id", default="-")


class _RunIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.run_id = run_id_var.get()
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logging once, adding the run id to every line."""
    root = logging.getLogger()
    if any(getattr(h, "_mr_handler", False) for h in root.handlers):
        return
    handler = logging.StreamHandler()
    handler._mr_handler = True  # type: ignore[attr-defined]
    handler.addFilter(_RunIdFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s run=%(run_id)s %(name)s: %(message)s"))
    root.addHandler(handler)
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)
