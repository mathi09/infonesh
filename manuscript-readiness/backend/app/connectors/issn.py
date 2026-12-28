"""ISSN helpers: normalise, validate the check digit, find ISSNs in a search string."""

from __future__ import annotations

import re

ISSN_RE = re.compile(r"\b(\d{4})[-\s]?(\d{3}[\dXx])\b")


def check_digit_ok(issn: str) -> bool:
    """True when the ISSN's check digit is valid (ISO 3297, modulus 11)."""
    digits = issn.replace("-", "").upper()
    if not re.fullmatch(r"\d{7}[\dX]", digits):
        return False
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1), strict=True))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


def normalise(value: str | None) -> str | None:
    """'0921898x' -> '0921-898X'. Returns None for anything that is not a valid ISSN."""
    if not value:
        return None
    m = ISSN_RE.search(value)
    if not m:
        return None
    issn = f"{m.group(1)}-{m.group(2).upper()}"
    return issn if check_digit_ok(issn) else None


def find_issn(query: str) -> str | None:
    """The first valid ISSN in a search string, if any."""
    for m in ISSN_RE.finditer(query):
        issn = normalise(m.group(0))
        if issn:
            return issn
    return None
