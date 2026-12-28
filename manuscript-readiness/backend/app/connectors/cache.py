"""Page store (raw HTML or PDF with retrieval date and hash) and the bibliographic API cache.

Guideline pages are public, so they are stored compressed but not encrypted, under storage/pages/.
Only metadata goes to bibliographic APIs and only metadata comes back into the cache.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.connectors.extract import ExtractedPage
from app.connectors.http import AccessStatus, FetchResult, PoliteClient
from app.core.config import get_settings
from app.models.orm import ApiCacheEntry, FetchedPage


def _pages_dir() -> Path:
    d = get_settings().storage_dir / "pages"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_raw(body: bytes) -> str:
    """Store raw bytes once per content hash. Returns the storage key."""
    digest = hashlib.sha256(body).hexdigest()
    key = f"pages/{digest}.gz"
    path = get_settings().storage_dir / key
    if not path.exists():
        _pages_dir()
        path.write_bytes(gzip.compress(body))
    return key


def load_raw(key: str) -> bytes:
    """Read stored raw bytes."""
    root = get_settings().storage_dir.resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise ValueError("Invalid page key")
    return gzip.decompress(path.read_bytes())


def record_page(
    db: Session,
    result: FetchResult,
    page_type: str,
    found_by: str,
    profile_id: str | None,
    job_id: str | None,
    extracted: ExtractedPage | None = None,
) -> FetchedPage:
    """Store one fetched page (or the refusal) with its retrieval date and content hash."""
    row = FetchedPage(
        profile_id=profile_id,
        job_id=job_id,
        url=result.url,
        final_url=result.final_url,
        page_type=page_type,
        found_by=found_by,
        access_status=result.status.value,
        http_status=result.http_status,
        reason=result.reason,
        content_type=result.content_type,
        content_hash=result.content_hash,
        retrieved_at=result.retrieved_at,
        title=extracted.title if extracted else None,
        text=extracted.text if extracted else None,
        raw_key=save_raw(result.body) if result.ok and result.body else None,
    )
    db.add(row)
    db.flush()
    return row


def record_manual(
    db: Session, text: str, page_type: str, found_by: str, profile_id: str, job_id: str | None, url: str | None = None
) -> FetchedPage:
    """Store text the user pasted or a document the user uploaded, as a source page."""
    body = text.encode("utf-8")
    row = FetchedPage(
        profile_id=profile_id,
        job_id=job_id,
        url=url or "manual:",
        final_url=url,
        page_type=page_type,
        found_by=found_by,
        access_status=AccessStatus.OK.value,
        content_type="text/plain",
        content_hash=hashlib.sha256(body).hexdigest(),
        retrieved_at=datetime.now(UTC),
        title=None,
        text=text,
        raw_key=save_raw(body),
    )
    db.add(row)
    db.flush()
    return row


def cached_api_get(
    db: Session | None,
    client: PoliteClient,
    url: str,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    max_age: timedelta = timedelta(days=7),
    transform: Callable[[Any], Any] | None = None,
) -> tuple[int | None, Any, datetime]:
    """GET a JSON API with a local cache. Returns (http status, parsed JSON or None, retrieval time).

    The cache key leaves out the contact email and API keys, which the client adds itself.
    `transform` trims the answer before it is stored and returned (keep only the fields that are used).
    """
    key_src = url + "?" + json.dumps(sorted((params or {}).items()))
    key = hashlib.sha256(key_src.encode()).hexdigest()
    now = datetime.now(UTC)
    if db is not None:
        row = db.get(ApiCacheEntry, key)
        if row is not None:
            retrieved = row.retrieved_at if row.retrieved_at.tzinfo else row.retrieved_at.replace(tzinfo=UTC)
            if now - retrieved < max_age:
                return row.http_status, row.body, retrieved
    res = client.get_api(url, params=params, headers=headers)
    body: Any = None
    if res.ok:
        try:
            body = res.json()
        except ValueError:
            body = None
        if body is not None and transform is not None:
            body = transform(body)
    if db is not None and res.http_status is not None and (res.ok or res.http_status == 404):
        row = db.get(ApiCacheEntry, key)
        if row is None:
            row = ApiCacheEntry(key=key, url=url)
            db.add(row)
        row.http_status, row.body, row.retrieved_at = res.http_status, body, res.retrieved_at
        db.flush()
    return res.http_status, body, res.retrieved_at


def purge_api_cache(db: Session, older_than: timedelta) -> int:
    """Delete cached API answers retrieved before now - older_than. Returns how many rows were deleted."""
    from sqlalchemy import delete

    cutoff = datetime.now(UTC) - older_than
    n = db.execute(delete(ApiCacheEntry).where(ApiCacheEntry.retrieved_at < cutoff)).rowcount or 0
    db.commit()
    return int(n)
