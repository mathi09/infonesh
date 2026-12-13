"""Settings the Master Admin changes on the Admin page: API keys, contact email, system name, AI model and prices.

They are stored encrypted in the system_settings table. A value stored there takes priority over the same setting
in .env; clearing it on the Admin page falls back to .env. Every API process re-reads them at most every 30 seconds
(and at once after a change in the same process); worker jobs read them when a job starts. Secret values are never
sent back to the browser: the Admin page shows only whether a key is set and where it comes from.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.orm import SystemSetting, User

log = logging.getLogger(__name__)

REFRESH_SECONDS = 30.0


@dataclass(frozen=True)
class EditableSetting:
    key: str
    group: str  # general | services | ai | limits
    kind: str  # text | email | secret | int | float | choice
    choices: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None


EDITABLE: tuple[EditableSetting, ...] = (
    EditableSetting("app_name", "general", "text"),
    EditableSetting("contact_email", "general", "email"),
    EditableSetting("retention_days", "limits", "int", minimum=1, maximum=365),
    EditableSetting("max_journals_per_run", "limits", "int", minimum=1, maximum=20),
    EditableSetting("max_batch_size", "limits", "int", minimum=1, maximum=50),
    EditableSetting("profile_refresh_days", "limits", "int", minimum=1, maximum=365),
    EditableSetting("openalex_api_key", "services", "secret"),
    EditableSetting("elsevier_api_key", "services", "secret"),
    EditableSetting("elsevier_insttoken", "services", "secret"),
    EditableSetting("clarivate_api_key", "services", "secret"),
    EditableSetting("ai_provider", "ai", "choice", choices=("anthropic", "openai", "gemini", "none")),
    EditableSetting("ai_model", "ai", "text"),
    EditableSetting("ai_effort", "ai", "choice", choices=("", "low", "medium", "high", "xhigh", "max")),
    EditableSetting("ai_max_tokens", "ai", "int", minimum=1000, maximum=128000),
    EditableSetting("anthropic_api_key", "ai", "secret"),
    EditableSetting("openai_api_key", "ai", "secret"),
    EditableSetting("gemini_api_key", "ai", "secret"),
    EditableSetting("ai_price_input_per_mtok_usd", "ai", "float", minimum=0, maximum=10000),
    EditableSetting("ai_price_output_per_mtok_usd", "ai", "float", minimum=0, maximum=10000),
    EditableSetting("ai_price_cache_read_per_mtok_usd", "ai", "float", minimum=0, maximum=10000),
    EditableSetting("ai_price_cache_write_per_mtok_usd", "ai", "float", minimum=0, maximum=10000),
)
BY_KEY = {s.key: s for s in EDITABLE}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_lock = threading.Lock()
# For each Settings object: the value a setting had (from .env) just before an admin value replaced it, so clearing
# the admin value restores it. Settings the admin never changed are never written, so .env stays in charge of them.
_replaced: dict[int, tuple[Settings, dict[str, Any]]] = {}
_last_applied: dict[int, float] = {}


class SettingError(ValueError):
    """A value the Admin page cannot accept. key: the i18n key; params: its parameters."""

    def __init__(self, key: str, **params: Any):
        super().__init__(key)
        self.key = key
        self.params = params


def _replaced_values(settings: Settings) -> dict[str, Any]:
    with _lock:
        entry = _replaced.get(id(settings))
        if entry is None or entry[0] is not settings:
            entry = (settings, {})
            _replaced[id(settings)] = entry
        return entry[1]


def env_value(settings: Settings, key: str) -> Any:
    """The value from .env (or the default) for a setting, whether or not an admin value is in force."""
    replaced = _replaced_values(settings)
    return replaced[key] if key in replaced else getattr(settings, key)


def parse_value(spec: EditableSetting, raw: str) -> Any:
    """Convert and check one value typed on the Admin page."""
    raw = raw.strip()
    if spec.kind in ("text", "secret"):
        if len(raw) > 500 or "\n" in raw:
            raise SettingError("admin.settings.invalid_text", setting=spec.key)
        return raw
    if spec.kind == "email":
        if raw and not _EMAIL_RE.match(raw):
            raise SettingError("admin.settings.invalid_email", setting=spec.key)
        return raw
    if spec.kind == "choice":
        if raw not in spec.choices:
            raise SettingError(
                "admin.settings.invalid_choice", setting=spec.key, choices=", ".join(c or '""' for c in spec.choices)
            )
        return raw
    try:
        value: float = int(raw) if spec.kind == "int" else float(raw)
    except ValueError as exc:
        raise SettingError("admin.settings.invalid_number", setting=spec.key) from exc
    if (spec.minimum is not None and value < spec.minimum) or (spec.maximum is not None and value > spec.maximum):
        raise SettingError("admin.settings.out_of_range", setting=spec.key, minimum=spec.minimum, maximum=spec.maximum)
    return value


def apply(db: Session, settings: Settings | None = None) -> None:
    """Put the stored admin values onto the settings object; restore the .env value of any setting cleared since."""
    settings = settings or get_settings()
    replaced = _replaced_values(settings)
    rows = {r.key: r.value for r in db.scalars(select(SystemSetting))}
    for spec in EDITABLE:
        if spec.key in rows:
            try:
                value = parse_value(spec, rows[spec.key])
            except SettingError:
                log.error("stored admin setting %s is not valid; the .env value is used", spec.key)
                if spec.key in replaced:
                    setattr(settings, spec.key, replaced.pop(spec.key))
                continue
            if spec.key not in replaced:
                replaced[spec.key] = getattr(settings, spec.key)
            setattr(settings, spec.key, value)
        elif spec.key in replaced:
            setattr(settings, spec.key, replaced.pop(spec.key))
    _last_applied[id(settings)] = time.monotonic()


def maybe_refresh(settings: Settings | None = None) -> None:
    """Re-read admin values when the last read is older than REFRESH_SECONDS. Never breaks a request."""
    settings = settings or get_settings()
    if time.monotonic() - _last_applied.get(id(settings), 0.0) < REFRESH_SECONDS:
        return
    from app.models.db import new_session

    try:
        with new_session() as db:
            apply(db, settings)
    except Exception as exc:  # noqa: BLE001 - e.g. the table does not exist yet before migrations
        _last_applied[id(settings)] = time.monotonic()
        log.warning("admin settings not read: %s", type(exc).__name__)


def describe(db: Session, settings: Settings | None = None) -> list[dict[str, Any]]:
    """For the Admin page. Secret values are never included, only whether they are set and where from."""
    settings = settings or get_settings()
    stored = {r.key: r for r in db.scalars(select(SystemSetting))}
    out: list[dict[str, Any]] = []
    for spec in EDITABLE:
        row = stored.get(spec.key)
        from_env = env_value(settings, spec.key)
        default = Settings.model_fields[spec.key].default
        if row is not None:
            source = "admin"
        elif from_env not in (None, "") and from_env != default:
            source = "env"
        elif from_env not in (None, ""):
            source = "default"
        else:
            source = "unset"
        current = getattr(settings, spec.key)
        item: dict[str, Any] = {
            "key": spec.key,
            "group": spec.group,
            "kind": spec.kind,
            "choices": list(spec.choices),
            "minimum": spec.minimum,
            "maximum": spec.maximum,
            "source": source,
            "is_set": current not in (None, ""),
            "updated_at": row.updated_at.isoformat() if row is not None and row.updated_at else None,
        }
        if spec.kind != "secret":
            item["value"] = current
        out.append(item)
    return out


def update(
    db: Session,
    actor: User,
    changes: dict[str, str | None],
    request: Request | None = None,
    settings: Settings | None = None,
) -> list[str]:
    """Store, change or clear admin values (None or "" clears). Validates all before saving any. Returns changed keys."""
    from app.core import audit

    settings = settings or get_settings()
    parsed: dict[str, Any] = {}
    for key, raw in changes.items():
        spec = BY_KEY.get(key)
        if spec is None:
            raise SettingError("admin.settings.unknown", setting=key)
        if raw is None or (raw.strip() == "" and spec.kind != "choice"):
            parsed[key] = None
        else:
            parsed[key] = parse_value(spec, raw)
    changed: list[str] = []
    for key, value in parsed.items():
        spec = BY_KEY[key]
        row = db.get(SystemSetting, key)
        if value is None:
            if row is None:
                continue
            db.delete(row)
            what = "cleared"
        else:
            text = str(value)
            if row is not None and row.value == text:
                continue
            if row is None:
                row = SystemSetting(key=key, value=text)
                db.add(row)
            else:
                row.value = text
            row.updated_at = datetime.now(UTC)
            row.updated_by = actor.id
            what = "changed"
        details: dict[str, Any] = {"setting": key, "what": what}
        if spec.kind != "secret" and value is not None:
            details["value"] = value
        audit.record(
            db, "admin.setting_changed", actor, target_type="setting", target_id=key, details=details, request=request
        )
        changed.append(key)
    db.commit()
    apply(db, settings)
    return changed
