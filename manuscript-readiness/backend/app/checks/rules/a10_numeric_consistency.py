"""A10 Numeric consistency across abstract, methodology and results.

Compares values stated in the abstract with those in the methodology and results, so that
legitimate differences inside the methods (distributed versus usable questionnaires) are not flagged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.checks.base import CheckModule, make_issue
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

_UNITS = (
    r"(?:respondents|participants|usable\s+(?:responses|questionnaires)|valid\s+(?:responses|questionnaires)|"
    r"responses|questionnaires|samples?|SMEs|MSMEs|firms|companies|owners|managers|employees|students|users|"
    r"consumers|studies|articles|papers|documents|publications|cases|responden|peserta|soal\s+selidik|"
    r"sampel|PKS|firma|syarikat|pemilik|pengurus|pekerja|pelajar|pengguna|kajian|artikel|dokumen|penerbitan|kes)"
)
_NUM = r"(\d{1,3}(?:,\d{3})+|\d+)"
SAMPLE_PATTERNS = [
    re.compile(rf"\b[nN]\s*=\s*{_NUM}\b"),
    re.compile(rf"\b{_NUM}\s+(?:[A-Za-z\-]+\s+){{0,2}}{_UNITS}\b"),
    re.compile(rf"\bsample\s+(?:size\s+)?of\s+{_NUM}\b", re.IGNORECASE),
    re.compile(rf"\bseramai\s+{_NUM}\b", re.IGNORECASE),
    re.compile(rf"\bsaiz\s+sampel\s+(?:seramai\s+|sebanyak\s+|ialah\s+|adalah\s+)?{_NUM}\b", re.IGNORECASE),
]
RATE_PATTERNS = [
    re.compile(r"\bresponse\s+rate\s+(?:of\s+|was\s+|is\s+)?(\d+(?:\.\d+)?)\s?%", re.IGNORECASE),
    re.compile(
        r"\bkadar\s+(?:maklum\s+balas|respons)\s+(?:sebanyak\s+|ialah\s+|adalah\s+)?(\d+(?:\.\d+)?)\s?%", re.IGNORECASE
    ),
]
R2_PATTERN = re.compile(r"\bR\s*(?:²|2|\^2)\s*(?:=|of|value of|sebanyak|ialah)\s*(0?\.\d+)")
HLABEL = re.compile(r"\bH(\d+)([a-z]?)\b")
COUNT_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "lapan": 8,
    "sembilan": 9,
    "sepuluh": 10,
    "sebelas": 11,
}
_HWORD = r"(?:research\s+)?(?:hypotheses|hipotesis)"
STATED_H = [
    re.compile(
        r"\b(?:propos\w*|develop\w*|formulat\w*|test\w*|posit\w*|mencadangkan|membentuk|menguji|"
        rf"membangunkan)\s+(?:the\s+following\s+)?(\d+|[a-z]+)\s+{_HWORD}\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(\d+|[a-z]+)\s+{_HWORD}\s+(?:were|are|was|telah|akan)\s+(?:proposed|developed|formulated|"
        r"tested|posited|dibentuk|dicadangkan|diuji|dibangunkan)\b",
        re.IGNORECASE,
    ),
]


@dataclass
class _Value:
    value: str
    par: int
    start: int
    end: int


def _collect(ms: Manuscript, kinds: tuple[str, ...], patterns: list[re.Pattern[str]]) -> list[_Value]:
    out: list[_Value] = []
    for kind in kinds:
        for s in ms.sections_of_kind(kind):
            for p in ms.paragraphs[s.start_par : s.end_par]:
                for rx in patterns:
                    for m in rx.finditer(p.text):
                        raw = m.group(1).replace(",", "")
                        if len(raw) == 4 and raw[:2] in ("19", "20") and not rx.pattern.startswith(r"\b[nN]"):
                            continue
                        out.append(_Value(raw, p.index, m.start(), m.end()))
    return out


class NumericConsistencyCheck(CheckModule):
    """Sample size, response rate, number of hypotheses and R-squared."""

    code = "A10"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms = manuscript
        issues: list[Issue] = []
        compare = ("methodology", "results")
        for patterns, code, normalise_float in (
            (SAMPLE_PATTERNS, "A10.sample_size_mismatch", False),
            (RATE_PATTERNS, "A10.response_rate_mismatch", True),
            ([R2_PATTERN], "A10.r2_mismatch", True),
        ):
            abstract = _collect(ms, ("abstract",), patterns)
            other = _collect(ms, compare, patterns)
            if not abstract or not other:
                continue
            key = (lambda v: f"{float(v):g}") if normalise_float else (lambda v: v)
            other_values = {key(v.value) for v in other}
            reported: set[str] = set()
            for v in abstract:
                if key(v.value) not in other_values and v.value not in reported:
                    reported.add(v.value)
                    issues.append(
                        make_issue(
                            self.code,
                            code,
                            ms,
                            settings,
                            par_index=v.par,
                            start=v.start,
                            end=v.end,
                            params={"abstract_value": v.value, "other_values": sorted({x.value for x in other})},
                        )
                    )
        issues += self._hypotheses(ms, settings)
        return issues

    def _hypotheses(self, ms: Manuscript, settings: CheckSettings) -> list[Issue]:
        lit_kinds = ("literature_review",) if ms.has_kind("literature_review") else ("introduction",)
        defined: dict[str, tuple[int, int, int]] = {}
        for kind in lit_kinds:
            for s in ms.sections_of_kind(kind):
                for p in ms.paragraphs[s.start_par : s.end_par]:
                    for m in HLABEL.finditer(p.text):
                        defined.setdefault(m.group(0), (p.index, m.start(), m.end()))
        in_results: dict[str, tuple[int, int, int]] = {}
        for s in ms.sections_of_kind("results"):
            for p in ms.paragraphs[s.start_par : s.end_par]:
                for m in HLABEL.finditer(p.text):
                    in_results.setdefault(m.group(0), (p.index, m.start(), m.end()))
        issues: list[Issue] = []
        if not defined:
            return issues
        for kind in ("abstract", "introduction", "literature_review", "methodology"):
            for p in ms.pars_in(kind):
                for m in (m for rx in STATED_H for m in rx.finditer(p.text)):
                    word = m.group(1).lower()
                    n = int(word) if word.isdigit() else COUNT_WORDS.get(word)
                    if n is not None and n != len(defined):
                        issues.append(
                            make_issue(
                                self.code,
                                "A10.hypotheses_count_mismatch",
                                ms,
                                settings,
                                par_index=p.index,
                                start=m.start(),
                                end=m.end(),
                                params={"stated": n, "found": len(defined)},
                            )
                        )
        if in_results:
            for label, (par, s, e) in in_results.items():
                if label not in defined:
                    issues.append(
                        make_issue(
                            self.code,
                            "A10.hypothesis_label_mismatch",
                            ms,
                            settings,
                            par_index=par,
                            start=s,
                            end=e,
                            params={"label": label, "missing_in": "literature_review"},
                        )
                    )
            for label, (par, s, e) in defined.items():
                if label not in in_results:
                    issues.append(
                        make_issue(
                            self.code,
                            "A10.hypothesis_label_mismatch",
                            ms,
                            settings,
                            par_index=par,
                            start=s,
                            end=e,
                            params={"label": label, "missing_in": "results"},
                        )
                    )
        return issues
