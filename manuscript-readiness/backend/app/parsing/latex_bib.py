"""BibTeX and .bbl data for LaTeX manuscripts.

A .bib file is parsed into entries (no BibTeX program runs). Cited entries are written out as a reference list
so that the rest of the pipeline sees what a reader of the compiled paper sees, and each entry's fields are
kept so that reference checks and verification use the author's own data rather than a re-parse of the text.

The written-out list is plain and consistent (APA-like for author-date styles, numbered for numeric styles).
It is not the journal's format: the compiled format comes from the bibliography style file, which is reported
separately (A06.latex_generated_list).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.parsing.latex_text import Inline, match_brace, tidy

_ENTRY = re.compile(r"@\s*([A-Za-z]+)\s*([{(])")
_FIELD = re.compile(r"\s*,?\s*([A-Za-z][\w\-:.+]*)\s*=\s*")
_TOKEN = re.compile(r"[\w\-:.+]+")
_MONTHS = {m: m.capitalize() for m in ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")}
_PARTICLE = re.compile(r"^(?:van|von|der|den|de|del|della|di|da|dos|du|la|le|bin|binti|bt|bte|al|el|ter|ten|zu)$")
_TYPES = {
    "article": "journal", "book": "book", "inbook": "chapter", "incollection": "chapter", "inproceedings": "conference",
    "conference": "conference", "proceedings": "conference", "phdthesis": "thesis", "mastersthesis": "thesis",
    "thesis": "thesis", "techreport": "report", "report": "report", "online": "web", "electronic": "web",
    "webpage": "web", "www": "web", "unpublished": "other", "misc": "other", "manual": "report", "booklet": "book",
}  # fmt: skip
_DOI = re.compile(r"(10\.\d{4,9}/\S+)")


@dataclass
class BibEntry:
    """One .bib entry with raw LaTeX field values (lower-case field names)."""

    key: str
    type: str
    fields: dict[str, str] = field(default_factory=dict)


@dataclass
class Name:
    last: str
    first: str = ""

    def initials(self) -> str:
        out = []
        for part in self.first.replace(".", " ").split():
            pieces = [p for p in part.split("-") if p]
            out.append("-".join(p[0] + "." for p in pieces if p[0].isalpha()))
        return " ".join(o for o in out if o)


def _close(text: str, start: int, close: str) -> int:
    """Index of the delimiter ending an entry body that starts at `start`."""
    depth, i = 0, start
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            if depth == 0 and close == "}":
                return i
            depth -= 1
        elif c == ")" and close == ")" and depth == 0:
            return i
        i += 1
    return len(text)


def _value(s: str, p: int, strings: dict[str, str]) -> tuple[str, int]:
    parts: list[str] = []
    while p < len(s):
        while p < len(s) and s[p].isspace():
            p += 1
        if p >= len(s):
            break
        c = s[p]
        if c == "{":
            end = match_brace(s, p)
            parts.append(s[p + 1 : end])
            p = end + 1
        elif c == '"':
            depth, q = 0, p + 1
            while q < len(s) and not (s[q] == '"' and depth == 0 and s[q - 1] != "\\"):
                depth += {"{": 1, "}": -1}.get(s[q], 0)
                q += 1
            parts.append(s[p + 1 : q])
            p = q + 1
        else:
            m = _TOKEN.match(s, p)
            if not m:
                break
            tok = m.group(0)
            parts.append(strings.get(tok.lower(), tok))
            p = m.end()
        q = p
        while q < len(s) and s[q].isspace():
            q += 1
        if q < len(s) and s[q] == "#":
            p = q + 1
            continue
        break
    return "".join(parts), p


def _fields(body: str, strings: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    p = 0
    while p < len(body):
        m = _FIELD.match(body, p)
        if not m:
            nxt = body.find(",", p + 1)
            if nxt < 0:
                break
            p = nxt
            continue
        value, q = _value(body, m.end(), strings)
        out[m.group(1).lower()] = value
        p = max(q, m.end() + 1)
    return out


def parse_bib(text: str) -> dict[str, BibEntry]:
    """Entries of a .bib file by key. @string macros are applied; @comment and @preamble are skipped."""
    entries: dict[str, BibEntry] = {}
    strings: dict[str, str] = dict(_MONTHS)
    p = 0
    while True:
        m = _ENTRY.search(text, p)
        if not m:
            break
        etype = m.group(1).lower()
        end = _close(text, m.end(), "}" if m.group(2) == "{" else ")")
        body = text[m.end() : end]
        p = end + 1
        if etype in ("comment", "preamble"):
            continue
        if etype == "string":
            strings.update({k: v for k, v in _fields(body, strings).items()})
            continue
        key, _, rest = body.partition(",")
        key = key.strip()
        if key and key not in entries:
            entries[key] = BibEntry(key, etype, _fields(rest, strings))
    return entries


def _split_and(value: str) -> list[str]:
    parts, depth, cur, i = [], 0, [], 0
    while i < len(value):
        c = value[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        if depth == 0 and re.match(r"\s+and\s+", value[i:]) and (i == 0 or value[i].isspace()):
            m = re.match(r"\s+and\s+", value[i:])
            parts.append("".join(cur))
            cur = []
            i += m.end()  # type: ignore[union-attr]
            continue
        cur.append(c)
        i += 1
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def _top_level_split(value: str, sep: str) -> list[str]:
    parts, depth, cur = [], 0, []
    for c in value:
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        if c == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
            continue
        cur.append(c)
    parts.append("".join(cur))
    return [p.strip() for p in parts]


def names(value: str, inline: Inline) -> tuple[list[Name], bool]:
    """Authors or editors: ([Name...], et_al) from 'Last, First and First Last and others'."""
    out: list[Name] = []
    et_al = False
    for raw in _split_and(value):
        if raw.lower() == "others":
            et_al = True
            continue
        if raw.startswith("{") and raw.endswith("}") and match_brace(raw, 0) == len(raw) - 1:
            out.append(Name(inline.plain(raw[1:-1])))  # corporate author: {World Health Organization}
            continue
        pieces = _top_level_split(raw, ",")
        if len(pieces) >= 2:
            last, first = pieces[0], pieces[-1]
        else:
            words = _top_level_split(raw, " ")
            words = [w for w in words if w]
            if len(words) == 1:
                last, first = words[0], ""
            else:
                cut = len(words) - 1
                while cut > 1 and _PARTICLE.match(inline.plain(words[cut - 1]).lower()):
                    cut -= 1
                last, first = " ".join(words[cut:]), " ".join(words[:cut])
        out.append(Name(inline.plain(last), inline.plain(first)))
    return out, et_al


@dataclass
class Rendered:
    """What one cited entry looks like in the text and in the reference list."""

    key: str
    authors: list[Name]
    et_al: bool
    year: str | None
    suffix: str = ""
    number: int | None = None
    text: str = ""
    fields: dict[str, object] = field(default_factory=dict)

    def short(self, amp: str = "&") -> str:
        """In-text author part: 'Smith', 'Smith & Lee', 'Smith et al.' (APA 7)."""
        if not self.authors:
            return ""
        if len(self.authors) == 1 and not self.et_al:
            return self.authors[0].last
        if len(self.authors) == 2 and not self.et_al:
            return f"{self.authors[0].last} {amp} {self.authors[1].last}"
        return f"{self.authors[0].last} et al."

    def year_text(self) -> str:
        return (self.year or "n.d.") + self.suffix


def _year(f: dict[str, str]) -> str | None:
    y = f.get("year") or f.get("date") or ""
    m = re.search(r"(1[5-9]|20)\d{2}", y)
    return m.group(0) if m else None


def _doi(value: str) -> str | None:
    m = _DOI.search(value or "")
    return m.group(1).rstrip(".,;") if m else None


def _author_list(names_: list[Name], et_al: bool) -> str:
    parts = [f"{n.last}, {n.initials()}" if n.initials() else n.last for n in names_]
    if et_al:
        parts.append("et al.")
    if len(parts) == 1:
        return parts[0]
    if et_al:
        return ", ".join(parts)
    return ", ".join(parts[:-1]) + ", & " + parts[-1]


def render_entries(entries: list[BibEntry], numeric: bool, inline: Inline) -> list[Rendered]:
    """Rendered entries in list order; numbers follow the given order when numeric."""
    out: list[Rendered] = []
    for e in entries:
        f = e.fields
        authors, et_al = names(f.get("author") or "", inline)
        editors, _ = names(f.get("editor") or "", inline)
        if not authors and editors:
            authors = editors
        title = inline.plain(f.get("title") or "")
        source = inline.plain(f.get("journal") or f.get("journaltitle") or f.get("booktitle") or "")
        volume = inline.plain(f.get("volume") or "") or None
        issue = inline.plain(f.get("number") or f.get("issue") or "") or None
        pages = inline.plain(f.get("pages") or "").replace("–", "-").replace("—", "-") or None
        if pages:
            pages = re.sub(r"\s*-+\s*", "-", pages)
        publisher = (
            inline.plain(f.get("publisher") or f.get("school") or f.get("institution") or f.get("organization") or "")
            or None
        )
        doi = _doi(f.get("doi") or "") or _doi(f.get("url") or "")
        url = (f.get("url") or "").strip() or None
        r = Rendered(e.key, authors, et_al, _year(f))
        r.fields = {
            "authors": [n.last for n in authors],
            "et_al_in_list": et_al,
            "title": title or None,
            "source": source or None,
            "volume": volume,
            "issue": issue,
            "pages": pages,
            "publisher": publisher,
            "edition": inline.plain(f.get("edition") or "") or None,
            "doi": doi,
            "url": url,
            "type_guess": _TYPES.get(e.type, "other"),
        }
        out.append(r)
    # a, b suffixes for the same first author(s) and year (APA 7 and Harvard)
    if not numeric:
        groups: dict[tuple[str, str], list[Rendered]] = {}
        for r in out:
            groups.setdefault((r.short().lower(), r.year or ""), []).append(r)
        for same in groups.values():
            if len(same) > 1:
                for i, r in enumerate(sorted(same, key=lambda x: str(x.fields["title"] or ""))):
                    r.suffix = "abcdefghijklmnopqrstuvwxyz"[i % 26]
    for i, r in enumerate(out, 1):
        if numeric:
            r.number = i
        r.text = _text(r, numeric)
    return out


def _text(r: Rendered, numeric: bool) -> str:
    f = r.fields
    head = _author_list(r.authors, r.et_al) if r.authors else ""
    if head and not head.endswith("."):
        head += "."  # a group author: "World Health Organization. (2020)." (APA 7)
    year = f"({r.year_text()})."
    title = str(f["title"] or "")
    parts = [f"{head} {year}" if head else f"{title}. {year}"]
    if head and title:
        parts.append(title.rstrip(".") + ".")
    t = f["type_guess"]
    if t == "journal" and f["source"]:
        vip = str(f["source"])
        if f["volume"]:
            vip += f", {f['volume']}"
            if f["issue"]:
                vip += f"({f['issue']})"
        if f["pages"]:
            vip += f", {f['pages']}"
        parts.append(vip + ".")
    elif t in ("chapter", "conference") and f["source"]:
        parts.append(f"In {f['source']}" + (f" (pp. {f['pages']})" if f["pages"] else "") + ".")
        if f["publisher"]:
            parts.append(f"{f['publisher']}.")
    elif f["publisher"]:
        parts.append(f"{f['publisher']}.")
    elif f["source"]:
        parts.append(f"{f['source']}.")
    if f["doi"]:
        parts.append(f"https://doi.org/{f['doi']}")
    elif f["url"]:
        parts.append(str(f["url"]))
    text = tidy(" ".join(parts))
    return f"[{r.number}] {text}" if numeric else text


_BIBITEM = re.compile(r"\\bibitem\s*(?:\[((?:[^\[\]{}]|\{[^{}]*\})*)\])?\s*\{([^}]*)\}")


@dataclass
class BibItem:
    """One \\bibitem of a thebibliography environment or a .bbl file."""

    key: str
    label: str | None
    body: str


def parse_bibitems(text: str) -> list[BibItem]:
    """\\bibitem[label]{key} text ... up to the next \\bibitem or \\end{thebibliography}."""
    end = re.search(r"\\end\s*\{thebibliography\}", text)
    text = text[: end.start()] if end else text
    items: list[BibItem] = []
    matches = list(_BIBITEM.finditer(text))
    for m, nxt in zip(matches, [*matches[1:], None], strict=False):
        body = text[m.end() : nxt.start() if nxt else len(text)]
        body = re.sub(r"\\newblock\b", " ", body)
        items.append(BibItem(m.group(2).strip(), m.group(1), body.strip()))
    return items


_NATBIB_LABEL = re.compile(r"^(?P<short>.*?)\((?P<year>[^)]*)\)(?P<long>.*)$", re.DOTALL)


def natbib_label(label: str | None, inline: Inline) -> tuple[str, str] | None:
    """('Smith et al.', '2020a') from natbib's optional label 'Smith et~al.(2020a)Smith, Lee, and Tan'."""
    if not label:
        return None
    m = _NATBIB_LABEL.match(label)
    if not m:
        return None
    short = inline.plain(m.group("short"))
    year = inline.plain(m.group("year"))
    return (short, year) if short and year else None
