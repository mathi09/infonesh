"""In-text citation extraction: author-date (APA 7, Harvard, including BM 'dan') and numeric
([1], [1-3], superscript, and (1) when the reference list is numbered)."""

from __future__ import annotations

import re

from app.models.manuscript import Citation, Manuscript, Paragraph

_YEAR = r"(?:1[6-9]\d{2}|20\d{2})[a-z]?"
_YEARISH = rf"(?:{_YEAR}|n\.d\.|in press|t\.t\.)"
_PAREN = re.compile(r"\(([^()]{2,500})\)")
_PART = re.compile(
    rf"^(?P<auth>.+?),?\s+(?P<years>{_YEARISH}(?:\s*,\s*{_YEARISH})*)"
    r"(?:\s*,\s*(?:p|pp|para|hlm|ms|chap)\.?\s*[\w–\-]+)?\s*$"
)
_PREFIX = re.compile(
    r"^(?:e\.g\.,?|i\.e\.,?|see also|see|cf\.|lihat juga|lihat|contohnya,?|seperti|rujuk|"
    r"as cited in|dalam)\s+",
    re.IGNORECASE,
)
_UP = r"[A-ZÀ-Þ]"
_NAME = rf"(?:(?:van|von|de|der|den|du|da|di|la|le|al|el|bin|binti|ibn|dos)\s+)*{_UP}[^\W\d_]*(?:['’\-][^\W\d_]+)*"
_NARRATIVE = re.compile(
    rf"(?P<auth>{_NAME}(?:\s+{_NAME})?(?:,\s+{_NAME}){{0,4}}(?:,?\s+(?:&|and|dan)\s+{_NAME}|\s+et\s+al\.?|\s+dkk\.?)?)"
    rf"\s+\((?P<years>{_YEAR}(?:\s*,\s*{_YEAR})*)(?:\s*,\s*(?:p|pp|hlm)\.?\s*[\w–\-]+)?\)"
)
_NUM_BRACKET = re.compile(r"\[(\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*\s*)\]")
_NUM_PAREN = re.compile(r"\((\d+(?:\s*[-–]\s*\d+)?(?:\s*,\s*\d+(?:\s*[-–]\s*\d+)?)*)\)")
_STOP_FIRST = {
    "table",
    "figure",
    "fig",
    "jadual",
    "rajah",
    "section",
    "chapter",
    "appendix",
    "lampiran",
    "in",
    "the",
    "this",
    "since",
    "during",
    "from",
    "until",
    "by",
    "of",
    "and",
    "phase",
    "model",
    "study",
    "kajian",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "januari",
    "februari",
    "mac",
    "mei",
    "jun",
    "julai",
    "ogos",
    "oktober",
    "disember",
    "act",
    "akta",
    "vol",
    "version",
    "wave",
    "year",
    "tahun",
    "between",
    "after",
    "before",
}


# Sentence-initial words that the narrative pattern can mistake for the first part of an author name.
_LEAD_WORDS = _STOP_FIRST | {
    "following",
    "according",
    "as",
    "while",
    "whereas",
    "unlike",
    "like",
    "both",
    "although",
    "however",
    "thus",
    "hence",
    "similarly",
    "moreover",
    "furthermore",
    "also",
    "based",
    "building",
    "drawing",
    "consistent",
    "recently",
    "earlier",
    "later",
    "here",
    "these",
    "those",
    "our",
    "their",
    "when",
    "where",
    "if",
    "for",
    "with",
    "using",
    "menurut",
    "mengikut",
    "berdasarkan",
    "walaupun",
    "oleh",
    "seperti",
    "manakala",
    "sebagaimana",
    "dalam",
    "kajian",
    "selain",
    "namun",
    "justeru",
    "contohnya",
}


def _expand_numbers(spec: str) -> list[int]:
    out: list[int] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.match(r"(\d+)\s*[-–]\s*(\d+)$", chunk)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if 0 < b - a < 200:
                out.extend(range(a, b + 1))
            continue
        if chunk.isdigit():
            out.append(int(chunk))
    return out


def _split_authors(auth: str) -> tuple[list[str], bool]:
    auth = re.sub(r"\[[^\]]*\]", "", auth)
    et_al = bool(re.search(r"\bet\s+al\b|\bdkk\b", auth))
    auth = re.sub(r",?\s*(?:et\s+al\.?|dkk\.?)", "", auth).strip(" ,")
    parts = re.split(r"\s*(?:,\s*&|&|,\s*and\s+|\s+and\s+|\s+dan\s+|,)\s*", auth)
    return [p.strip() for p in parts if p.strip()], et_al


def _valid_authors(names: list[str]) -> bool:
    if not names:
        return False
    for n in names:
        if re.search(r"\d", n) or len(n.split()) > 7:
            return False
        first = n.split()[0]
        if not re.match(_UP, first) and first.lower() not in {
            "van",
            "von",
            "de",
            "der",
            "den",
            "du",
            "da",
            "di",
            "la",
            "le",
            "al",
            "el",
            "bin",
            "binti",
            "ibn",
            "dos",
        }:
            return False
    return names[0].split()[0].lower().strip(".") not in _STOP_FIRST


