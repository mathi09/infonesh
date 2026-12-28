"""A12 Style check: overused phrasing and heavy em dash use.

This is a style check only. It is not an AI-text detector and produces no probability.
"""

from __future__ import annotations

import re

from app.checks.base import CheckModule, make_issue
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import count_words

EM_DASH = "\u2014"


def _pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase.replace("’", "'")).replace("'", "['’]")
    escaped = escaped.replace(r"\ ", r"\s+")
    return re.compile(rf"(?<![\w]){escaped}(?![\w])", re.IGNORECASE)


class StockPhraseCheck(CheckModule):
    """Counts each listed phrase (English and BM lists are both applied) and em dash density."""

    code = "A12"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms, cfg = manuscript, settings.config
        max_per = int(cfg.get_path("thresholds:style.max_issues_per_phrase", 5))
        phrases: list[tuple[str, str]] = []
        for lang in ("en", "ms"):
            for ph in cfg.get(f"stock_phrases.{lang}", {}).get("phrases") or []:
                phrases.append((lang, str(ph)))
        skip = ms.excluded_pars(("references",)) | ms.heading_pars()
        pars = [p for p in ms.paragraphs if p.part in ("body", "footnote", "endnote") and p.index not in skip and p.text]
        issues: list[Issue] = []
        for lang, phrase in phrases:
            rx = _pattern(phrase)
            locs = [(p.index, m.start(), m.end()) for p in pars for m in rx.finditer(p.text)]
            for par, s, e in locs[:max_per]:
                issues.append(
                    make_issue(
                        self.code,
                        "A12.stock_phrase",
                        ms,
                        settings,
                        par_index=par,
                        start=s,
                        end=e,
                        params={"phrase": phrase, "count": len(locs), "list": lang},
                    )
                )
        words = sum(count_words(p.text) for p in pars)
        dashes = [(p.index, m.start()) for p in pars for m in re.finditer(EM_DASH, p.text)]
        limit = float(cfg.get_path("thresholds:style.em_dash_per_1000_words", 2.0))
        if words and dashes:
            rate = 1000 * len(dashes) / words
            if rate > limit:
                par, s = dashes[0]
                issues.append(
                    make_issue(
                        self.code,
                        "A12.em_dash_density",
                        ms,
                        settings,
                        par_index=par,
                        start=s,
                        end=s + 1,
                        params={"count": len(dashes), "rate": round(rate, 1), "limit": limit},
                    )
                )
        return issues
