"""A5 Citation and reference cross-check (author-date and numeric styles)."""

from __future__ import annotations

from collections import defaultdict

from rapidfuzz import fuzz

from app.checks.base import CheckModule, make_issue, parse_note_issues
from app.models.issue import Certainty, Issue
from app.models.manuscript import Citation, Manuscript, ReferenceEntry
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import normalise


def surname_match(cited: str, listed: str) -> bool:
    """Cited surname matches a listed one: equal, same last token, or a contiguous token run.

    Handles Malay patronymic names ('Abdul Rahman') and particles ('van der Heijden').
    """
    a, b = normalise(cited).split(), normalise(listed).split()
    if not a or not b:
        return False
    if a == b or a[-1] == b[-1]:
        return True
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    return any(long_[i : i + len(short)] == short for i in range(len(long_) - len(short) + 1))


def _first(r: ReferenceEntry) -> str:
    return r.authors[0] if r.authors else ""


class CitationCrossCheck(CheckModule):
    """Every citation has a reference, every reference is cited; years, names, et al., duplicates."""

    code = "A05"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        notes = parse_note_issues(self.code, ms, settings)
        if not ms.references:
            return notes
        issues: list[Issue] = notes
        if not ms.citations:
            issues.append(make_issue(self.code, "A05.no_citations_detected", ms, settings, certainty=Certainty.CHECK))
        elif ms.citation_style_detected == "numeric":
            issues += self._numeric(ms, settings)
        else:
            issues += self._author_date(ms, profile, settings)
        issues += self._duplicates(ms, settings)
        return issues

    # ---- author-date -----------------------------------------------------
    def _author_date(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        threshold = float(settings.config.get_path("thresholds:fuzzy.author_spelling_threshold", 80))
        apa = bool(profile and profile.reference_style and "apa" in profile.reference_style.lower())
        et_al_min = int(settings.config.get_path("thresholds:citations.et_al_threshold_apa", 3))
        issues: list[Issue] = []
        cited: set[int] = set()
        groups: dict[tuple[str, str, str], list[Citation]] = defaultdict(list)
        for c in ms.citations:
            groups[(normalise(c.authors[0]), c.year or "", c.year_suffix)].append(c)

        for (_, year, suffix), cs in groups.items():
            c = cs[0]
            same_author = [r for r in ms.references if r.authors and surname_match(c.authors[0], _first(r))]
            exact = [
                r
                for r in same_author
                if (r.year or "") == year
                and (
                    r.year_suffix == suffix or (not suffix and len([x for x in same_author if (x.year or "") == year]) == 1)
                )
            ]
            base = {"citation": c.raw, "occurrences": len(cs)}
            if exact:
                cited.update(r.index for r in exact)
                issues += self._name_checks(ms, settings, cs, exact[0], threshold, apa, et_al_min)
                continue
            if same_author:
                cited.update(r.index for r in same_author)
                issues.append(
                    make_issue(
                        self.code,
                        "A05.year_mismatch",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params={**base, "listed_years": sorted({(r.year or "n.d.") + r.year_suffix for r in same_author})},
                    )
                )
                continue
            fuzzy = [
                r
                for r in ms.references
                if r.authors
                and (r.year or "") == year
                and fuzz.ratio(normalise(c.authors[0]), normalise(_first(r))) >= threshold
            ]
            if fuzzy:
                cited.update(r.index for r in fuzzy)
                issues.append(
                    make_issue(
                        self.code,
                        "A05.author_spelling_mismatch",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params={**base, "cited": c.authors[0], "listed": _first(fuzzy[0])},
                    )
                )
                continue
            issues.append(
                make_issue(
                    self.code,
                    "A05.citation_without_reference",
                    ms,
                    settings,
                    par_index=c.par_index,
                    start=c.start,
                    end=c.end,
                    params=base,
                )
            )

        for r in ms.references:
            if r.index not in cited:
                issues.append(
                    make_issue(
                        self.code,
                        "A05.reference_not_cited",
                        ms,
                        settings,
                        par_index=r.par_index,
                        params={"reference": r.raw[:120]},
                    )
                )
        return issues

    def _name_checks(
        self,
        ms: Manuscript,
        settings: CheckSettings,
        cs: list[Citation],
        r: ReferenceEntry,
        threshold: float,
        apa: bool,
        et_al_min: int,
    ) -> list[Issue]:
        out: list[Issue] = []
        for c in cs:
            params = {"citation": c.raw, "listed_authors": len(r.authors)}
            if c.et_al and r.author_count_known and len(r.authors) <= 2:
                out.append(
                    make_issue(
                        self.code,
                        "A05.et_al_misuse",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params=params,
                    )
                )
                break
            if not c.et_al and len(c.authors) == 1 and r.author_count_known and len(r.authors) == 2:
                out.append(
                    make_issue(
                        self.code,
                        "A05.second_author_missing",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params={**params, "second": r.authors[1]},
                    )
                )
                break
            if apa and not c.et_al and len(c.authors) >= et_al_min:
                out.append(
                    make_issue(
                        self.code,
                        "A05.et_al_required",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params=params,
                    )
                )
                break
            if len(c.authors) >= 2 and len(r.authors) >= 2 and not surname_match(c.authors[1], r.authors[1]):
                out.append(
                    make_issue(
                        self.code,
                        "A05.author_spelling_mismatch",
                        ms,
                        settings,
                        par_index=c.par_index,
                        start=c.start,
                        end=c.end,
                        params={"citation": c.raw, "occurrences": 1, "cited": c.authors[1], "listed": r.authors[1]},
                    )
                )
                break
        return out

    # ---- numeric -----------------------------------------------------------
    def _numeric(self, ms: Manuscript, settings: CheckSettings) -> list[Issue]:
        issues: list[Issue] = []
        numbers = {(r.number if r.number is not None else r.index + 1): r for r in ms.references}
        cited: set[int] = set()
        reported: set[int] = set()
        for c in ms.citations:
            for n in c.numbers:
                if n in numbers:
                    cited.add(n)
                elif n not in reported:
                    reported.add(n)
                    issues.append(
                        make_issue(
                            self.code,
                            "A05.citation_without_reference",
                            ms,
                            settings,
                            par_index=c.par_index,
                            start=c.start,
                            end=c.end,
                            params={"citation": c.raw, "occurrences": 1, "number": n},
                        )
                    )
        for n, r in numbers.items():
            if n not in cited:
                issues.append(
                    make_issue(
                        self.code,
                        "A05.reference_not_cited",
                        ms,
                        settings,
                        par_index=r.par_index,
                        params={"reference": r.raw[:120]},
                    )
                )
        return issues

    # ---- duplicates ----------------------------------------------------------
    def _duplicates(self, ms: Manuscript, settings: CheckSettings) -> list[Issue]:
        issues: list[Issue] = []
        refs = ms.references
        flagged: set[int] = set()
        for i, a in enumerate(refs):
            for b in refs[i + 1 :]:
                if b.index in flagged:
                    continue
                same_doi = a.doi and b.doi and a.doi.lower() == b.doi.lower()
                body_a = normalise(a.raw.split("http")[0]) if a.number is None else normalise(a.raw[3:])
                body_b = normalise(b.raw.split("http")[0]) if b.number is None else normalise(b.raw[3:])
                if same_doi or fuzz.ratio(body_a, body_b) >= 95:
                    flagged.add(b.index)
                    issues.append(
                        make_issue(
                            self.code,
                            "A05.duplicate_reference",
                            ms,
                            settings,
                            par_index=b.par_index,
                            params={"reference": b.raw[:120]},
                        )
                    )
        by_key: dict[tuple[str, str], list[ReferenceEntry]] = defaultdict(list)
        for r in refs:
            if r.authors and r.year:
                by_key[(" ".join(normalise(x) for x in r.authors), r.year)].append(r)
        for group in by_key.values():
            if len(group) > 1 and any(not r.year_suffix for r in group) and not any(r.index in flagged for r in group):
                issues.append(
                    make_issue(
                        self.code,
                        "A05.ambiguous_year_suffix",
                        ms,
                        settings,
                        par_index=group[1].par_index,
                        params={"author": group[0].authors[0], "year": group[0].year},
                    )
                )
        return issues
