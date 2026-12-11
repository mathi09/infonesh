"""A14 Duplication inside the manuscript, and overlap with the user's own uploaded papers.

Overlap is reported as "Overlap with your uploaded papers" with sentence counts, never as a
plagiarism percentage. Similarity checking requires iThenticate or Turnitin.
"""

from __future__ import annotations

from collections import defaultdict

from rapidfuzz import fuzz

from app.checks.base import CheckModule, make_issue
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings
from app.parsing.text_utils import normalise, split_sentences


def shingles(text: str, size: int) -> set[tuple[str, ...]]:
    """Word n-grams of a normalised text."""
    words = normalise(text).split()
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


class DuplicationCheck(CheckModule):
    """Repeated sentences and paragraphs; overlap with earlier papers the user uploaded."""

    code = "A14"

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        ms, cfg = manuscript, settings.config
        min_words = int(cfg.get_path("thresholds:duplication.min_sentence_words", 8))
        sim = float(cfg.get_path("thresholds:duplication.similarity", 95))
        captions = {ft.caption_par for ft in ms.figures_tables}
        skip = ms.excluded_pars(("references", "title", "front_matter", "keywords")) | ms.heading_pars() | captions
        pars = [p for p in ms.paragraphs if p.part == "body" and p.index not in skip and p.text.strip()]
        issues: list[Issue] = []

        by_par: dict[str, list[int]] = defaultdict(list)
        for p in pars:
            if len(p.text.split()) >= 20:
                by_par[normalise(p.text)].append(p.index)
        dup_pars: set[int] = set()
        for idxs in by_par.values():
            if len(idxs) > 1:
                dup_pars.update(idxs)
                for i in idxs[1:]:
                    first = ms.section_of(idxs[0])
                    issues.append(
                        make_issue(
                            self.code,
                            "A14.duplicate_paragraph",
                            ms,
                            settings,
                            par_index=i,
                            params={"first_section": first.kind if first else ""},
                        )
                    )

        sents: list[tuple[str, int, int, int]] = []
        for p in pars:
            if p.index in dup_pars:
                continue
            for s, e in split_sentences(p.text):
                if len(p.text[s:e].split()) >= min_words:
                    sents.append((normalise(p.text[s:e]), p.index, s, e))
        reported: set[int] = set()
        for i, (a, pa, _, _) in enumerate(sents):
            for j in range(i + 1, len(sents)):
                if j in reported:
                    continue
                b, pb, sb, eb = sents[j]
                if abs(len(a) - len(b)) > 0.1 * max(len(a), len(b)):
                    continue
                if a == b or fuzz.ratio(a, b) >= sim:
                    reported.add(j)
                    first = ms.section_of(pa)
                    issues.append(
                        make_issue(
                            self.code,
                            "A14.duplicate_sentence",
                            ms,
                            settings,
                            par_index=pb,
                            start=sb,
                            end=eb,
                            params={"first_section": first.kind if first else ""},
                        )
                    )

        size = int(cfg.get_path("thresholds:duplication.prior_shingle_size", 8))
        min_prior = int(cfg.get_path("thresholds:duplication.prior_min_sentence_words", 12))
        ratio = float(cfg.get_path("thresholds:duplication.prior_overlap_ratio", 0.5))
        max_per = int(cfg.get_path("thresholds:duplication.prior_max_issues_per_paper", 10))
        for paper in settings.prior_papers:
            pool: set[tuple[str, ...]] = set()
            for s in paper.sentences:
                pool |= shingles(s, size)
            hits = []
            for p in pars:
                for s, e in split_sentences(p.text):
                    if len(p.text[s:e].split()) < min_prior:
                        continue
                    sh = shingles(p.text[s:e], size)
                    if sh and len(sh & pool) / len(sh) >= ratio:
                        hits.append((p.index, s, e))
            for par, s, e in hits[:max_per]:
                issues.append(
                    make_issue(
                        self.code,
                        "A14.overlap_prior_paper",
                        ms,
                        settings,
                        par_index=par,
                        start=s,
                        end=e,
                        params={"paper": paper.label, "count": len(hits)},
                    )
                )
        return issues
