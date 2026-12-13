"""Rate limits for sign-in, email, upload and review endpoints.

A limit is written "<count>/<seconds>", for example "10/900": at most 10 attempts in 15 minutes. The memory backend
keeps a sliding window per key inside one API process; the redis backend uses a fixed window shared by every process
(use it when the API runs more than one process). A refused request gets HTTP 429 with Retry-After and a message in
both languages.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import deque
from typing import Any

from fastapi import HTTPException, Request

from app.core.config import Settings, get_settings
from app.core.i18n import available_locales, t

log = logging.getLogger(__name__)

_lock = threading.Lock()
_windows: dict[str, deque[float]] = {}
_redis_client: Any = None


def parse_limit(spec: str) -> tuple[int, int] | None:
    """(count, seconds) from "count/seconds"; None (no limit) when empty or "0"."""
    spec = (spec or "").strip()
    if not spec or spec == "0":
        return None
    try:
        count_s, seconds_s = spec.split("/", 1)
        count, seconds = int(count_s), int(seconds_s)
    except ValueError as exc:
        raise ValueError(f"Rate limit {spec!r} must look like 10/900") from exc
    if count <= 0 or seconds <= 0:
        return None
    return count, seconds


def _key(bucket: str, ident: str) -> str:
    # Emails and IP addresses are hashed so the limiter never stores them in readable form.
    return f"rl:{bucket}:{hashlib.sha256(ident.strip().lower().encode()).hexdigest()[:32]}"


def _hit_memory(key: str, count: int, seconds: int, weight: int = 1) -> int | None:
    now = time.monotonic()
    with _lock:
        q = _windows.setdefault(key, deque())
        while q and q[0] <= now - seconds:
            q.popleft()
        if len(q) + weight > count:
            # Wait until enough earlier attempts have left the window for this one to fit.
            oldest_needed = q[min(len(q) - 1, len(q) + weight - count - 1)] if q else now
            return max(1, int(oldest_needed + seconds - now) + 1)
        q.extend([now] * weight)
        if len(_windows) > 50_000:  # bound memory: drop empty windows
            for k in [k for k, v in _windows.items() if not v]:
                _windows.pop(k, None)
    return None


def _hit_redis(key: str, count: int, seconds: int, settings: Settings, weight: int = 1) -> int | None:
    global _redis_client
    import redis

    if _redis_client is None:
        _redis_client = redis.Redis.from_url(settings.redis_url, socket_timeout=2)
    pipe = _redis_client.pipeline()
    pipe.incrby(key, weight)
    pipe.ttl(key)
    used, ttl = pipe.execute()
    if ttl is None or int(ttl) < 0:
        _redis_client.expire(key, seconds)
        ttl = seconds
    if int(used) > count:
        if weight > 1:
            # A refused batch must not use up the slots it asked for.
            _redis_client.decrby(key, weight)
        return max(1, int(ttl))
    return None


def hit(bucket: str, ident: str, spec: str, settings: Settings | None = None, weight: int = 1) -> int | None:
    """Count one attempt (or `weight` attempts at once, for a batch). Returns the seconds to wait when the limit is
    reached, else None. A weighted attempt is all or nothing: refused, it uses none of the allowance."""
    settings = settings or get_settings()
    limit = parse_limit(spec)
    if limit is None or not ident:
        return None
    count, seconds = limit
    key = _key(bucket, ident)
    if settings.rate_limit_backend == "redis":
        try:
            return _hit_redis(key, count, seconds, settings, weight)
        # Redis down: fall back to this process's own count rather than block everyone.
        except Exception as exc:  # noqa: BLE001
            log.warning("rate limiter: redis unavailable (%s), using the in-process limiter", type(exc).__name__)
    return _hit_memory(key, count, seconds, weight)


def limit_count(spec: str) -> int | None:
    """The number of attempts a limit allows in its window; None when there is no limit."""
    limit = parse_limit(spec)
    return limit[0] if limit else None


def too_many(retry_after: int) -> HTTPException:
    minutes = max(1, (retry_after + 59) // 60)
    return HTTPException(
        status_code=429,
        detail={
            "message_key": "auth.rate_limited",
            "params": {"minutes": minutes},
            "message": {loc: t("auth.rate_limited", loc, minutes=minutes) for loc in available_locales()},
        },
        headers={"Retry-After": str(retry_after)},
    )


def enforce(bucket: str, ident: str, spec: str, weight: int = 1) -> None:
    """Raise 429 when this attempt (or these `weight` attempts) would go over the limit."""
    wait = hit(bucket, ident, spec, weight=weight)
    if wait is not None:
        raise too_many(wait)


def client_ip(request: Request) -> str:
    """The caller's address. Behind Nginx, uvicorn runs with --proxy-headers so this is the real client."""
    return request.client.host if request.client else "unknown"


def reset() -> None:
    """Forget every in-process count (tests)."""
    with _lock:
        _windows.clear()
