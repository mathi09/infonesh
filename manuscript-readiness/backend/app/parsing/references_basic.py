"""Rule-based reference splitter. Gives authors, year, title, source, DOI and a type guess.

This is deliberately simple; Phase 3 replaces it with a fuller parser (AI fallback, GROBID)
and verifies each entry against Crossref and OpenAlex.
"""

from __future__ import annotations

import re

from app.models.manuscript import Manuscript, ReferenceEntry

_NUMBER = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)[.)])\s+")
# Old Wiley DOIs (SICI form) contain < and >, e.g. 10.1002/(SICI)1097-0266(199708)18:7<509::AID-SMJ882>3.0.CO;2-Z
_DOI = re.compile(r"(https?://(?:dx\.)?doi\.org/|doi:\s*|DOI:\s*)?(10\.\d{4,9}/[^\s\"]+)", re.IGNORECASE)
_URL = re.compile(r"https?://[^\s]+")
_YEAR_APA = re.compile(r"\((\d{4})([a-z]?)(?:,\s*[A-Za-z]+(?:\s+\d{1,2})?)?\)(\.?)")
_YEAR_ND = re.compile(r"\((n\.d\.|t\.t\.)\)(\.?)", re.IGNORECASE)
_YEAR_COMMA = re.compile(r"[,.]\s*(\d{4})([a-z]?)[.,]\s")
_YEAR_ANY = re.compile(r"\b(1[6-9]\d{2}|20\d{2})([a-z]?)\b")
_INITIALS = re.compile(r"^(?:[A-Z]\.?\s*-?\s*){1,4}$")
_TRAILING_INITIALS = re.compile(r"\s+[A-Z]{1,3}$")

_PREPRINT = re.compile(r"arxiv|ssrn|preprint|research square|medrxiv|biorxiv|osf\.io|psyarxiv|techrxiv", re.IGNORECASE)
_THESIS = re.compile(r"\bthesis\b|dissertation|\btesis\b|disertasi", re.IGNORECASE)
_CHAPTER = re.compile(r"\bIn\s+.{0,200}\(Eds?\.\)|\bDalam\s+.{0,200}\((?:Ed|Eds|Peny)\.\)", re.IGNORECASE)
_CONFERENCE = re.compile(r"proceedings|conference|symposium|prosiding|persidangan|workshop", re.IGNORECASE)
_JOURNAL = re.compile(
    r"\b\d+\s*\(\d+[^)]*\)|\bvol\.?\s*\d+|\d+\s*:\s*\d+\s*[-–]\s*\d+|\b\d+,\s*\d+\s*[-–]\s*\d+|"
    r"\b\d+,\s*[eE]?\d+\.?\s*(?:https?:|$)"
)
_REPORT = re.compile(r"\breport\b|working paper|laporan|white paper|policy brief", re.IGNORECASE)
_BOOK = re.compile(r"\b(press|publishers?|publishing|books|penerbit|edition)\b|\b\d+(?:st|nd|rd|th)\s+ed\.", re.IGNORECASE)


def _doi_format(prefix: str | None) -> str:
    if not prefix:
        return "bare"
    p = prefix.lower().replace(" ", "")
    if p.startswith("https://doi.org"):
        return "https_doi_org"
    if "dx.doi.org" in p:
        return "dx_doi_org"
    if p.startswith("http://doi.org"):
        return "http_doi_org"
    return "doi_prefix"


def _surnames(segment: str) -> tuple[list[str], bool]:
    et_al = bool(re.search(r"\bet\s+al\b", segment))
    seg = re.sub(r"\bet\s+al\.?", "", segment)
    seg = seg.replace("…", ",").replace("...", ",")
    seg = re.sub(r"\s*(?:&|\band\b|\bdan\b)\s*", ",", seg)
    tokens = [t.strip(" .") for t in seg.split(",") if t.strip(" .")]
    names: list[str] = []
    for tok in tokens:
        if _INITIALS.match(tok + "." if not tok.endswith(".") else tok) and len(tok.replace(".", "").replace(" ", "")) <= 4:
            continue
        names.append(_TRAILING_INITIALS.sub("", tok).strip())
    return [n for n in names if n], et_al


