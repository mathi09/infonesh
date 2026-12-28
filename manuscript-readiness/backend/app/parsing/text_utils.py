"""Text helpers: word counting, sentence splitting, normalisation and quotes."""

from __future__ import annotations

import re
import unicodedata

WORD_RE = re.compile(r"[^\s]+")
_HAS_ALNUM = re.compile(r"[^\W_]", re.UNICODE)

_ABBREVIATIONS = {
    "al",
    "e.g",
    "i.e",
    "etc",
    "vs",
    "cf",
    "p",
    "pp",
    "fig",
    "no",
    "vol",
    "eds",
    "ed",
    "dr",
    "prof",
    "mr",
    "mrs",
    "ms",
    "st",
    "jan",
    "feb",
    "mar",
    "apr",
    "jun",
    "jul",
    "aug",
    "sep",
    "sept",
    "oct",
    "nov",
    "dec",
    "approx",
    "dll",
    "dsb",
    "hlm",
    "dkk",
    "sdn",
    "bhd",
    "inc",
    "ltd",
    "co",
    "corp",
    "n.d",
}
_SENT_END = re.compile(r"[.!?][\"'”’)\]]*\s+(?=[\"“(\[]?[A-Z0-9])")


def count_words(text: str) -> int:
    """Count tokens separated by whitespace that contain at least one letter or digit.

    This differs slightly from Microsoft Word's count (Word counts some symbols as words),
    so reports state the counting rule.
    """
    return sum(1 for tok in WORD_RE.findall(text) if _HAS_ALNUM.search(tok))


def normalise(text: str) -> str:
    """Lowercase, strip accents and punctuation, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Return (start, end) spans of sentences in a paragraph."""
    spans: list[tuple[int, int]] = []
    start = 0
    for m in _SENT_END.finditer(text):
        before = text[start : m.start() + 1]
        last = re.findall(r"([A-Za-z.]+)\.$", before.strip())
        token = last[-1].lower() if last else ""
        if token in _ABBREVIATIONS or (re.fullmatch(r"[A-Z]", token.upper()) and len(token) == 1):
            continue
        end = m.start() + 1
        while end < len(text) and text[end] in "\"'”’)]":
            end += 1
        if text[start:end].strip():
            spans.append((start, end))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text.rstrip())))
    return spans


def quote_for_span(text: str, start: int, end: int, max_words: int = 30) -> str:
    """An exact excerpt of the paragraph (at most max_words words) around a span."""
    for s, e in split_sentences(text):
        if s <= start < e or s < end <= e:
            sentence = text[s:e].strip()
            if len(sentence.split()) <= max_words:
                return sentence
            break
    words = list(re.finditer(r"\S+", text))
    if not words:
        return ""
    idx = next((i for i, w in enumerate(words) if w.end() > start), len(words) - 1)
    half = max_words // 2
    lo = max(0, idx - half)
    hi = min(len(words), lo + max_words)
    lo = max(0, hi - max_words)
    return text[words[lo].start() : words[hi - 1].end()]


def first_words(text: str, n: int = 30) -> str:
    """The first n words of a text, exactly as written."""
    words = list(re.finditer(r"\S+", text))
    if len(words) <= n:
        return text.strip()
    return text[words[0].start() : words[n - 1].end()]
