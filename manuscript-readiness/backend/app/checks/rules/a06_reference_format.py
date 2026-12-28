"""A6 Reference list consistency with the profile's style."""

from __future__ import annotations

import re
from collections import Counter
from itertools import pairwise

from app.checks.base import CheckModule, make_issue, parse_note_issues, requirement_certainty
from app.models.issue import Certainty, Issue
from app.models.manuscript import Manuscript, ReferenceEntry
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import normalise


def _sort_key(r: ReferenceEntry) -> tuple[str, ...]:
    """Alphabetical order: first author, then the following authors, then year (APA 7 and Harvard)."""
    names = [normalise(a) for a in r.authors] if r.authors else [normalise(r.raw)]
    return (*names, (r.year or "") + r.year_suffix)


def _minority(counter: Counter[str]) -> str:
    return min(counter, key=lambda k: (counter[k], k))


def _dois_found_by_verification(settings: CheckSettings) -> set[int]:
    """References without a DOI for which Crossref or OpenAlex found one (B2.doi_missing covers them)."""
    v = settings.reference_verification
    if v is None or not v.available:
        return set()
    return {c.ref_index for c in v.checks if c.match is not None and c.match.doi}


class ReferenceFormatCheck(CheckModule):
    """Ordering, citation type, DOI format, missing DOIs and mixed formatting."""

    code = "A06"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        refs = ms.references
        if not refs:
            return []
        issues: list[Issue] = []
        style = (profile.reference_style or "").lower() if profile else ""
        # A list written out from a .bib file (LaTeX): its layout is set by the bibliography style file, not by the
        # author, so only problems in the author's own data are reported (missing DOI or year, "and others").
        generated = any(r.parsed_by == "bibtex" for r in refs)
        numeric = ms.citation_style_detected == "numeric" or sum(r.number is not None for r in refs) > len(refs) / 2

        if profile and profile.citation_type and ms.citation_style_detected != "unknown":
            expected = "author_date" if profile.citation_type == "author-date" else "numeric"
            if expected != ms.citation_style_detected:
                issues.append(
                    make_issue(
                        self.code,
                        "A06.citation_type_mismatch",
                        ms,
                        settings,
                        profile=profile,
                        profile_field="citation_type",
                        certainty=requirement_certainty(profile, "citation_type"),
                        params={
                            "expected": profile.citation_type,
                            "found": ms.citation_style_detected,
                            "style": profile.reference_style or "",
                        },
                    )
                )

        if generated:
            pass
        elif numeric:
            issues += self._numeric_order(ms, settings, style)
        else:
            for prev, cur in pairwise(refs):
                if _sort_key(cur) < _sort_key(prev):
                    issues.append(
                        make_issue(
                            self.code,
                            "A06.order_alphabetical",
                            ms,
                            settings,
                            par_index=cur.par_index,
                            params={"previous": prev.authors[0] if prev.authors else prev.raw[:40]},
                        )
                    )

        with_doi = [r for r in refs if r.doi]
        formats = Counter(r.doi_format or "bare" for r in with_doi)
        if len(formats) > 1 and not generated:
            minor = _minority(formats)
            first = next(r for r in with_doi if (r.doi_format or "bare") == minor)
            issues.append(
                make_issue(
                    self.code,
                    "A06.doi_format_mixed",
                    ms,
                    settings,
                    par_index=first.par_index,
                    params={"formats": sorted(formats)},
                )
            )
        if "apa" in style and not generated:
            wrong = [r for r in with_doi if r.doi_format != "https_doi_org"]
            if wrong:
                issues.append(
                    make_issue(
                        self.code,
                        "A06.doi_format_style",
                        ms,
                        settings,
                        par_index=wrong[0].par_index,
                        profile=profile,
                        profile_field="reference_style",
                        params={"count": len(wrong), "style": profile.reference_style if profile else ""},
                    )
                )
        found_doi = _dois_found_by_verification(settings)
        for r in refs:
            if r.type_guess == "journal" and not r.doi and r.index not in found_doi:  # B2 reports those, with the DOI
                issues.append(
                    make_issue(
                        self.code,
                        "A06.doi_missing",
                        ms,
                        settings,
                        par_index=r.par_index,
                        certainty=Certainty.CHECK,
                        params={"reference": r.raw[:120]},
                    )
                )

        if not numeric:
            yf = Counter(r.year_format for r in refs if r.year_format)
            if len(yf) > 1 and not generated:
                minor = _minority(yf)
                first = next(r for r in refs if r.year_format == minor)
                issues.append(
                    make_issue(
                        self.code,
                        "A06.year_format_mixed",
                        ms,
                        settings,
                        par_index=first.par_index,
                        params={"formats": sorted(yf)},
                    )
                )
            amp = Counter()
            for r in refs:
                seg = r.raw.split("(")[0]
                if len(r.authors) >= 2:
                    if " & " in seg:
                        amp["&"] += 1
                    elif re.search(r",?\s+and\s+", seg):
                        amp["and"] += 1
            if len(amp) > 1 and not generated:
                minor = _minority(amp)
                first = next(r for r in refs if len(r.authors) >= 2 and ((" & " in r.raw.split("(")[0]) == (minor == "&")))
                issues.append(make_issue(self.code, "A06.ampersand_mixed", ms, settings, par_index=first.par_index))
            for r in refs:
                if r.year is None and not re.search(r"n\.d\.|t\.t\.|in press", r.raw, re.IGNORECASE):
                    issues.append(make_issue(self.code, "A06.missing_year", ms, settings, par_index=r.par_index))
            if "apa" in style:
                for r in refs:
                    if r.et_al_in_list:
                        issues.append(make_issue(self.code, "A06.et_al_in_list", ms, settings, par_index=r.par_index))
        return issues + parse_note_issues(self.code, ms, settings)

    def _numeric_order(self, ms: Manuscript, settings: CheckSettings, style: str) -> list[Issue]:
        issues: list[Issue] = []
        refs = ms.references
        for pos, r in enumerate(refs, start=1):
            if r.number is not None and r.number != pos:
                issues.append(
                    make_issue(
                        self.code,
                        "A06.order_numeric",
                        ms,
                        settings,
                        par_index=r.par_index,
                        params={"expected": pos, "found": r.number},
                    )
                )
                break
        order_styles = settings.config.get_path("thresholds:references.citation_order_styles", []) or []
        known = any(s in style for s in order_styles)
        seen: list[int] = []
        for c in ms.citations:
            for n in c.numbers:
                if n not in seen:
                    seen.append(n)
        # In citation-order styles the first mentions must run 1, 2, 3 ... (uncited numbers are A05's job).
        for n, expected in zip(seen, sorted(seen), strict=True):
            if n != expected:
                cite = next(c for c in ms.citations if n in c.numbers)
                issues.append(
                    make_issue(
                        self.code,
                        "A06.order_citation_sequence",
                        ms,
                        settings,
                        par_index=cite.par_index,
                        start=cite.start,
                        end=cite.end,
                        certainty=Certainty.CONFIRMED if known else Certainty.CHECK,
                        params={"number": n, "expected": expected},
                    )
                )
                break
        return issues
