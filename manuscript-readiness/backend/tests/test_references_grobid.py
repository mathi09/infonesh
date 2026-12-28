"""Optional GROBID step for PDF reference lists, against a mock GROBID service (no live calls)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from app.core.config import get_settings
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import ReferenceEntry
from app.parsing import references_grobid
from app.parsing.references_grobid import improve_with_grobid

TEI = (Path(__file__).resolve().parent / "fixtures" / "grobid" / "citation_list.xml").read_bytes()
HALIM = (
    "Halim, R., & Teoh, K. (2019). Digital readiness and cloud accounting adoption among Malaysian SMEs. "
    "Asian Journal of Business and Accounting, 12(2), 77–98."
)
GARBLED = "Anon. n.d. untitled working notes, mimeo."
ROGERS = "Rogers, E. M. (2003). Diffusion of innovations (5th ed.). Free Press."


def _entries() -> list[ReferenceEntry]:
    weak = [
        ReferenceEntry(index=i, raw=raw, par_index=100 + i, parse_confidence=0.2)
        for i, raw in enumerate([HALIM, GARBLED, ROGERS])
    ]
    strong = ReferenceEntry(
        index=3,
        raw="Davis, F. D. (1989). Perceived usefulness. MIS Quarterly, 13(3), 319-340.",
        par_index=103,
        authors=["Davis, F. D."],
        year="1989",
        title="Perceived usefulness",
        source="MIS Quarterly",
        volume="13",
        pages="319-340",
        type_guess="journal",
        parse_confidence=1.0,
    )
    return [*weak, strong]


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture
def grobid_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "grobid_url", "http://grobid.test:8070")
    monkeypatch.setattr(references_grobid.time, "sleep", lambda _s: None)


def test_weak_entries_are_parsed_and_only_values_in_the_entry_kept(grobid_on: None, config: ConfigBundle) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=TEI, headers={"Content-Type": "application/xml"})

    refs = _entries()
    outcome = improve_with_grobid(refs, config, client=_client(handler))

    (request,) = seen
    assert request.method == "POST" and request.url.path == "/api/processCitationList"
    form = parse_qs(request.content.decode())
    assert form["citations"] == [HALIM, GARBLED, ROGERS]  # the strong entry is not sent
    assert form["consolidateCitations"] == ["0"] and form["includeRawCitations"] == ["0"]

    halim, garbled, rogers, davis = refs
    assert halim.parsed_by == "grobid" and halim.prompt_version is None
    assert halim.title == "Digital readiness and cloud accounting adoption among Malaysian SMEs"
    assert halim.authors == ["Halim, R.", "Teoh, K."]
    assert (halim.year, halim.source, halim.volume, halim.issue, halim.pages) == (
        "2019",
        "Asian Journal of Business and Accounting",
        "12",
        "2",
        "77-98",
    )
    assert halim.doi is None  # GROBID's DOI is not in the entry, so it is dropped
    assert halim.type_guess == "journal"
    assert garbled.parsed_by == "rules" and garbled.title is None  # GROBID returned an empty entry
    assert (rogers.title, rogers.publisher, rogers.type_guess) == ("Diffusion of innovations", "Free Press", "book")
    assert rogers.authors == ["Rogers, E. M."]
    assert davis.parsed_by == "rules"
    assert outcome.sent == 3 and outcome.improved == 2 and outcome.dropped_values == 1
    assert outcome.error_key is None


def test_busy_service_is_retried(grobid_on: None, config: ConfigBundle) -> None:
    answers = [httpx.Response(503), httpx.Response(200, content=TEI)]
    refs = _entries()
    outcome = improve_with_grobid(refs, config, client=_client(lambda _r: answers.pop(0)))
    assert outcome.error_key is None and refs[0].parsed_by == "grobid"


@pytest.mark.parametrize(
    ("handler", "key"),
    [
        (lambda _r: (_ for _ in ()).throw(httpx.ConnectError("refused")), "refcheck.grobid_unreachable"),
        (lambda _r: httpx.Response(500, text="internal error"), "refcheck.grobid_error"),
        (
            lambda _r: httpx.Response(200, content=b"<TEI><text><back><div><listBibl/></div></back></text></TEI>"),
            "refcheck.grobid_error",
        ),
    ],
)
def test_failures_leave_the_rule_results(
    grobid_on: None, config: ConfigBundle, handler: Callable[[httpx.Request], httpx.Response], key: str
) -> None:
    refs = _entries()
    outcome = improve_with_grobid(refs, config, client=_client(handler))
    assert outcome.error_key == key
    assert all(r.parsed_by == "rules" for r in refs)


def test_off_without_grobid_url(config: ConfigBundle) -> None:
    assert get_settings().grobid_url == ""
    calls: list[httpx.Request] = []
    outcome = improve_with_grobid(_entries(), config, client=_client(lambda r: calls.append(r) or httpx.Response(200)))
    assert outcome.sent == 0 and not calls


def test_pipeline_uses_grobid_for_pdf_input_only(
    grobid_on: None, config: ConfigBundle, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.models.db import new_session
    from app.models.manuscript import Manuscript
    from app.models.orm import ModuleProgress
    from app.workers.reference_stage import parse_step

    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=TEI)

    real_client = httpx.Client
    monkeypatch.setattr(references_grobid.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler)))
    with new_session() as db:
        for fmt, run_id in (("docx", "grobid-docx-run"), ("pdf", "grobid-pdf-run")):
            ms = Manuscript(source_format=fmt, references=_entries())
            parse_step(db, run_id, "owner", ms, config)
            row = db.get(ModuleProgress, (run_id, "B1"))
            assert row is not None and row.status == "done"
            if fmt == "docx":
                assert not calls and all(r.parsed_by == "rules" for r in ms.references)
            else:
                assert len(calls) == 1 and ms.references[0].parsed_by == "grobid"