def _years(spec: str) -> list[tuple[str | None, str]]:
    out: list[tuple[str | None, str]] = []
    for y in re.split(r"\s*,\s*", spec.strip()):
        m = re.match(r"(\d{4})([a-z]?)$", y)
        if m:
            out.append((m.group(1), m.group(2)))
        elif y:
            out.append((None, y))
    return out


def extract_author_date(p: Paragraph) -> list[Citation]:
    """Parenthetical and narrative author-date citations in one paragraph."""
    text = p.text
    found: list[Citation] = []
    taken: list[tuple[int, int]] = []
    for m in _PAREN.finditer(text):
        inner, base = m.group(1), m.start(1)
        if not re.search(_YEARISH, inner):
            continue
        offset = 0
        for raw_part in inner.split(";"):
            part_start = base + offset
            offset += len(raw_part) + 1
            part = raw_part.strip()
            lead = len(raw_part) - len(raw_part.lstrip())
            part = _PREFIX.sub("", part)
            pm = _PART.match(part)
            if not pm:
                continue
            names, et_al = _split_authors(pm.group("auth"))
            if not _valid_authors(names):
                continue
            s = part_start + lead
            e = part_start + len(raw_part.rstrip())
            for year, suffix in _years(pm.group("years")):
                found.append(
                    Citation(
                        kind="author_date",
                        raw=text[s:e],
                        authors=names,
                        et_al=et_al,
                        year=year,
                        year_suffix=suffix if year else "",
                        par_index=p.index,
                        start=s,
                        end=e,
                    )
                )
            taken.append((m.start(), m.end()))
    for m in _NARRATIVE.finditer(text):
        if any(a <= m.start("years") < b for a, b in taken):
            continue
        auth, start = m.group("auth"), m.start()
        names, et_al = _split_authors(auth)
        first_words = names[0].split() if names else []
        if len(first_words) == 2 and first_words[0].lower() in _LEAD_WORDS:
            # "The Fornell and Larcker (1981)", "Following Krejcie and Morgan (1970)"
            trimmed = auth[len(first_words[0]) :].lstrip()
            start = m.start() + len(auth) - len(trimmed)
            names, et_al = _split_authors(trimmed)
        if not _valid_authors(names):
            continue
        for year, suffix in _years(m.group("years")):
            found.append(
                Citation(
                    kind="author_date",
                    raw=text[start : m.end()],
                    authors=names,
                    et_al=et_al,
                    year=year,
                    year_suffix=suffix,
                    narrative=True,
                    par_index=p.index,
                    start=start,
                    end=m.end(),
                )
            )
    return found


def extract_numeric(p: Paragraph, allow_paren: bool) -> list[Citation]:
    """Bracketed, superscript and (when allowed) parenthesised numeric citations."""
    found: list[Citation] = []
    for m in _NUM_BRACKET.finditer(p.text):
        nums = _expand_numbers(m.group(1))
        if nums:
            found.append(
                Citation(kind="numeric", raw=m.group(0), numbers=nums, par_index=p.index, start=m.start(), end=m.end())
            )
    if allow_paren:
        for m in _NUM_PAREN.finditer(p.text):
            nums = _expand_numbers(m.group(1))
            if nums:
                found.append(
                    Citation(kind="numeric", raw=m.group(0), numbers=nums, par_index=p.index, start=m.start(), end=m.end())
                )
    run_start, buf = None, ""
    for run in [*p.runs, None]:
        if run is not None and run.superscript and re.fullmatch(r"[\d,\s–\-]+", run.text):
            if run_start is None:
                run_start = run.start
            buf += run.text
            continue
        if run_start is not None and buf.strip():
            nums = _expand_numbers(buf.replace(" ", ""))
            if nums:
                found.append(
                    Citation(
                        kind="numeric",
                        raw=buf.strip(),
                        numbers=nums,
                        par_index=p.index,
                        start=run_start,
                        end=run_start + len(buf),
                    )
                )
        run_start, buf = None, ""
    return found


def extract_citations(ms: Manuscript) -> None:
    """Fill ms.citations and ms.citation_style_detected."""
    skip = ms.excluded_pars(("references", "title", "front_matter", "keywords")) | ms.heading_pars()
    candidates = [p for p in ms.paragraphs if p.index not in skip and p.text.strip()]
    numbered_refs = sum(1 for r in ms.references if r.number is not None)
    author_date: list[Citation] = []
    numeric: list[Citation] = []
    for p in candidates:
        author_date.extend(extract_author_date(p))
        numeric.extend(extract_numeric(p, allow_paren=False))
    if not numeric and numbered_refs >= max(3, len(ms.references) // 2):
        for p in candidates:
            numeric.extend(extract_numeric(p, allow_paren=True))
    if len(numeric) > len(author_date):
        ms.citation_style_detected = "numeric"
        ms.citations = numeric
    elif author_date:
        ms.citation_style_detected = "author_date"
        ms.citations = author_date
    else:
        ms.citation_style_detected = "unknown"
        ms.citations = []
