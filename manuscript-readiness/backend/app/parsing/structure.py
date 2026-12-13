"""A1 structure detection: Word heading styles first, then heading-text matching (EN and BM).

The heading dictionary lives in config/headings.yaml. AI fallback for low-confidence documents
arrives in Phase 2; until then a low confidence produces a "Check" finding and the user can
relabel sections by hand (section overrides).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.models.manuscript import Manuscript, Section
from app.parsing.text_utils import count_words, normalise

_NUMBERING = re.compile(
    r"^\s*(?:(?:section|bahagian|bab)\s+)?(?:[0-9]+(?:\.[0-9]+)*\.?|[IVXLC]+\.|[A-H]\.)\s+", re.IGNORECASE
)
_LABEL_SEP = r"\s*(?::|\.|-|\u2013|\u2014)\s*"


@dataclass
class _Candidate:
    par: int
    level: int
    kind: str | None
    label: str
    confidence: float
    by: str
    inline: bool = False


class HeadingDictionary:
    """Lookup from normalised heading text to section kind."""

    def __init__(self, cfg: dict[str, Any]) -> None:
        self.exact: dict[str, list[str]] = {}
        for kind, langs in (cfg.get("kinds") or {}).items():
            for variants in (langs or {}).values():
                for v in variants or []:
                    self.exact.setdefault(normalise(v), []).append(kind)
        for text, kinds in (cfg.get("combined") or {}).items():
            self.exact[normalise(text)] = list(kinds)
        self.inline: dict[str, list[str]] = {}
        for kind, langs in (cfg.get("inline_labels") or {}).items():
            self.inline[kind] = [v for vs in (langs or {}).values() for v in (vs or [])]
        self.expected = cfg.get("expected_by_article_type") or {}
        self.declaration_kinds = set(cfg.get("declaration_kinds") or [])

    def match(self, heading: str) -> tuple[list[str], bool]:
        """Return (kinds, exact). Prefix matches are returned with exact=False."""
        norm = normalise(_NUMBERING.sub("", heading))
        if not norm:
            return [], False
        if norm in self.exact:
            return self.exact[norm], True
        best: tuple[int, list[str]] | None = None
        for variant, kinds in self.exact.items():
            if norm.startswith(variant + " ") and (best is None or len(variant) > best[0]):
                best = (len(variant), kinds)
        return (best[1], False) if best else ([], False)

    def inline_label(self, text: str) -> tuple[str, int] | None:
        """If a paragraph starts with an inline label like 'Keywords:', return (kind, label_end)."""
        for kind, labels in self.inline.items():
            for label in sorted(labels, key=len, reverse=True):
                m = re.match(rf"\s*{re.escape(label)}{_LABEL_SEP}", text, re.IGNORECASE)
                if m:
                    return kind, m.end()
        return None


def _looks_like_heading(text: str, bold: bool) -> bool:
    words = text.split()
    if not words or len(words) > 12:
        return False
    numbered = bool(_NUMBERING.match(text))
    return (bold or text.isupper() or numbered) and not text.rstrip().endswith((".", ",", ";"))


def relabel_kinds(config: Any) -> list[str]:
    """Section kinds a user may assign to a heading by hand (every dictionary kind, plus 'other' and 'none')."""
    return [*(config["headings"].get("kinds") or {}).keys(), "other", "none"]


def detect_structure(ms: Manuscript, cfg: dict[str, Any], overrides: list[dict[str, Any]] | None = None) -> None:
    """Fill ms.sections, ms.title, ms.keywords, ms.highlights and ms.structure_confidence."""
    hd = HeadingDictionary(cfg)
    body = [p for p in ms.paragraphs if p.part in ("body", "table")]
    body_end = (max(p.index for p in body) + 1) if body else 0
    # A user's correction wins over an AI label (A1 fallback) for the same paragraph.
    ordered = sorted((o for o in overrides or [] if "par_index" in o), key=lambda o: o.get("by", "user") == "user")
    forced = {int(o["par_index"]): (o["kind"], o.get("by", "user")) for o in ordered}

    cands: list[_Candidate] = []
    title_par: int | None = None
    for p in ms.paragraphs[:body_end]:
        if p.part != "body" or not p.text.strip():
            continue
        text = p.text.strip()
        if p.index in forced:
            kind, by = forced[p.index]
            if kind != "none":
                cands.append(_Candidate(p.index, 1, kind, text, 1.0 if by == "user" else 0.75, by))
            continue
        if p.heading_level == 0:
            title_par = title_par if title_par is not None else p.index
            continue
        kinds, exact = hd.match(text) if len(text.split()) <= 14 else ([], False)
        if p.heading_level is not None:
            if kinds and not exact and p.heading_level > 1:
                kinds = []
            cands.append(
                _Candidate(
                    p.index, p.heading_level, "+".join(kinds) if kinds else None, text, 1.0 if kinds else 0.9, "style"
                )
            )
            continue
        inline = hd.inline_label(text)
        if inline and len(text.split()) > len(text[: inline[1]].split()):
            cands.append(_Candidate(p.index, 1, inline[0], text[: inline[1]].strip(), 0.9, "inline", True))
            continue
        if kinds and exact and len(text.split()) <= 8 and not text.endswith("."):
            cands.append(_Candidate(p.index, 1, "+".join(kinds), text, 0.85, "dictionary"))
        elif kinds and _looks_like_heading(text, p.bold_all):
            cands.append(_Candidate(p.index, 1, "+".join(kinds), text, 0.7, "dictionary"))
        elif _looks_like_heading(text, p.bold_all) and _NUMBERING.match(text):
            level = 1 if re.match(r"^\s*\d+\.?\s", text) else 2
            cands.append(_Candidate(p.index, level, None, text, 0.6, "dictionary"))

    if title_par is None:
        first_cand = cands[0].par if cands else body_end
        for p in ms.paragraphs[:first_cand]:
            if p.part == "body" and p.text.strip():
                if count_words(p.text) <= 30:
                    title_par = p.index
                break
    ms.title = ms.paragraphs[title_par].text.strip() if title_par is not None else ""

    known_levels = [c.level for c in cands if c.kind]
    top = min(known_levels) if known_levels else 1
    boundaries = [c for c in cands if c.kind or c.level <= top or c.inline]

    sections: list[Section] = []
    if title_par is not None:
        sections.append(
            Section(
                kind="title",
                label=ms.title,
                heading_par=None,
                start_par=title_par,
                end_par=title_par + 1,
                confidence=1.0 if ms.paragraphs[title_par].heading_level == 0 else 0.6,
                detected_by="style" if ms.paragraphs[title_par].heading_level == 0 else "position",
            )
        )
        first = boundaries[0].par if boundaries else body_end
        if first > title_par + 1:
            sections.append(
                Section(
                    kind="front_matter",
                    label="",
                    heading_par=None,
                    start_par=title_par + 1,
                    end_par=first,
                    confidence=0.8,
                    detected_by="position",
                )
            )

    for i, c in enumerate(boundaries):
        nxt = boundaries[i + 1].par if i + 1 < len(boundaries) else body_end
        if c.inline:
            start, heading = c.par, None
            if c.kind == "keywords":
                nxt = c.par + 1
        else:
            start, heading = c.par + 1, c.par
        kinds = (c.kind or "other").split("+")
        for k in kinds:
            sections.append(
                Section(
                    kind=k,
                    label=c.label,
                    heading_par=heading,
                    start_par=start,
                    end_par=nxt,
                    level=c.level,
                    confidence=c.confidence,
                    detected_by=c.by,
                )
            )  # type: ignore[arg-type]

    ms.sections = sections
    _extract_lists(ms, hd)
    ms.structure_confidence = _confidence(ms, boundaries)


def _strip_label(text: str, hd: HeadingDictionary, kind: str) -> str:
    for label in sorted(hd.inline.get(kind, []), key=len, reverse=True):
        m = re.match(rf"\s*{re.escape(label)}{_LABEL_SEP}", text, re.IGNORECASE)
        if m:
            return text[m.end() :]
    return text


def _extract_lists(ms: Manuscript, hd: HeadingDictionary) -> None:
    kw_text = " ".join(_strip_label(p.text, hd, "keywords") for p in ms.pars_in("keywords"))
    if kw_text.strip():
        sep = ";" if ";" in kw_text else ","
        ms.keywords = [k.strip(" .") for k in kw_text.split(sep) if k.strip(" .")]
    ms.highlights = [p.text.strip().lstrip("•-* ").strip() for p in ms.pars_in("highlights") if p.text.strip()]


def _confidence(ms: Manuscript, boundaries: list[_Candidate]) -> float:
    if not boundaries:
        return 0.0
    known = [c for c in boundaries if c.kind]
    score = sum(c.confidence for c in known) / len(known) if known else 0.3
    if not ms.has_kind("references"):
        score *= 0.5
    if not ms.has_kind("abstract"):
        score *= 0.8
    main = {s.kind for s in ms.sections} - {"title", "front_matter", "other", "keywords", "abstract"}
    if len(main) < 3:
        score *= 0.6
    return round(score, 2)


def compute_word_counts(ms: Manuscript, declaration_kinds: set[str]) -> None:
    """Word counts by part. 'body' is the main text including headings."""
    bucket: dict[int, str] = {}
    priority = {
        "title": "title",
        "front_matter": "front_matter",
        "abstract": "abstract",
        "keywords": "keywords",
        "highlights": "highlights",
        "references": "references",
        "appendix": "appendices",
    }
    for s in ms.sections:
        name = priority.get(s.kind) or ("declarations" if s.kind in declaration_kinds else None)
        if not name:
            continue
        for i in range(s.start_par, s.end_par):
            bucket.setdefault(i, name)
        if s.heading_par is not None:
            bucket.setdefault(s.heading_par, name)
    caption_pars = {ft.caption_par for ft in ms.figures_tables}
    counts: dict[str, int] = {
        k: 0
        for k in (
            "body",
            "abstract",
            "references",
            "tables",
            "captions",
            "footnotes",
            "appendices",
            "declarations",
            "title",
            "front_matter",
            "keywords",
            "highlights",
            "textbox",
        )
    }
    for p in ms.paragraphs:
        n = count_words(p.text)
        if p.part == "table":
            key = "tables"
        elif p.part in ("footnote", "endnote"):
            key = "footnotes"
        elif p.part == "textbox":
            key = "textbox"
        elif p.index in caption_pars:
            key = "captions"
        else:
            key = bucket.get(p.index, "body")
        counts[key] += n
    counts["total_all"] = sum(v for k, v in counts.items())
    ms.word_counts = counts
