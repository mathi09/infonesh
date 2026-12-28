"""A11 Spelling variant (US/UK) and, for Bahasa Melayu manuscripts, English terms not in italics."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from app.checks.base import CheckModule, citation_spans, in_spans, make_issue, requirement_certainty
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

WORD = re.compile(r"[A-Za-z]+")


def build_variants(cfg: dict[str, Any], uk_accepts_ize: bool) -> tuple[dict[str, str], dict[str, str]]:
    """Return (us_to_uk, uk_to_us) maps from spelling_variants.yaml."""
    us_to_uk: dict[str, str] = {}
    if not uk_accepts_ize:
        for stem in cfg.get("ize_stems") or []:
            for suf in cfg.get("ize_suffixes") or []:
                us_to_uk[f"{stem}{suf}"] = f"{stem[:-1]}s{suf}"
    for stem in cfg.get("yze_stems") or []:
        for suf in cfg.get("yze_suffixes") or []:
            us_to_uk[f"{stem}z{suf}"] = f"{stem}s{suf}"
    for us, uk in (cfg.get("pairs") or {}).items():
        us_to_uk[str(us)] = str(uk)
    return us_to_uk, {v: k for k, v in us_to_uk.items()}


class SpellingCheck(CheckModule):
    """US/UK consistency for English; italics for English terms in BM manuscripts."""

    code = "A11"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if manuscript.language == "ms":
            if settings.config.get_path("thresholds:spelling.bm_italic_check_enabled", True):
                return self._bm_italics(manuscript, settings)
            return []
        return self._variants(manuscript, profile, settings)

    def _scan_pars(self, ms: Manuscript) -> list[int]:
        skip = ms.excluded_pars(("references", "front_matter", "keywords")) | ms.heading_pars()
        return [p.index for p in ms.paragraphs if p.part in ("body", "table") and p.index not in skip and p.text]

    def _variants(self, ms: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        pref = profile.spelling if profile else None
        uk_ize = bool(settings.config.get_path("thresholds:spelling.uk_accepts_ize", False))
        us_to_uk, uk_to_us = build_variants(settings.config.get("spelling_variants", {}), uk_ize and pref == "UK")
        cites = citation_spans(ms)
        us_hits: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
        uk_hits: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
        for i in self._scan_pars(ms):
            text = ms.paragraphs[i].text
            for m in WORD.finditer(text):
                w = m.group(0)
                lw = w.lower()
                if lw not in us_to_uk and lw not in uk_to_us:
                    continue
                if w[0].isupper() and not re.search(r"(^|[.!?:]\s+|\n)$", text[: m.start()]):
                    continue  # proper noun such as "World Health Organization"
                if in_spans(m.start(), cites.get(i, [])):
                    continue
                (us_hits if lw in us_to_uk else uk_hits)[lw].append((i, m.start(), m.end()))
        issues: list[Issue] = []
        if pref in ("UK", "US"):
            wrong, mapping = (us_hits, us_to_uk) if pref == "UK" else (uk_hits, uk_to_us)
            for word, hits in wrong.items():
                par, s, e = hits[0]
                issues.append(
                    make_issue(
                        self.code,
                        "A11.variant_against_preference",
                        ms,
                        settings,
                        par_index=par,
                        start=s,
                        end=e,
                        profile=profile,
                        profile_field="spelling",
                        certainty=requirement_certainty(profile, "spelling"),
                        params={"word": word, "suggestion": mapping[word], "preference": pref, "count": len(hits)},
                    )
                )
        elif us_hits and uk_hits:
            us_n = sum(len(v) for v in us_hits.values())
            uk_n = sum(len(v) for v in uk_hits.values())
            minority, mapping = (us_hits, us_to_uk) if us_n <= uk_n else (uk_hits, uk_to_us)
            for word, hits in minority.items():
                par, s, e = hits[0]
                issues.append(
                    make_issue(
                        self.code,
                        "A11.mixed_variants",
                        ms,
                        settings,
                        par_index=par,
                        start=s,
                        end=e,
                        params={
                            "word": word,
                            "other": mapping[word],
                            "count": len(hits),
                            "us_count": us_n,
                            "uk_count": uk_n,
                        },
                    )
                )
        return issues

    def _bm_italics(self, ms: Manuscript, settings: CheckSettings) -> list[Issue]:
        terms = sorted(settings.config.get("bm_english_terms", {}).get("terms") or [], key=len, reverse=True)
        cites = citation_spans(ms)
        hits: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
        for i in self._scan_pars(ms):
            p = ms.paragraphs[i]
            taken: list[tuple[int, int]] = []
            for term in terms:
                for m in re.finditer(rf"(?<![\w-]){re.escape(term)}(?![\w-])", p.text, re.IGNORECASE):
                    if in_spans(m.start(), taken) or in_spans(m.start(), cites.get(i, [])):
                        continue
                    taken.append((m.start(), m.end()))
                    if not p.italic_coverage(m.start(), m.end()):
                        hits[term.lower()].append((i, m.start(), m.end()))
        issues: list[Issue] = []
        for term, locs in hits.items():
            par, s, e = locs[0]
            issues.append(
                make_issue(
                    self.code,
                    "A11.bm_english_not_italic",
                    ms,
                    settings,
                    par_index=par,
                    start=s,
                    end=e,
                    params={"term": term, "count": len(locs)},
                )
            )
        return issues
