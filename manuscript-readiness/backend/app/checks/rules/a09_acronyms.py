"""A9 Acronyms: defined at first use, defined once, used consistently afterwards."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.checks.base import CheckModule, citation_spans, in_spans, make_issue
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

# Tokens inside codes such as grant numbers or DOIs ("FRGS/1/2024/SS01") are not acronyms.
TOKEN = re.compile(r"(?<![\w\-/.])([A-Z][A-Za-z0-9&]*(?:-[A-Z0-9&]+)*)(?![\w\-/]|\.\w)")
FUNCTION_WORDS = {"of", "and", "the", "for", "in", "on", "to", "a", "an", "dan", "di", "bagi", "untuk", "yang", "dalam", "&"}


@dataclass
class _Use:
    par: int
    start: int
    end: int
    in_abstract: bool


@dataclass
class _Acronym:
    uses: list[_Use] = field(default_factory=list)
    defs: list[_Use] = field(default_factory=list)
    long_form: str | None = None


def _is_acronym(tok: str) -> str | None:
    base = tok[:-1] if tok.endswith("s") and tok[:-1].isupper() else tok
    if sum(1 for c in base if "A" <= c <= "Z") < 2:
        return None
    if any(c.islower() for c in base):
        return None
    return base


def _long_form(text: str, paren_start: int, base: str) -> str | None:
    letters = sum(1 for c in base if c.isalpha())
    words = re.findall(r"[^\s()]+", text[:paren_start])
    picked: list[str] = []
    content = 0
    for w in reversed(words):
        picked.insert(0, w)
        if w.lower() not in FUNCTION_WORDS:
            content += 1 + w.count("-")
        if content >= letters:
            break
    if content < 2:
        return None
    return " ".join(picked)


class AcronymCheck(CheckModule):
    """Scans body text (not tables, headings, citations or references)."""

    code = "A09"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms, cfg = manuscript, settings.config
        allow = {a.upper() for a in (cfg.get("acronyms_allowlist", {}).get("allow") or [])}
        ignore = [re.compile(p) for p in cfg.get_path("thresholds:acronyms.ignore_patterns", []) or []]
        redefine_ok = bool(cfg.get_path("thresholds:acronyms.allow_redefinition_after_abstract", True))
        skip = ms.excluded_pars(("references", "title", "front_matter", "keywords")) | ms.heading_pars()
        abstract = ms.excluded_pars(("abstract",))
        cites = citation_spans(ms)
        found: dict[str, _Acronym] = {}
        order: list[str] = []
        for p in ms.paragraphs:
            if p.part != "body" or p.index in skip or not p.text.strip() or p.text.isupper():
                continue
            text = p.text
            for m in TOKEN.finditer(text):
                base = _is_acronym(m.group(1))
                if not base or base in allow or any(rx.fullmatch(base) for rx in ignore):
                    continue
                if in_spans(m.start(), cites.get(p.index, [])):
                    continue
                use = _Use(p.index, m.start(), m.end(), p.index in abstract)
                acr = found.setdefault(base, _Acronym())
                if base not in order:
                    order.append(base)
                before, after = text[: m.start()], text[m.end() :]
                is_def = False
                if before.endswith(("(", "[")) and after.startswith((")", "]", ",", ";")):
                    lf = _long_form(text, m.start() - 1, base)
                    if lf:
                        is_def = True
                        acr.long_form = acr.long_form or lf
                elif re.match(r"\s*\((?:[A-Za-z][^()]{3,}\s[^()]+)\)", after):
                    is_def = True
                    inner = re.match(r"\s*\(([^()]+)\)", after)
                    acr.long_form = acr.long_form or (inner.group(1).strip() if inner else None)
                (acr.defs if is_def else acr.uses).append(use)

        issues: list[Issue] = []
        for base in order:
            acr = found[base]
            first_use = min(acr.uses + acr.defs, key=lambda u: (u.par, u.start))
            if not acr.defs:
                issues.append(
                    make_issue(
                        self.code,
                        "A09.undefined",
                        ms,
                        settings,
                        par_index=first_use.par,
                        start=first_use.start,
                        end=first_use.end,
                        params={"acronym": base, "uses": len(acr.uses)},
                    )
                )
                continue
            first_def = min(acr.defs, key=lambda u: (u.par, u.start))
            body_uses_before = [
                u
                for u in acr.uses
                if (u.par, u.start) < (first_def.par, first_def.start)
                and not (redefine_ok and u.in_abstract != first_def.in_abstract)
            ]
            if body_uses_before:
                u = body_uses_before[0]
                issues.append(
                    make_issue(
                        self.code,
                        "A09.defined_after_use",
                        ms,
                        settings,
                        par_index=u.par,
                        start=u.start,
                        end=u.end,
                        params={"acronym": base},
                    )
                )
            if redefine_ok:
                body_defs = [d for d in acr.defs if not d.in_abstract]
                abs_defs = [d for d in acr.defs if d.in_abstract]
                extra = body_defs[1:] + abs_defs[1:]
            else:
                extra = sorted(acr.defs, key=lambda u: (u.par, u.start))[1:]
            if extra:
                d = extra[0]
                issues.append(
                    make_issue(
                        self.code,
                        "A09.defined_twice",
                        ms,
                        settings,
                        par_index=d.par,
                        start=d.start,
                        end=d.end,
                        params={"acronym": base, "count": len(acr.defs)},
                    )
                )
            if acr.long_form:
                issues += self._long_form_reuse(ms, settings, base, acr, skip)
        return issues

    def _long_form_reuse(
        self, ms: Manuscript, settings: CheckSettings, base: str, acr: _Acronym, skip: set[int]
    ) -> list[Issue]:
        last_def = max(acr.defs, key=lambda u: (u.par, u.start))
        rx = re.compile(rf"\b{re.escape(acr.long_form or '')}\b(?!\s*[(\[]\s*{re.escape(base)})", re.IGNORECASE)
        hits = []
        for p in ms.paragraphs:
            if p.part != "body" or p.index in skip or p.index <= last_def.par:
                continue
            hits.extend((p.index, m.start(), m.end()) for m in rx.finditer(p.text))
        if not hits:
            return []
        par, s, e = hits[0]
        return [
            make_issue(
                self.code,
                "A09.long_form_after_definition",
                ms,
                settings,
                par_index=par,
                start=s,
                end=e,
                params={"acronym": base, "long_form": acr.long_form, "count": len(hits)},
            )
        ]
