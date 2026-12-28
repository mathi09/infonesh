"""Requirement extraction with provenance (Section 6.4).

The AI reads the retrieved guideline pages and reports values with the sentence that states each one.
Nothing it reports is used unchecked:
- the source sentence must be found on the cited page (fuzzy match, threshold in config/connector.yaml);
- a number must appear in its source sentence, or the value drops to Low confidence;
- a copied passage (aims and scope, AI policy) must be found on the page;
- values outside the allowed forms are dropped. Every dropped value is logged.
Conflicting values for one field are kept at Low confidence, so they produce "Check", never "Fail".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel
from rapidfuzz import fuzz

from app.ai.base import AIProvider, AIResult
from app.ai.providers import Prompt, load_prompt
from app.core.logging import get_logger
from app.models.profile import JournalProfile, Provenance

log = get_logger(__name__)
PROMPT_NAME, PROMPT_VERSION = "requirement_extraction", "v1"

# field -> (kind, description shown to the AI). Kinds: int, bool, list, text, enum:<a|b|c>, verbatim, declarations
FIELDS: dict[str, tuple[str, str]] = {
    "word_limit.min": ("int", "minimum length of the manuscript in words"),
    "word_limit.max": ("int", "maximum length of the manuscript in words"),
    "word_limit.counts_references": ("bool", "whether the reference list counts towards the word limit"),
    "word_limit.counts_tables": ("bool", "whether tables count towards the word limit"),
    "word_limit.counts_abstract": ("bool", "whether the abstract counts towards the word limit"),
    "word_limit.counts_appendices": ("bool", "whether appendices count towards the word limit"),
    "word_limit.counts_captions": ("bool", "whether figure and table captions count towards the word limit"),
    "word_limit.counts_footnotes": ("bool", "whether footnotes count towards the word limit"),
    "title.max_words": ("int", "maximum words in the title"),
    "title.max_characters": ("int", "maximum characters in the title"),
    "abstract.max_words": ("int", "maximum words in the abstract"),
    "abstract.structured": ("bool", "whether a structured abstract (with headings) is required"),
    "abstract.required_headings": ("list", "headings a structured abstract must have, in order"),
    "keywords.min": ("int", "minimum number of keywords"),
    "keywords.max": ("int", "maximum number of keywords"),
    "highlights.required": ("bool", "whether highlights (bullet points) are required at submission"),
    "highlights.min_items": ("int", "minimum number of highlights"),
    "highlights.max_items": ("int", "maximum number of highlights"),
    "highlights.max_characters_each": ("int", "maximum characters per highlight"),
    "graphical_abstract_required": ("bool", "whether a graphical abstract is required"),
    "required_sections": ("list", "sections the manuscript must contain"),
    "required_declarations": ("declarations", "statements the manuscript must include"),
    "reference_style": ("text", "the reference style required (for example APA 7th edition, Harvard, Vancouver)"),
    "citation_type": ("enum:author-date|numeric", "in-text citation type"),
    "spelling": ("enum:US|UK|any", "required spelling variety"),
    "peer_review_type": ("enum:single-blind|double-blind|open", "type of peer review"),
    "article_types_accepted": ("list", "article types the journal publishes"),
    "ai_use_policy_text": ("verbatim", "the journal's policy on generative AI use by authors"),
    "aims_and_scope_text": ("verbatim", "the journal's aims and scope"),
    "other_rules": ("list", "other formatting or submission rules that authors must follow"),
}
DECLARATION_KEYS = [
    "funding",
    "conflict_of_interest",
    "data_availability",
    "ethics_approval",
    "informed_consent",
    "author_contributions",
    "acknowledgements",
    "ai_use",
]
FieldName = Literal[tuple(FIELDS)]  # type: ignore[valid-type]
NUMBER_WORDS = {
    w: i
    for i, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
            "twenty",
        ]
    )
} | {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "lapan": 8, "sembilan": 9, "sepuluh": 10}


class FoundValue(BaseModel):
    """One requirement as the AI reports it (the schema sent with the request)."""

    field: FieldName
    value: str
    source_sentence: str
    page_number: int
    confidence: Literal["High", "Medium", "Low"]
    confidence_reason: str


class ExtractionOutput(BaseModel):
    values: list[FoundValue]


@dataclass
class SourceText:
    """A retrieved page given to the extractor."""

    url: str
    retrieved_at: datetime
    text: str
    page_type: str = "author_guidelines"


@dataclass
class ExtractedField:
    field: str
    value: Any
    provenance: Provenance
    notes: list[str] = field(default_factory=list)


@dataclass
class ExtractionResult:
    fields: dict[str, ExtractedField]
    dropped: list[dict[str, Any]]
    ai_result: AIResult[ExtractionOutput] | None
    prompt: Prompt


def _norm(text: str) -> str:
    text = re.sub(r"[*_`#>|]+", " ", text or "")
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", text).strip().lower()


def found_in(snippet: str, page_text: str, threshold: float) -> bool:
    """True when the snippet occurs in the page text (fuzzy, so small extraction differences pass)."""
    s, p = _norm(snippet), _norm(page_text)
    if not s:
        return False
    if s in p:
        return True
    return fuzz.partial_ratio(s, p) >= threshold


def numbers_in(sentence: str) -> set[int]:
    low = sentence.lower()
    nums = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", low) if n.replace(",", "").isdigit()}
    return nums | {v for w, v in NUMBER_WORDS.items() if re.search(rf"\b{w}\b", low)}


def parse_value(kind: str, raw: str) -> Any:
    """Turn the AI's text value into the profile's type. Raises ValueError when it does not fit."""
    raw = (raw or "").strip()
    if kind == "int":
        m = re.fullmatch(r"\d[\d,]*", raw)
        if not m:
            raise ValueError("not a whole number")
        return int(raw.replace(",", ""))
    if kind == "bool":
        if raw.lower() in ("true", "yes"):
            return True
        if raw.lower() in ("false", "no"):
            return False
        raise ValueError("not true or false")
    if kind in ("list", "declarations"):
        items = [i.strip() for i in raw.split("|") if i.strip()]
        if not items:
            raise ValueError("empty list")
        if kind == "declarations":
            bad = [i for i in items if i not in DECLARATION_KEYS]
            if bad:
                raise ValueError(f"unknown declarations {bad}")
        return items
    if kind.startswith("enum:"):
        allowed = kind[5:].split("|")
        match = next((a for a in allowed if a.lower() == raw.lower()), None)
        if match is None:
            raise ValueError("not an allowed value")
        return match
    if not raw:
        raise ValueError("empty")
    return raw


_RANK = {"High": 3, "Medium": 2, "Low": 1}


def _lower(a: str, b: str) -> str:
    return a if _RANK[a] <= _RANK[b] else b


_BULLET = re.compile("^\\s*[-*\u2022\u2013]\\s+")  # a list marker the page text kept in front of the sentence


def build_pages_block(pages: list[SourceText], max_chars_page: int, max_chars_total: int) -> str:
    parts: list[str] = []
    used = 0
    for i, p in enumerate(pages, start=1):
        budget = min(max_chars_page, max_chars_total - used)
        if budget <= 500:
            break
        text = p.text[:budget]
        used += len(text)
        parts.append(f"[Page {i}] URL: {p.url}\n{text}")
    return "\n\n---\n\n".join(parts)


def verify(
    output: ExtractionOutput, pages: list[SourceText], threshold: float
) -> tuple[dict[str, ExtractedField], list[dict[str, Any]]]:
    """Check every value against the pages (see module docstring). Returns accepted fields and dropped ones."""
    accepted: dict[str, list[ExtractedField]] = {}
    dropped: list[dict[str, Any]] = []
    for item in output.values:
        kind = FIELDS[item.field][0]

        def drop(reason: str, item: FoundValue = item) -> None:
            dropped.append({"field": item.field, "value": item.value, "reason": reason, "page": item.page_number})
            log.info("extracted value dropped", extra={"field": item.field, "reason": reason})

        if not 1 <= item.page_number <= len(pages):
            drop("page_number_out_of_range")
            continue
        page = pages[item.page_number - 1]
        if len(item.source_sentence.split()) > 80 or not found_in(item.source_sentence, page.text, threshold):
            drop("source_sentence_not_found")
            continue
        try:
            value = parse_value("text" if kind == "verbatim" else kind, item.value)
        except ValueError as exc:
            drop(f"value_invalid: {exc}")
            continue
        confidence: str = item.confidence
        notes: list[str] = []
        if kind == "verbatim" and not found_in(value, page.text, threshold):
            drop("passage_not_found")
            continue
        if kind == "int" and value not in numbers_in(item.source_sentence):
            confidence, notes = "Low", ["number_not_in_source_sentence"]
        prov = Provenance(
            source_sentence=_BULLET.sub("", item.source_sentence).strip(),
            url=page.url,
            retrieved_at=page.retrieved_at,
            confidence=confidence,  # type: ignore[arg-type]
            confirmed_by_user=False,
            method="auto_extracted",
        )
        accepted.setdefault(item.field, []).append(ExtractedField(item.field, value, prov, notes))

    result: dict[str, ExtractedField] = {}
    for name, items in accepted.items():
        kind = FIELDS[name][0]
        if kind in ("list", "declarations"):
            merged: list[str] = []
            for it in items:
                merged += [v for v in it.value if v not in merged]
            best = max(items, key=lambda it: _RANK[it.provenance.confidence])
            conf = best.provenance.confidence
            for it in items:
                conf = _lower(conf, it.provenance.confidence)
            prov = best.provenance.model_copy(update={"confidence": conf})
            result[name] = ExtractedField(name, merged, prov, [n for it in items for n in it.notes])
            continue
        distinct = {json.dumps(it.value, sort_keys=True) for it in items}
        best = max(items, key=lambda it: _RANK[it.provenance.confidence])
        if len(distinct) > 1 and kind != "verbatim":
            others = sorted({str(it.value) for it in items} - {str(best.value)})
            best = ExtractedField(
                name,
                best.value,
                best.provenance.model_copy(update={"confidence": "Low"}),
                [*best.notes, "conflicting_values: " + ", ".join(others)],
            )
        result[name] = best
    return result, dropped


def extract_requirements(
    provider: AIProvider,
    journal_name: str,
    pages: list[SourceText],
    threshold: float = 90.0,
    max_chars_page: int = 60_000,
    max_chars_total: int = 150_000,
) -> ExtractionResult:
    """Ask the AI for the requirements stated on the pages, then verify them."""
    prompt = load_prompt(PROMPT_NAME, PROMPT_VERSION)
    fields_text = "\n".join(f"- {name}: {desc}" for name, (_, desc) in FIELDS.items())
    system, user = prompt.render(
        journal=journal_name,
        fields=fields_text,
        declaration_keys=", ".join(DECLARATION_KEYS),
        pages=build_pages_block(pages, max_chars_page, max_chars_total),
    )
    ai = provider.complete_json(system, user, ExtractionOutput)
    accepted, dropped = verify(ai.data, pages, threshold)
    return ExtractionResult(accepted, dropped, ai, prompt)


# ------------------------------------------------------------------------------------------------
# Merging into a profile


def get_path(data: dict[str, Any], path: str) -> Any:
    cur: Any = data
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def set_path(data: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cur = data
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def _empty(value: Any) -> bool:
    return value in (None, "", [], {})


def merge_extracted(
    base: dict[str, Any], previous: JournalProfile | None, extracted: dict[str, ExtractedField]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply extracted values to a profile dict.

    User-confirmed values win and are kept across refreshes, unless the source sentence they were confirmed
    against has changed. Returns the new profile data and the list of changes (old value, new value, source).
    """
    data = json.loads(json.dumps(base))
    prov: dict[str, Any] = dict(data.get("field_provenance") or {})
    prev_data = previous.model_dump(mode="json") if previous else {}
    changes: list[dict[str, Any]] = []
    for name in FIELDS:
        old_value = get_path(prev_data, name)
        old_prov = previous.provenance_for(name) if previous else None
        has_old_prov = previous is not None and any(k == name or name.startswith(k + ".") for k in previous.field_provenance)
        new = extracted.get(name)
        keep_old = False
        if has_old_prov and old_prov is not None and old_prov.confirmed_by_user and not _empty(old_value):
            if (
                old_prov.method == "manual"
                or not old_prov.source_sentence
                or (new is not None and _norm(new.provenance.source_sentence or "") == _norm(old_prov.source_sentence))
            ):
                keep_old = True
            elif new is None:
                keep_old = True  # the sentence was not found again: keep the value, but ask the user to re-check
                prov[name] = old_prov.model_copy(update={"confirmed_by_user": False}).model_dump(mode="json")
                changes.append(
                    {"field": name, "old": old_value, "new": old_value, "kind": "source_not_found", "source_sentence": None}
                )
                set_path(data, name, old_value)
                continue
        if keep_old:
            set_path(data, name, old_value)
            if name in prev_data.get("field_provenance", {}):
                prov[name] = prev_data["field_provenance"][name]
            continue
        if new is None and (prov.get(name) or {}).get("method") == "database":
            # A value from a database record in this run (e.g. DOAJ's review process) when the guidelines are silent.
            value = get_path(data, name)
            if json.dumps(old_value, sort_keys=True) != json.dumps(value, sort_keys=True):
                changes.append(
                    {
                        "field": name,
                        "old": old_value,
                        "new": value,
                        "kind": "value_changed",
                        "source_sentence": prov[name].get("source_sentence"),
                        "url": prov[name].get("url"),
                    }
                )
            continue
        value = new.value if new else ([] if FIELDS[name][0] in ("list", "declarations") else None)
        set_path(data, name, value)
        if new:
            p = new.provenance.model_dump(mode="json")
            if new.notes:
                p["notes"] = new.notes
            prov[name] = p
        else:
            prov.pop(name, None)
        if json.dumps(old_value, sort_keys=True) != json.dumps(value, sort_keys=True) and not (
            _empty(old_value) and _empty(value)
        ):
            changes.append(
                {
                    "field": name,
                    "old": old_value,
                    "new": value,
                    "kind": "value_changed",
                    "source_sentence": new.provenance.source_sentence if new else None,
                    "url": new.provenance.url if new else None,
                }
            )
    # parent-level manual provenance from Phase 1 stays only for fields not covered at leaf level
    data["field_provenance"] = prov
    return data, changes