def parse_reference(raw: str, index: int, par_index: int) -> ReferenceEntry:
    """Parse one reference string."""
    entry = ReferenceEntry(index=index, raw=raw.strip(), par_index=par_index)
    text = raw.strip()
    num = _NUMBER.match(text)
    if num:
        entry.number = int(num.group(1) or num.group(2))
        text = text[num.end() :]
    dm = _DOI.search(text)
    if dm:
        entry.doi = dm.group(2).rstrip(".,;)")
        entry.doi_format = _doi_format(dm.group(1))
    um = [u for u in _URL.findall(text) if "doi.org" not in u.lower()]
    if um:
        entry.url = um[0].rstrip(".,;)")

    authors_seg, rest = "", ""
    ym = _YEAR_APA.search(text) or _YEAR_ND.search(text)
    if ym and ym.start() < 400:
        authors_seg, rest = text[: ym.start()], text[ym.end() :]
        if ym.re is _YEAR_APA:
            entry.year, entry.year_suffix = ym.group(1), ym.group(2)
            entry.year_format = "paren_period" if ym.group(3) else "paren"
        else:
            entry.year_format = "paren_period" if ym.group(2) else "paren"
    else:
        cm = _YEAR_COMMA.search(text)
        if cm and cm.start() < 300 and entry.number is None:
            authors_seg, rest = text[: cm.start()], text[cm.end() :]
            entry.year, entry.year_suffix = cm.group(1), cm.group(2)
            entry.year_format = "comma_period"
        else:
            first_stop = re.search(r"\.\s", text)
            if '"' in text or "“" in text:
                q = re.search(r"[\"“]", text)
                authors_seg = text[: q.start()] if q else ""
            elif first_stop:
                authors_seg = text[: first_stop.start()]
            rest = text[len(authors_seg) :]
            anym = _YEAR_ANY.search(text, len(authors_seg))
            if anym:
                entry.year, entry.year_suffix = anym.group(1), anym.group(2)
                entry.year_format = "inline"
    entry.authors, entry.et_al_in_list = _surnames(authors_seg)
    entry.author_count_known = not entry.et_al_in_list

    rest = rest.strip(" .,")
    qm = re.search(r"[\"“]([^\"”]+)[\"”]", text)
    if qm:
        entry.title = qm.group(1).strip(" ,.")
        entry.source = text[qm.end() :].strip(" ,.").split(",")[0].strip() or None
    elif rest:
        tm = re.search(r"(.+?[.?!])(?:\s+|$)(?=[A-ZÀ-Þ]|In\s|$)", rest)
        title = tm.group(1) if tm else rest
        entry.title = title.strip(" .")
        after = rest[len(title) :].strip(" .")
        if after:
            entry.source = re.split(r",\s*\d|\s+\d+\s*\(|\.\s", after)[0].strip(" ,.") or None
    entry.type_guess = _type_guess(text)
    found = sum(bool(x) for x in (entry.authors, entry.year, entry.title))
    entry.parse_confidence = round(0.3 + 0.2 * found + (0.1 if entry.doi else 0), 2)
    return entry


def _type_guess(text: str) -> str:
    if _PREPRINT.search(text):
        return "preprint"
    if _THESIS.search(text):
        return "thesis"
    if _CHAPTER.search(text):
        return "chapter"
    if _CONFERENCE.search(text):
        return "conference"
    if _JOURNAL.search(text):
        return "journal"
    if _REPORT.search(text):
        return "report"
    if _BOOK.search(text):
        return "book"
    if _URL.search(text):
        return "web"
    return "other"


def extract_references(ms: Manuscript) -> None:
    """Fill ms.references from paragraphs of the references section."""
    entries: list[ReferenceEntry] = []
    for p in ms.pars_in("references"):
        if p.part != "body" or not p.text.strip() or p.heading_level is not None:
            continue
        entries.append(parse_reference(p.text, len(entries), p.index))
    ms.references = entries
