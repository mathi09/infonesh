"""Reference parsing (B1): structured fields for each entry in the reference list.

Rules first. The Phase 1 splitter (references_basic) finds authors, year, title, source and DOI; this module
adds volume, issue, pages, publisher and edition, cleans author names written initials-first (IEEE style) and
sets a confidence. Entries below `ai_fallback_below` in config/references.yaml are offered to the AI fallback
(references_ai) during a run, or come from GROBID for PDF input.
"""

from __future__ import annotations

import re

from app.models.manuscript import Manuscript, ReferenceEntry
from app.parsing.references_basic import parse_reference as _basic

_DASH = "-–—‑"
_PAGES = rf"(?:pp?\.\s*)?([A-Za-z]?\d+)(?:\s*[{_DASH}]\s*([A-Za-z]?\d+))?"
# APA / Harvard: "Source, 13(3), 319-340" or "Source, 114, 254-280" or "13(3), pp. 319-340" or "372, n71"
_VIP_APA = re.compile(rf",\s*(\d+)\s*(?:\(([^)]{{1,20}})\))?\s*,\s*{_PAGES}\s*(?:[.,;]|$)")
# Vancouver: "1989;13(3):319-40." or "2017;114:254-80."
_VIP_VANC = re.compile(rf"\b(?:1[6-9]|20)\d{{2}}[^;]{{0,20}};\s*(\d+)\s*(?:\(([^)]{{1,20}})\))?\s*:\s*{_PAGES}")
# IEEE: "vol. 13, no. 3, pp. 319-340"
_VOL = re.compile(r"\bvol\.?\s*(\d+)", re.IGNORECASE)
_NO = re.compile(r"\b(?:no|issue)\.?\s*(\d+[A-Za-z]?)", re.IGNORECASE)
_PP = re.compile(rf"\bpp?\.\s*([A-Za-z]?\d+)(?:\s*[{_DASH}]\s*([A-Za-z]?\d+))?")
_EDITION = re.compile(r"\(?\b(\d+)(?:st|nd|rd|th)\s+ed(?:ition|\.)?\)?|\b(?:edisi|ed\.)\s*(?:ke-)?(\d+)", re.IGNORECASE)
_INITIALS_FIRST = re.compile(r"^((?:[A-Z]\.\s*-?\s*){1,4})\s*([A-ZÀ-Þ][\w'’\-]+(?:\s+[A-ZÀ-Þa-z][\w'’\-]+)*)$")
_PUBLISHER_WORDS = r"Press|Publishers?|Publishing|Books|Sage|SAGE|Wiley|Routledge|Springer|Elsevier|Penerbit[^.;]*"
_BOOK_PUBLISHER = re.compile(rf"(?:^|[.:]\s*)([A-Z][^.:;]{{1,60}}?(?:{_PUBLISHER_WORDS}))\b")
_PLACE_PUBLISHER = re.compile(r"([A-Z][A-Za-z .()]{1,40}):\s*([A-Z][^.;]{1,60})")
# Harvard with single quotes: "(2006) 'Using thematic analysis in psychology', Qualitative Research in ..., 3(2)"
_SINGLE_QUOTED = re.compile(r"\(\s*(?:\d{4}[a-z]?|n\.d\.)\s*\)\.?\s*[‘'](.+?)[’'],\s*(.+)$")
_SOURCE_END = re.compile(r",\s*(?:vol\.?\s*)?\d|\s+\d+\s*\(|,\s*pp?\.|\.\s|;\s*\d|\s*$")


def expand_pages(first: str, last: str | None) -> str:
    """'319', '40' -> '319-340'; 'e123' stays; letters kept."""
    if not last:
        return first
    if first.isdigit() and last.isdigit() and len(last) < len(first):
        last = first[: len(first) - len(last)] + last
    return f"{first}-{last}"


