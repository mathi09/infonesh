"""Detection results for the planted errors in the synthetic manuscripts.

Each planted error is applied on its own to the clean manuscript, so a detection can only come from that error.
Results are cached for the test session and written to tests/reports/detection_summary.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from functools import cache
from pathlib import Path

from app.checks.registry import ALL_MODULES
from app.core.yaml_config import load_config
from app.models.issue import Issue
from app.parsing.parse import parse_docx
from app.workers.pipeline import review_manuscript
from tests.fixtures.build_fixtures import SPEC_MODULES, Planted, Spec, apply_ops, load_spec, render
from tests.fixtures.run_fixture import load_profile
from tests.refs_fakes import fake_verification

CURRENT_PHASE = 7  # planted errors for modules built up to this phase are expected to be detected
REPORT = Path(__file__).resolve().parent / "reports" / "detection_summary.md"


@dataclass
class Detection:
    """Outcome for one planted error."""

    spec: Spec
    planted: Planted
    found_codes: list[str] = field(default_factory=list)

    @property
    def scheduled(self) -> bool:
        """Planted for a module that a later phase builds."""
        return self.planted.phase > CURRENT_PHASE

    @property
    def missing(self) -> list[str]:
        """Expected codes that no issue matched."""
        return [c for c in self.planted.expected if not any(matches(f, c) for f in self.found_codes)]

    @property
    def detected(self) -> bool:
        """Every expected code was found."""
        return not self.missing


def matches(rule_code: str, expected: str) -> bool:
    """'A07.low_recent' matches 'A07.low_recent_5'; 'A04.declaration_missing' matches its subcodes."""
    return rule_code == expected or rule_code.startswith((expected + ".", expected + "_"))


def specs() -> list[Spec]:
    """All fixture specs, in a fixed order."""
    return [load_spec(name) for name in SPEC_MODULES]


def _review(spec: Spec, blocks: list, meta: dict) -> list[Issue]:
    from app.models.settings import ArticleType, CheckSettings

    config = load_config()
    ms = parse_docx(render(blocks, meta), config)
    settings = CheckSettings(
        article_type=ArticleType(spec.article_type),
        manuscript_language=ms.language,
        author_names=spec.author_names,
        current_year=2026,
        config=config,
    )
    settings.reference_verification = fake_verification(ms, config)
    return review_manuscript(ms, load_profile(spec.profile), settings)


@cache
def clean_issues(spec_id: str) -> tuple[Issue, ...]:
    """Issues on the clean version of a fixture."""
    spec = load_spec(spec_id)
    return tuple(_review(spec, list(spec.blocks), dict(spec.metadata)))


@cache
def single_plant(spec_id: str, planted_id: str) -> Detection:
    """Apply one planted error to the clean version and review it."""
    spec = load_spec(spec_id)
    planted = next(p for p in spec.planted if p.id == planted_id)
    blocks, meta = list(spec.blocks), dict(spec.metadata)
    apply_ops(blocks, meta, planted.ops)
    issues = _review(spec, blocks, meta)
    return Detection(spec=spec, planted=planted, found_codes=sorted({i.rule_code for i in issues}))


def all_detections() -> list[Detection]:
    """Every planted error in every fixture."""
    return [single_plant(s.id, p.id) for s in specs() for p in s.planted]


def write_detection_summary(path: Path = REPORT) -> None:
    """Markdown summary: detection rate per planted error, per error type and per rule module."""
    rows = all_detections()
    built = [d for d in rows if not d.scheduled]
    caught = [d for d in built if d.detected]
    lines = [
        "# Planted-error detection summary",
        "",
        f"Generated {date.today().isoformat()} by the pytest run. Synthetic manuscripts only.",
        "",
        "Each planted error is applied on its own to the clean manuscript. Reference lookups use saved Crossref and",
        "OpenAlex answers (tests/fixtures/refs), so no test calls the live APIs.",
        "",
        f"**Modules built in Phases 1 to {CURRENT_PHASE} (rule checks A1 to A14, reference checks B2 and B3): "
        f"{len(caught)} of {len(built)} planted errors detected "
        f"({100 * len(caught) / max(1, len(built)):.0f}%).** "
        f"Planted errors for modules scheduled in later phases: {len(rows) - len(built)}.",
        "",
        "## Clean versions",
        "",
        "| Fixture | Issues on the clean version | Codes |",
        "|---|---|---|",
    ]
    for s in specs():
        found = clean_issues(s.id)
        lines.append(f"| {s.id} | {len(found)} | {', '.join(sorted({i.rule_code for i in found})) or '-'} |")
    lines += [
        "",
        "The one finding on the clean m1_quant_en is expected: Hair et al. (2022), a book, is in neither Crossref nor",
        "OpenAlex in the form cited, so B2 reports it as a Suggestion to check (B2.not_found_other). Books are often",
        "missing from both databases, which is why this code is not a Major finding.",
        "",
        "## AI modules (C1 to C13)",
        "",
        "AI findings are model judgement, so their detection rate cannot be measured offline. The tests replace the AI",
        "provider with a scripted stand-in (tests/ai_fakes.py) and check prompt rendering, schema validity, quote",
        "verification (exact, fuzzy, not found), the Unverified and discard modes, the severity ceiling, per-module",
        "failure, the monthly limit, cost logging and the report output (tests/test_ai_review.py). The rule-based part",
        'of "a hypothesis without supporting argument" is counted above (A01 and the hypothesis checks); whether the',
        "argument is strong enough is C4's judgement and needs a live model to evaluate.",
    ]
    lines += ["", "## By error type", "", "| Error type | Detected | Rate |", "|---|---|---|"]
    by_type: dict[str, list[Detection]] = {}
    for d in built:
        by_type.setdefault(d.planted.error_type, []).append(d)
    for etype, ds in sorted(by_type.items()):
        hit = sum(d.detected for d in ds)
        lines.append(f"| {etype} | {hit} / {len(ds)} | {100 * hit / len(ds):.0f}% |")
    lines += ["", "## By module", "", "| Module | Planted errors | Detected |", "|---|---|---|"]
    for module in ALL_MODULES:
        ds = [d for d in built if any(c.startswith(module.code + ".") for c in d.planted.expected)]
        note = "" if ds else " (no planted error; covered by unit tests)"
        lines.append(f"| {module.code} | {len(ds)}{note} | {sum(d.detected for d in ds)} |")
    lines += [
        "",
        "## Every planted error",
        "",
        "| Fixture | Id | Error type | Expected | Result | Other codes raised |",
        "|---|---|---|---|---|---|",
    ]
    for d in rows:
        if d.scheduled:
            result = f"Scheduled (Phase {d.planted.phase})"
        else:
            result = "Detected" if d.detected else "MISSED: " + ", ".join(d.missing)
        others = [c for c in d.found_codes if not any(matches(c, e) for e in d.planted.expected)]
        lines.append(
            f"| {d.spec.id} | {d.planted.id} | {d.planted.error_type} | "
            f"{', '.join(d.planted.expected)} | {result} | {', '.join(others) or '-'} |"
        )
    notes = [d for d in rows if d.planted.note]
    if notes:
        lines += ["", "## Notes", ""]
        lines += [f"- {d.planted.id}: {d.planted.note}" for d in notes]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
