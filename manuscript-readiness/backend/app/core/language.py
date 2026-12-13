"""Deterministic English / Bahasa Melayu detection by stop-word ratio.

No text leaves the server. Returns ("en" | "ms", confidence 0..1).
"""

from __future__ import annotations

import re

_EN = {
    "the",
    "of",
    "and",
    "to",
    "in",
    "is",
    "that",
    "for",
    "this",
    "with",
    "are",
    "on",
    "as",
    "by",
    "be",
    "was",
    "were",
    "which",
    "from",
    "their",
    "it",
    "an",
    "or",
    "these",
    "has",
    "have",
}
_MS = {
    "yang",
    "dan",
    "di",
    "dalam",
    "untuk",
    "ini",
    "kepada",
    "dengan",
    "adalah",
    "oleh",
    "pada",
    "tidak",
    "akan",
    "bagi",
    "kajian",
    "telah",
    "mereka",
    "daripada",
    "secara",
    "juga",
    "ialah",
    "iaitu",
    "serta",
    "atau",
    "boleh",
    "merupakan",
}
_WORD = re.compile(r"[a-zA-Z]+")


def detect_language(text: str) -> tuple[str, float]:
    """Detect whether text is English or Bahasa Melayu."""
    words = [w.lower() for w in _WORD.findall(text[:200_000])]
    en = sum(1 for w in words if w in _EN)
    ms = sum(1 for w in words if w in _MS)
    total = en + ms
    if total == 0:
        return "en", 0.0
    if ms > en:
        return "ms", round(ms / total, 2)
    return "en", round(en / total, 2)
