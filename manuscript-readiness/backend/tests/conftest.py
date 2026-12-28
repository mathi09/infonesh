"""Shared test setup.

Tests never touch the development database, the real storage folder or the network. The environment below is set
before any application module reads its settings.
"""

from __future__ import annotations

import base64
import os
import secrets
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="mr-tests-"))
os.environ.update(
    {
        "APP_ENV": "test",
        "DATABASE_URL": f"sqlite:///{_TMP / 'test.db'}",
        "STORAGE_DIR": str(_TMP / "storage"),
        "ENCRYPTION_KEY": base64.b64encode(secrets.token_bytes(32)).decode(),
        "JOB_BACKEND": "sync",
        "CONTACT_EMAIL": "",
        # Most tests act as the development user; tests/test_auth.py switches this off to test sign-in.
        "DEV_USER_LOGIN": "true",
        # Upload and review limits are switched off here; tests/test_auth.py sets them itself.
        "RATE_LIMIT_UPLOAD": "0",
        "RATE_LIMIT_AI": "0",
    }
)

import pytest

from app.core.yaml_config import ConfigBundle, load_config
from tests.detection import write_detection_summary


@pytest.fixture(scope="session")
def config() -> ConfigBundle:
    """The YAML configuration shipped in /config."""
    return load_config()


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    """Create every table once in the temporary SQLite database."""
    from app.models import orm  # noqa: F401  (registers the tables)
    from app.models.db import Base, get_engine

    Base.metadata.create_all(get_engine())


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Write tests/reports/detection_summary.md after every full or partial run."""
    if getattr(session.config, "workerinput", None) is None and session.testscollected:
        write_detection_summary()
