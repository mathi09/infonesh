"""Quote verification for AI findings (integrity rule 2).

The model must quote the manuscript exactly. Each quote is searched for in the parsed paragraphs: first as an exact
substring (after normalising quotation marks, dashes and spaces), then with fuzzy matching
(rapidfuzz partial_ratio_alignment). A quote that scores below the threshold is "not found".
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from rapidfuzz import fuzz

from app.models.issue import MAX_QUOTE_WORDS
from app.models.manuscript import Manuscript

# One-to-one character replacements, so positions in the normalised text equal positions in the original.
_TRANSLATE = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "‚": "'",
        "‛": "'",
        "′": "'",
        "“": '"',
        "”": '"',
        "„": '"',
        "″": '"',
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "–": "-",
        "—": "-",
        "−": "-",
        " ": " ",
        " ": " ",
        " ": " ",
        "\t": " ",
    }
)
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…|\[\.\.\.\])\s*")


@dataclass
class QuoteMatch:
    """Where a quote was found."""

    par_index: int
    start: int
    end: int
    score: float


def normalise_for_match(text: str) -> str:
    """Normalise without changing the length (one character for one character)."""
    return text.translate(_TRANSLATE)


def clean_quote(quote: str) -> str:
    """Strip surrounding quotation marks and spaces, and cut to the 30-word limit."""
    q = normalise_for_match(quote or "").strip().strip("\"'").strip()
    q = re.sub(r"\s+", " ", q)
    words = q.split(" ")
    if len(words) > MAX_QUOTE_WORDS:
        q = " ".join(words[:MAX_QUOTE_WORDS])
    return q


def _best_part(quote: str) -> str:
    """A quote with an ellipsis is matched on its longest part."""
    parts = [p for p in _ELLIPSIS.split(quote) if p.strip()]
    return max(parts, key=len) if parts else quote


def locate_quote(
    ms: Manuscript,
    quote: str,
    threshold: float = 90,
    min_chars: int = 12,
    prefer: Iterable[int] | None = None,
) -> QuoteMatch | None:
    """Find a quote in the manuscript. Paragraphs in `prefer` are searched first; ties go to them."""
    q = _best_part(clean_quote(quote))
    if len(q) < min_chars:
        return None
    preferred = list(dict.fromkeys(prefer or []))
    order = preferred + [p.index for p in ms.paragraphs if p.index not in set(preferred)]
    texts = {p.index: normalise_for_match(p.text) for p in ms.paragraphs}
    collapsed_q = q.lower()

    # 1. Exact (case-insensitive), spaces collapsed in the paragraph by a regex that maps back to positions.
    pattern = re.compile(r"\s+".join(re.escape(w) for w in collapsed_q.split(" ")), re.IGNORECASE)
    for idx in order:
        m = pattern.search(texts.get(idx, ""))
        if m:
            return QuoteMatch(idx, m.start(), m.end(), 100.0)

    # 2. Fuzzy: best alignment over all paragraphs.
    best: QuoteMatch | None = None
    for idx in order:
        text = texts.get(idx, "")
        if len(text) < min_chars:
            continue
        res = fuzz.partial_ratio_alignment(collapsed_q, text.lower(), score_cutoff=threshold)
        if res is None:
            continue
        if best is None or res.score > best.score + 0.01:
            best = QuoteMatch(idx, res.dest_start, res.dest_end, round(res.score, 1))
    return best


def text_contains(haystack: str, phrase: str, threshold: float = 90) -> bool:
    """True if a phrase occurs in a text, exactly or by fuzzy match (used for journal scope phrases)."""
    p = clean_quote(phrase).lower()
    h = normalise_for_match(haystack or "").lower()
    if len(p) < 4:
        return False
    if re.sub(r"\s+", " ", p) in re.sub(r"\s+", " ", h):
        return True
    res = fuzz.partial_ratio_alignment(p, h, score_cutoff=threshold)
    return res is not None
