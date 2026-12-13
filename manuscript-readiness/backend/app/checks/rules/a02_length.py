"""A2 Length checks against the journal profile."""

from __future__ import annotations

import re

from app.checks.base import CheckModule, make_issue, requirement_certainty
from app.models.issue import Certainty, Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile, WordLimit
from app.models.settings import CheckSettings
from app.parsing.text_utils import count_words

OPTIONAL_PARTS = ("references", "tables", "abstract", "appendices", "captions", "footnotes", "declarations")


def total_word_range(ms: Manuscript, wl: WordLimit) -> tuple[int, int, dict[str, str]]:
    """(lowest, highest) possible total under the profile's counting rule.

    Parts whose flag is unknown (None) are excluded from the lowest and included in the highest
    total, so an unknown rule never becomes a firm 'Fail'.
    """
    lo = hi = ms.word_counts.get("body", 0)
    rule: dict[str, str] = {"body": "counted"}
    for part in OPTIONAL_PARTS:
        flag = getattr(wl, f"counts_{part}")
        n = ms.word_counts.get(part, 0)
        if flag is True:
            lo += n
            hi += n
            rule[part] = "counted"
        elif flag is None:
            hi += n
            rule[part] = "unknown"
        else:
            rule[part] = "excluded"
    return lo, hi, rule


