"""The web interface's message files stay complete and in step.

English and Bahasa Melayu cover every key. The draft languages listed in locales.json cover every key outside the
Master Admin pages; a key they lack falls back to English in the interface.
"""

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


def _locales() -> list[dict]:
    return json.loads((MESSAGES / "locales.json").read_text("utf-8"))


def _drafts() -> list[str]:
    return [entry["code"] for entry in _locales() if entry.get("draft")]


def test_no_em_dashes_in_interface_text() -> None:
    for entry in _locales():
        assert [k for k, v in _load(entry["code"]).items() if EM_DASH in v] == [], entry["code"]


def test_every_listed_language_has_a_message_file() -> None:
    codes = [entry["code"] for entry in _locales()]
    assert codes[:2] == ["en", "ms"]
    assert len(codes) == len(set(codes))
    assert [c for c in codes if not (MESSAGES / f"{c}.json").is_file()] == []
    rtl = [entry["code"] for entry in _locales() if entry.get("dir") == "rtl"]
    assert rtl == ["ar"]


@pytest.mark.parametrize("code", ["zh", "ta", "ar"])
def test_draft_languages_cover_every_key_outside_admin(code: str) -> None:
    assert code in _drafts()
    en, draft = _load("en"), _load(code)
    assert sorted(set(draft) - set(en)) == [], "keys that English does not have"
    assert [k for k in draft if k.startswith("admin.")] == []
    missing = [k for k in en if not k.startswith("admin.") and k not in draft]
    assert missing == []


@pytest.mark.parametrize("code", ["zh", "ta", "ar"])
def test_draft_languages_keep_every_placeholder(code: str) -> None:
    en, draft = _load("en"), _load(code)
    wrong = [
        k
        for k, v in draft.items()
        if sorted(re.findall(r"\{(\w+)\}", v)) != sorted(re.findall(r"\{(\w+)\}", en[k])) or not v.strip()
    ]
    assert wrong == []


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


def test_arabic_text_starts_with_an_arabic_letter() -> None:
    """In the right-to-left layout each block takes its direction from its first letter (globals.css), so an Arabic
    string that starts with a Latin word, such as "ISSN", would be laid out left to right."""
    wrong = []
    for key, value in _load("ar").items():
        text = re.sub(r"\{\w+\}", "", value)
        first = re.search(r"[A-Za-z؀-ۿ]", text)
        if first and first.group(0).isascii() and re.search(r"[؀-ۿ]", text):
            wrong.append(key)
    assert wrong == []
