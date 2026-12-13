"""Message catalogues for API errors and report text.

Catalogues are JSON files in app/i18n/<locale>.json. Adding a language means adding a file;
no code changes. Missing keys fall back to English, then to the key itself.
"""

from __future__ import annotations

import json
import string
from functools import lru_cache
from pathlib import Path
from typing import Any

CATALOG_DIR = Path(__file__).resolve().parents[1] / "i18n"
DEFAULT_LOCALE = "en"


@lru_cache
def available_locales() -> list[str]:
    """Locales that have a catalogue file."""
    return sorted(p.stem for p in CATALOG_DIR.glob("*.json"))


@lru_cache
def _catalog(locale: str) -> dict[str, Any]:
    path = CATALOG_DIR / f"{locale}.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _lookup(catalog: dict[str, Any], key: str) -> Any:
    node: Any = catalog
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


class _SafeDict(dict):  # type: ignore[type-arg]
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _format(template: str, params: dict[str, Any]) -> str:
    clean = {k: (", ".join(map(str, v)) if isinstance(v, (list, tuple)) else v) for k, v in params.items()}
    return string.Formatter().vformat(template, (), _SafeDict(clean))


def t(key: str, locale: str = DEFAULT_LOCALE, **params: Any) -> str:
    """Translate a message key into the given locale, filling in parameters."""
    value = _lookup(_catalog(locale), key)
    if value is None and locale != DEFAULT_LOCALE:
        value = _lookup(_catalog(DEFAULT_LOCALE), key)
    if not isinstance(value, str):
        return key
    return _format(value, params)


def has_key(key: str, locale: str = DEFAULT_LOCALE) -> bool:
    """True if the key exists in the locale's catalogue."""
    return isinstance(_lookup(_catalog(locale), key), str)
