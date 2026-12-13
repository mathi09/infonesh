"""A scripted stand-in for the AI provider, for tests and the offline demo.

It answers every module with schema-valid output built from the manuscript text in the prompt, so quotes are real
sentences from the manuscript (and pass quote verification) unless a test asks for invented quotes. It never calls
a network service.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel

from app.ai.base import AIResult, AIUnavailable
from app.checks.ai.schemas import (
    ContributionOutput,
    FindingsOutput,
    GoldenThreadOutput,
    JournalFitOutput,
    SimulatedReviewOutput,
)

INVENTED_QUOTE = "This sentence was never written in the manuscript under review at all"
STAGES = ["problem", "gap", "research_question", "objective", "hypothesis", "method", "result", "discussion",
          "conclusion"]  # fmt: skip


def _between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start))
    return text[i + len(start) : j if j >= 0 else None]


def manuscript_sentences(prompt: str) -> list[str]:
    """Sentences of at least eight words from the manuscript text in a prompt (headings skipped)."""
    body = _between(prompt, "<manuscript>", "</manuscript>")
    out: list[str] = []
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith(("## ", "[")):
            continue
        for s in re.split(r"(?<=[.!?])\s+", line):
            words = s.split()
            if len(words) >= 8:
                out.append(" ".join(words[:18]))
    return out


def rubric_ids(prompt: str) -> list[str]:
    return re.findall(r"^- ([a-z0-9_]+) \(weight", prompt, flags=re.MULTILINE)


@dataclass
class FakeAIProvider:
    """Deterministic provider. Options let a test make modules fail or return quotes that are not in the text."""

    name: str = "fake"
    model: str = "fake-model"
    fail_modules: set[str] = field(default_factory=set)
    invented_quote_modules: set[str] = field(default_factory=set)
    severity: str = "Major"
    label: str = "Test finding"
    tokens_in: int = 1200
    tokens_out: int = 300
    calls: list[dict[str, Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def complete_json(self, system: str, user: str, schema: type[Any], cached_prefix: str | None = None) -> AIResult[Any]:
        prompt = "\n\n".join(p for p in (cached_prefix, system, user) if p)
        m = re.search(r"Module (C\d+)", system)
        code = m.group(1) if m else "?"
        with self._lock:
            self.calls.append({"module": code, "schema": schema.__name__, "cached": cached_prefix is not None,
                               "prompt_chars": len(prompt)})  # fmt: skip
        if code in self.fail_modules:
            raise AIUnavailable("ai.unavailable", f"fake failure for {code}")
        data = self.answer(code, prompt, schema)
        return AIResult(data, self.model, self.tokens_in, self.tokens_out,
                        cache_read_tokens=800 if cached_prefix else 0)  # fmt: skip

    # ---- answers ---------------------------------------------------------------------------------------------

    def _quote(self, code: str, sentences: list[str], i: int) -> str:
        if code in self.invented_quote_modules or not sentences:
            return INVENTED_QUOTE
        return sentences[i % len(sentences)]

    HEADING_WORDS: ClassVar[dict[str, str]] = {
        "introduction": "introduction",
        "pengenalan": "introduction",
        "literature": "literature_review",
        "method": "methodology",
        "metodologi": "methodology",
        "result": "results",
        "finding": "results",
        "discussion": "discussion",
        "perbincangan": "discussion",
        "conclusion": "conclusion",
        "kesimpulan": "conclusion",
        "reference": "references",
        "rujukan": "references",
        "abstract": "abstract",
        "abstrak": "abstract",
    }

    def label_headings(self, prompt: str, schema: type[BaseModel]) -> BaseModel:
        """A1 fallback: label short lines that contain a known heading word (and one invented paragraph number)."""
        heads = []
        for m in re.finditer(r"^(\d+): (.+)$", prompt, flags=re.MULTILINE):
            text = m.group(2).lower()
            kind = next((k for w, k in self.HEADING_WORDS.items() if w in text and len(text.split()) <= 5), None)
            if kind:
                heads.append({"par_index": int(m.group(1)), "kind": kind})
        heads.append({"par_index": 99999, "kind": "introduction"})  # must be ignored: not a paragraph sent
        return schema.model_validate({"headings": heads})

    def _finding(self, code: str, prompt: str, sentences: list[str], i: int) -> dict[str, Any]:
        ids = rubric_ids(prompt) or ["other"]
        return {
            "criterion": ids[i % len(ids)],
            "severity": self.severity,
            "quote": self._quote(code, sentences, i),
            "problem": f"{self.label} {i + 1} of module {code}: the passage does not meet the criterion.",
            "why_it_matters": "Reviewers check this criterion when they read the manuscript.",
            "suggested_fix": "State the point explicitly in this passage.",
            "suggested_rewrite": "",
        }

    def answer(self, code: str, prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema.__name__ == "StructureOutput":
            return self.label_headings(prompt, schema)
        s = manuscript_sentences(prompt)
        findings = [self._finding(code, prompt, s, i) for i in range(2)]
        if schema is FindingsOutput:
            return FindingsOutput.model_validate({"findings": findings})
        if schema is GoldenThreadOutput:
            plan = {"hypothesis": ("missing", "broken"), "research_question": ("weak", "weak")}
            cells = []
            for n, stage in enumerate(STAGES):
                status, link = plan.get(stage, ("clear", "linked"))
                cells.append({"stage": stage, "summary": f"{stage} summary", "status": status,
                              "quote": "" if status == "missing" else self._quote(code, s, n),
                              "link_to_next": "none" if stage == "conclusion" else link,
                              "note": "Not stated." if status == "missing" else ""})  # fmt: skip
            return GoldenThreadOutput.model_validate({"rows": [{"label": "RQ1", "cells": cells}], "findings": findings})
        if schema is JournalFitOutput:
            scope = _between(prompt, "<aims_and_scope>", "</aims_and_scope>").split()
            phrase = " ".join(scope[:4]) if len(scope) >= 4 else ""
            return JournalFitOutput.model_validate(
                {
                    "fit": "Moderate",
                    "reasons": [{"reason": "The topic is within the stated scope.", "quote": self._quote(code, s, 0)}],
                    "scope_phrases_matched": [p for p in (phrase, "marine biology of coral reefs") if p],
                    "findings": findings[:1],
                }
            )
        if schema is ContributionOutput:
            return ContributionOutput.model_validate(
                {
                    "contribution_stated": True,
                    "contribution_quote": self._quote(code, s, 3),
                    "beyond_context_only": False,
                    "findings": findings[:1],
                }
            )
        if schema is SimulatedReviewOutput:

            def comment(i: int) -> dict[str, str]:
                return {"comment": f"Reviewer comment {i}.", "quote": self._quote(code, s, i)}

            report = {"summary": "A clear paper with some gaps.", "major_comments": [comment(1)],
                      "minor_comments": [comment(2)]}  # fmt: skip
            return SimulatedReviewOutput.model_validate(
                {
                    "editor": {"desk_reject_risk": "Medium", "reasons": [comment(0)]},
                    "reviewer_1": report,
                    "reviewer_2": report,
                }
            )
        raise AssertionError(f"unexpected schema {schema}")