class LengthCheck(CheckModule):
    """Total words, abstract, title, keywords, highlights and graphical abstract."""

    code = "A02"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if profile is None:
            return []
        ms, issues = manuscript, []
        wl = profile.word_limit
        lo, hi, _ = total_word_range(ms, wl)
        cert = requirement_certainty(profile, "word_limit")
        if wl.max is not None and hi > wl.max:
            firm = lo > wl.max and cert == Certainty.CONFIRMED
            issues.append(
                make_issue(
                    self.code,
                    "A02.total_over_max",
                    ms,
                    settings,
                    profile=profile,
                    profile_field="word_limit.max",
                    certainty=Certainty.CONFIRMED if firm else Certainty.CHECK,
                    params={
                        "limit": wl.max,
                        "count_low": lo,
                        "count_high": hi,
                        "over": max(lo - wl.max, 0),
                        "over_high": hi - wl.max,
                    },
                )
            )
        if wl.min is not None and lo < wl.min:
            firm = hi < wl.min and cert == Certainty.CONFIRMED
            issues.append(
                make_issue(
                    self.code,
                    "A02.total_under_min",
                    ms,
                    settings,
                    profile=profile,
                    profile_field="word_limit.min",
                    certainty=Certainty.CONFIRMED if firm else Certainty.CHECK,
                    params={"limit": wl.min, "count_low": lo, "count_high": hi},
                )
            )

        labels = (settings.config["headings"].get("inline_labels") or {}).get("abstract") or {}
        flat = [v for vs in labels.values() for v in (vs or [])]
        abs_pars = [
            p
            for s in ms.sections_of_kind("abstract")
            for p in ms.paragraphs[s.start_par : s.end_par]
            if p.index != s.heading_par
        ]
        if profile.abstract.max_words is not None and abs_pars:
            n = sum(count_words(_strip_label(p.text, flat)) for p in abs_pars)
            if n > profile.abstract.max_words:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.abstract_over_max",
                        ms,
                        settings,
                        par_index=abs_pars[0].index,
                        profile=profile,
                        profile_field="abstract.max_words",
                        certainty=requirement_certainty(profile, "abstract.max_words"),
                        params={"limit": profile.abstract.max_words, "count": n, "over": n - profile.abstract.max_words},
                    )
                )

        title_par = next((s.start_par for s in ms.sections_of_kind("title")), None)
        if ms.title:
            tw, tc = count_words(ms.title), len(ms.title)
            if profile.title.max_words is not None and tw > profile.title.max_words:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.title_words_over",
                        ms,
                        settings,
                        par_index=title_par,
                        profile=profile,
                        profile_field="title.max_words",
                        certainty=requirement_certainty(profile, "title.max_words"),
                        params={"limit": profile.title.max_words, "count": tw},
                    )
                )
            if profile.title.max_characters is not None and tc > profile.title.max_characters:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.title_chars_over",
                        ms,
                        settings,
                        par_index=title_par,
                        profile=profile,
                        profile_field="title.max_characters",
                        certainty=requirement_certainty(profile, "title.max_characters"),
                        params={"limit": profile.title.max_characters, "count": tc},
                    )
                )

        kw = profile.keywords
        kw_par = next((s.start_par for s in ms.sections_of_kind("keywords")), None)
        kcert = requirement_certainty(profile, "keywords")
        if (kw.min or 0) > 0 and not ms.keywords:
            issues.append(
                make_issue(
                    self.code,
                    "A02.keywords_missing",
                    ms,
                    settings,
                    profile=profile,
                    profile_field="keywords.min",
                    certainty=kcert,
                    params={"min": kw.min},
                    section="keywords",
                )
            )
        elif ms.keywords:
            if kw.min is not None and len(ms.keywords) < kw.min:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.keywords_too_few",
                        ms,
                        settings,
                        par_index=kw_par,
                        profile=profile,
                        profile_field="keywords.min",
                        certainty=kcert,
                        params={"min": kw.min, "count": len(ms.keywords)},
                    )
                )
            if kw.max is not None and len(ms.keywords) > kw.max:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.keywords_too_many",
                        ms,
                        settings,
                        par_index=kw_par,
                        profile=profile,
                        profile_field="keywords.max",
                        certainty=kcert,
                        params={"max": kw.max, "count": len(ms.keywords)},
                    )
                )

        hl = profile.highlights
        hcert = requirement_certainty(profile, "highlights")
        if hl.required:
            if not ms.highlights:
                issues.append(
                    make_issue(
                        self.code,
                        "A02.highlights_missing",
                        ms,
                        settings,
                        profile=profile,
                        profile_field="highlights.required",
                        certainty=Certainty.CHECK,
                        section="highlights",
                    )
                )
            else:
                n = len(ms.highlights)
                if (hl.min_items is not None and n < hl.min_items) or (hl.max_items is not None and n > hl.max_items):
                    issues.append(
                        make_issue(
                            self.code,
                            "A02.highlights_count",
                            ms,
                            settings,
                            profile=profile,
                            profile_field="highlights",
                            certainty=hcert,
                            section="highlights",
                            params={"count": n, "min": hl.min_items, "max": hl.max_items},
                        )
                    )
        if ms.highlights and hl.max_characters_each is not None:
            for p in ms.pars_in("highlights"):
                text = p.text.strip().lstrip("•-* ").strip()
                if text and len(text) > hl.max_characters_each:
                    issues.append(
                        make_issue(
                            self.code,
                            "A02.highlight_too_long",
                            ms,
                            settings,
                            par_index=p.index,
                            profile=profile,
                            profile_field="highlights.max_characters_each",
                            certainty=hcert,
                            params={"limit": hl.max_characters_each, "count": len(text)},
                        )
                    )
        if profile.graphical_abstract_required:
            issues.append(
                make_issue(
                    self.code,
                    "A02.graphical_abstract_reminder",
                    ms,
                    settings,
                    profile=profile,
                    profile_field="graphical_abstract_required",
                    certainty=Certainty.CHECK,
                )
            )
        return issues


def _strip_label(text: str, labels: list[str]) -> str:
    for label in sorted(labels, key=len, reverse=True):
        m = re.match(rf"\s*{re.escape(label)}\s*(?::|\.|-|\u2013|\u2014)\s*", text, re.IGNORECASE)
        if m:
            return text[m.end() :]
    if text.strip().lower() in {lbl.lower() for lbl in labels}:
        return ""
    return text
