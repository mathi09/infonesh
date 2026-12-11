"""The web interface's English and Bahasa Melayu message files stay complete and in step."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
MESSAGES = FRONTEND / "messages"
EM_DASH = "—"

pytestmark = pytest.mark.skipif(not MESSAGES.is_dir(), reason="frontend not present")


def _flatten(d: dict, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        else:
            out[key] = v
    return out


def _load(locale: str) -> dict[str, str]:
    return _flatten(json.loads((MESSAGES / f"{locale}.json").read_text("utf-8")))


def _source_files() -> list[Path]:
    files: list[Path] = []
    for folder in ("app", "components", "lib"):
        files += [p for p in (FRONTEND / folder).rglob("*.ts*") if "node_modules" not in p.parts]
    return files


def test_both_languages_have_the_same_keys() -> None:
    en, ms = _load("en"), _load("ms")
    assert sorted(set(en) - set(ms)) == []
    assert sorted(set(ms) - set(en)) == []


def test_placeholders_match_between_languages() -> None:
    en, ms = _load("en"), _load("ms")
    wrong = [k for k in en if set(re.findall(r"\{(\w+)\}", en[k])) != set(re.findall(r"\{(\w+)\}", ms[k]))]
    assert wrong == []


def test_every_fixed_key_used_in_the_code_exists() -> None:
    en = _load("en")
    missing: set[str] = set()
    for path in _source_files():
        for key in re.findall(r'\bt\(\s*"([a-z0-9_.]+)"', path.read_text("utf-8")):
            if key not in en:
                missing.add(f"{key} ({path.relative_to(FRONTEND)})")
    assert sorted(missing) == []


def test_no_em_dashes_in_interface_text() -> None:
    for locale in ("en", "ms"):
        assert [k for k, v in _load(locale).items() if EM_DASH in v] == []


def test_every_admin_setting_has_a_label_and_help_text() -> None:
    from app.core.runtime_settings import EDITABLE

    en = _load("en")
    missing = [
        f"admin.{part}.{spec.key}"
        for spec in EDITABLE
        for part in ("setting", "setting_help")
        if f"admin.{part}.{spec.key}" not in en
    ]
    missing += [f"admin.group.{g}" for g in {s.group for s in EDITABLE} if f"admin.group.{g}" not in en]
    assert missing == []