def _clean_author(name: str) -> str:
    m = _INITIALS_FIRST.match(name.strip())
    return m.group(2) if m else name.strip()


def _volume_issue_pages(entry: ReferenceEntry, text: str) -> None:
    for rx in (_VIP_VANC, _VIP_APA):
        m = rx.search(text)
        if m:
            entry.volume, entry.issue = m.group(1), (m.group(2) or None)
            entry.pages = expand_pages(m.group(3), m.group(4))
            return
    vm, nm, pm = _VOL.search(text), _NO.search(text), _PP.search(text)
    if vm:
        entry.volume = vm.group(1)
    if nm and vm:
        entry.issue = nm.group(1)
    if pm:
        entry.pages = expand_pages(pm.group(1), pm.group(2))


def _publisher(entry: ReferenceEntry, text: str) -> None:
    after = text
    if entry.title and entry.title in text:
        after = text[text.index(entry.title) + len(entry.title) :]
    after = re.sub(r"https?://\S+", "", after)
    m = _PLACE_PUBLISHER.search(after)
    if m:
        entry.publisher = m.group(2).strip(" .,")
        return
    m = _BOOK_PUBLISHER.search(after)
    if m:
        entry.publisher = m.group(1).strip(" .,")


def confidence(e: ReferenceEntry) -> float:
    """How completely the entry was read: 0.2 to 1.0."""
    score = 0.2
    score += 0.2 if e.authors else 0
    score += 0.2 if e.year else 0
    score += 0.2 if e.title and len(e.title.split()) >= 2 else 0
    if e.type_guess in ("journal", "conference"):
        score += 0.1 if e.source else 0
        score += 0.1 if (e.volume or e.pages) else 0
    elif e.type_guess in ("book", "chapter", "report", "thesis"):
        score += 0.2 if (e.publisher or e.source) else 0
    else:
        score += 0.2 if (e.source or e.url or e.doi) else 0
    return round(min(score, 1.0), 2)


def parse_reference(raw: str, index: int, par_index: int) -> ReferenceEntry:
    """Parse one reference string into structured fields (rules only)."""
    entry = _basic(raw, index, par_index)
    text = raw.strip()
    entry.authors = [a for a in (_clean_author(n) for n in entry.authors) if a]
    sq = _SINGLE_QUOTED.search(text)
    if sq:
        entry.title = sq.group(1)
        src = sq.group(2)
        cut = _SOURCE_END.search(src)
        entry.source = (src[: cut.start()] if cut else src).strip(" ,.") or None
    _volume_issue_pages(entry, text)
    em = _EDITION.search(text)
    if em:
        entry.edition = em.group(1) or em.group(2)
        if entry.title:
            entry.title = _EDITION.sub("", entry.title).strip(" .,(")
    if entry.type_guess == "other" and entry.volume and (entry.pages or entry.issue):
        entry.type_guess = "journal"  # e.g. Vancouver "2021;57:101994" or Harvard "133, pp. 285-296"
    if entry.type_guess in ("book", "chapter", "report", "thesis", "other"):
        _publisher(entry, text)
        if entry.publisher and entry.type_guess == "other" and not entry.volume:
            entry.type_guess = "book"
        if entry.publisher and entry.type_guess == "book" and entry.source and entry.publisher in entry.source:
            entry.source = None  # "New York: Free Press" is the publisher, not a source title
    if entry.title:
        entry.title = re.sub(r"\s+", " ", entry.title).strip(" .,'‘’\"“”")
    entry.parse_confidence = confidence(entry)
    entry.parsed_by = "rules"
    return entry


def extract_references(ms: Manuscript) -> None:
    """Fill ms.references from paragraphs of the references section."""
    entries: list[ReferenceEntry] = []
    for p in ms.pars_in("references"):
        if p.part != "body" or not p.text.strip() or p.heading_level is not None:
            continue
        entries.append(parse_reference(p.text, len(entries), p.index))
    ms.references = entries
