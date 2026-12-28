"""English and Bahasa Melayu message catalogues."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.core.i18n import available_locales, has_key, t

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
CATALOGUES = {loc: json.loads((APP / "i18n" / f"{loc}.json").read_text("utf-8")) for loc in ("en", "ms")}
EM_DASH = "\u2014"


def _flatten(d: dict, prefix: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        else:
            out[key] = v
    return out


FLAT = {loc: _flatten(c) for loc, c in CATALOGUES.items()}


def emitted_message_keys() -> set[str]:
    """Every message key that a rule module can emit, read from the source code."""
    keys: set[str] = set()
    for path in (APP / "checks" / "rules").glob("a*.py"):
        src = path.read_text("utf-8")
        for m in re.finditer(
            r'make_issue\([^)]*?"(A\d\d\.[a-z_]+)"(?:[^)]*?message_key="([A-Z]\d\d\.[a-z_]+)")?', src, re.DOTALL
        ):
            keys.add(m.group(2) or m.group(1))
        keys.update(re.findall(r'message_key="(A\d\d\.[a-z_]+)"', src))
    return keys


def test_both_locales_available() -> None:
    assert {"en", "ms"} <= set(available_locales())


def test_en_and_ms_have_the_same_keys() -> None:
    assert set(FLAT["en"]) == set(FLAT["ms"]), sorted(set(FLAT["en"]) ^ set(FLAT["ms"]))


@pytest.mark.parametrize("key", sorted(emitted_message_keys()))
def test_every_rule_message_has_all_four_texts(key: str) -> None:
    for loc in ("en", "ms"):
        for part in ("title", "problem", "why", "fix"):
            assert has_key(f"issues.{key}.{part}", loc), f"{loc}: issues.{key}.{part}"


@pytest.mark.parametrize("key", sorted(emitted_message_keys()))
def test_issue_titles_have_no_parameters(key: str) -> None:
    """Titles stay readable after the manuscript is deleted and parameters are purged."""
    for loc in ("en", "ms"):
        assert "{" not in t(f"issues.{key}.title", loc)


@pytest.mark.parametrize("loc", ["en", "ms"])
def test_no_em_dashes_in_user_facing_text(loc: str) -> None:
    offenders = [k for k, v in FLAT[loc].items() if EM_DASH in str(v)]
    assert offenders == []


def test_similarity_and_simulated_review_notices() -> None:
    """Integrity rules 3 and 4."""
    en = t("report.notice_similarity", "en")
    assert "iThenticate" in en and "Turnitin" in en
    assert FLAT["en"]["report.simulated_review_label"] == (
        "Simulated review for self-assessment. Not a prediction of the editor's decision."
    )
    assert FLAT["ms"]["report.simulated_review_label"]


def test_missing_key_falls_back_to_english_then_key() -> None:
    assert t("report.not_provided", "zz") == t("report.not_provided", "en")
    assert t("no.such.key", "ms") == "no.such.key"


def test_no_plagiarism_or_ai_probability_wording() -> None:
    """Integrity rule 3: never output plagiarism percentages or an AI-generated probability."""
    for loc in ("en", "ms"):
        for k, v in FLAT[loc].items():
            low = str(v).lower()
            assert "ai-generated probability" not in low and "plagiarism score" not in low, k
