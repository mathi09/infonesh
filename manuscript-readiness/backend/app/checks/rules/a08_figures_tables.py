"""A8 Figures and tables: numbering, citation in text, order, captions."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.checks.base import CheckModule, make_issue, parse_note_issues
from app.models.issue import Issue
from app.models.manuscript import FigTab, Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

MENTION = re.compile(r"\b(Figures?|Figs?\.|Tables?|Rajah|Jadual)\s+(\d+(?:\s*(?:,|and|&|dan|to|hingga|[-–])\s*\d+)*)")
KIND = {
    "figure": "figure",
    "figures": "figure",
    "fig.": "figure",
    "figs.": "figure",
    "rajah": "figure",
    "table": "table",
    "tables": "table",
    "jadual": "table",
}


@dataclass
class Mention:
    kind: str
    number: int
    par: int
    start: int
    end: int


def _numbers(spec: str) -> list[int]:
    out: set[int] = set()
    for a, b in re.findall(r"(\d+)\s*(?:to|hingga|-|\u2013)\s*(\d+)", spec):
        if 0 < int(b) - int(a) < 50:
            out.update(range(int(a), int(b) + 1))
    out.update(int(x) for x in re.findall(r"\d+", spec))
    return sorted(out)


def find_mentions(ms: Manuscript) -> list[Mention]:
    """In-text mentions of figures and tables, excluding captions and the reference list."""
    captions = {ft.caption_par for ft in ms.figures_tables}
    skip = ms.excluded_pars(("references",)) | captions
    out: list[Mention] = []
    for p in ms.paragraphs:
        if p.index in skip or not p.text:
            continue
        for m in MENTION.finditer(p.text):
            kind = KIND[m.group(1).lower()]
            for n in _numbers(m.group(2)):
                out.append(Mention(kind, n, p.index, m.start(), m.end()))
    return out


def _position(ft: FigTab) -> int:
    return min(ft.caption_par, ft.object_par) if ft.object_par is not None else ft.caption_par


class FiguresTablesCheck(CheckModule):
    """Sequential numbering, each item cited, cited before it appears, captions present."""

    code = "A08"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        mentions = find_mentions(ms)
        issues: list[Issue] = []
        for kind in ("figure", "table"):
            items = [ft for ft in ms.figures_tables if ft.kind == kind]
            seen: set[int] = set()
            for i, ft in enumerate(items, start=1):
                if ft.number in seen:
                    issues.append(
                        make_issue(
                            self.code,
                            "A08.numbering_duplicate",
                            ms,
                            settings,
                            par_index=ft.caption_par,
                            params={"label": ft.label},
                        )
                    )
                elif ft.number != i:
                    issues.append(
                        make_issue(
                            self.code,
                            "A08.numbering_gap",
                            ms,
                            settings,
                            par_index=ft.caption_par,
                            params={"label": ft.label, "expected": i, "kind": kind},
                        )
                    )
                    seen.add(ft.number or -1)
                    break
                seen.add(ft.number or -1)
            for ft in items:
                ms_for = [m for m in mentions if m.kind == kind and m.number == ft.number]
                if not ms_for:
                    issues.append(
                        make_issue(
                            self.code, "A08.not_cited", ms, settings, par_index=ft.caption_par, params={"label": ft.label}
                        )
                    )
                elif min(m.par for m in ms_for) > _position(ft):
                    first = min(ms_for, key=lambda m: m.par)
                    issues.append(
                        make_issue(
                            self.code,
                            "A08.cited_after",
                            ms,
                            settings,
                            par_index=first.par,
                            start=first.start,
                            end=first.end,
                            params={"label": ft.label},
                        )
                    )
            numbers = {ft.number for ft in items}
            reported: set[int] = set()
            for m in mentions:
                if m.kind == kind and m.number not in numbers and m.number not in reported:
                    reported.add(m.number)
                    issues.append(
                        make_issue(
                            self.code,
                            "A08.cited_missing",
                            ms,
                            settings,
                            par_index=m.par,
                            start=m.start,
                            end=m.end,
                            params={"kind": kind, "number": m.number},
                        )
                    )

        table_caps = [ft for ft in ms.figures_tables if ft.kind == "table"]
        excluded = ms.excluded_pars(("references", "title", "front_matter"))
        for tb in ms.tables:
            if tb.first_par in excluded:
                continue
            near = any(tb.first_par - 3 <= ft.caption_par <= tb.last_par + 3 for ft in table_caps)
            if not near:
                issues.append(
                    make_issue(
                        self.code, "A08.caption_missing", ms, settings, par_index=tb.first_par, params={"kind": "table"}
                    )
                )
        fig_caps = [ft for ft in ms.figures_tables if ft.kind == "figure"]
        for p in ms.paragraphs:
            if (
                p.has_image
                and p.part == "body"
                and p.index not in excluded
                and not any(abs(ft.caption_par - p.index) <= 3 for ft in fig_caps)
            ):
                issues.append(
                    make_issue(self.code, "A08.caption_missing", ms, settings, par_index=p.index, params={"kind": "figure"})
                )
        return issues + parse_note_issues(self.code, ms, settings)
