"""Clarivate Web of Science Journals API: coverage by ISSN, clone protection, errors and the list-file fallback.

The API answers are synthetic samples built from the published schema (see each fixture's _note), because no
entitled key was available. Unit tests never call the live API.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from app.connectors.adapters.engine import JournalIdentity
from app.connectors.apis import clarivate
from app.connectors.indexing import run_indexing_checks
from app.connectors.lists import load_list_file
from app.core.i18n import has_key, t
from app.core.yaml_config import ConfigBundle
from app.models.db import new_session
from tests.connector_fakes import API, FakeWeb, Reply, fake_settings, make_client, standard_web

HOST = "api.clarivate.com"
PREFIX = "/apis/wos-journals/v1"
KEY = "test-clarivate-key"


@pytest.fixture
def db() -> Iterator[Session]:
    s = new_session()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _file(name: str) -> Reply:
    return Reply(200, (API / name).read_bytes(), "application/json")


def clarivate_web(search: str = "clarivate_journals_q_1234-5679.json") -> FakeWeb:
    """The standard fake web plus the Clarivate API for the made-up Journal of Example Studies."""
    web = standard_web()

    def journals(request: httpx.Request) -> Reply:
        if request.headers.get("X-ApiKey") != KEY:
            return Reply(401, '{"error_description": "The access token is missing", "error": "invalid_request"}',
                         "application/json")  # fmt: skip
        q = request.url.params.get("q", "")
        return _file(search) if q in ("1234-5679", "2049-3630") else Reply(
            200, '{"metadata": {"total": 0, "page": 1, "limit": 10}, "hits": []}', "application/json")  # fmt: skip

    web.routes[(HOST, f"{PREFIX}/journals")] = journals
    for jid in ("J_EXAMPLE_STUD", "J_EXAMPLE_STUD_X"):
        web.routes[(HOST, f"{PREFIX}/journals/{jid}")] = _file(f"clarivate_journal_{jid}.json")
    return web


def example(issn: str = "1234-5679", eissn: str | None = "2049-3630") -> JournalIdentity:
    return JournalIdentity(title="Journal of Example Studies", publisher="Example Press", issn_print=issn,
                           issn_online=eissn, homepage_url=None)  # fmt: skip


def wos_check(rep: object) -> dict:
    return next(c for c in rep.checks if c["index"] == "wos")  # type: ignore[attr-defined]


def test_listed_by_issn_with_editions_source_and_date(config: ConfigBundle, db: Session) -> None:
    web = clarivate_web()
    settings = fake_settings(clarivate_api_key=KEY)
    rep = run_indexing_checks(db, make_client(web, config, settings), settings, config, example(), None, None, None)
    wos = wos_check(rep)
    assert wos["status"] == "listed"
    assert wos["editions"] == ["SCIE", "SSCI"]  # fixed order, from the journal record
    assert wos["source"] == "Clarivate Web of Science Journals API: SCIE, SSCI"
    assert wos["retrieved_at"] and wos["details"]["journal_id"] == "J_EXAMPLE_STUD"
    calls = web.hits(HOST)
    assert calls and all(r.headers.get("X-ApiKey") == KEY for r in calls)
    # The hit whose matched value is the ISSN is checked first, so the look-alike record is never fetched.
    assert not web.hits(HOST, f"{PREFIX}/journals/J_EXAMPLE_STUD_X")
    assert not rep.metrics  # coverage only: no metric is invented from the API


def test_similar_name_with_another_issn_is_not_coverage(config: ConfigBundle, db: Session) -> None:
    web = clarivate_web(search="clarivate_journals_q_clone_only.json")
    settings = fake_settings(clarivate_api_key=KEY)
    rep = run_indexing_checks(db, make_client(web, config, settings), settings, config, example(), None, None, None)
    wos = wos_check(rep)
    assert wos["status"] == "not_listed"
    assert wos["source"] == clarivate.SOURCE and wos["retrieved_at"]
    assert web.hits(HOST, f"{PREFIX}/journals/J_EXAMPLE_STUD_X")  # the look-alike was checked and refused


def test_unknown_issn_is_not_listed(config: ConfigBundle, db: Session) -> None:
    settings = fake_settings(clarivate_api_key=KEY)
    client = make_client(clarivate_web(), config, settings)
    res = clarivate.journal_coverage(client, settings, "1111-1119")
    assert res["status"] == "not_listed" and res["retrieved_at"]


def test_no_key_means_not_checked_and_no_call(config: ConfigBundle, db: Session) -> None:
    web = clarivate_web()
    settings = fake_settings()
    rep = run_indexing_checks(db, make_client(web, config, settings), settings, config, example(), None, None, None)
    wos = wos_check(rep)
    assert wos["status"] == "not_checked" and wos["reason"] == "no_list_file"
    assert not web.hits(HOST)


def test_refused_key_is_an_error_not_a_guess(config: ConfigBundle, db: Session) -> None:
    settings = fake_settings(clarivate_api_key="wrong-key")
    client = make_client(clarivate_web(), config, settings)
    rep = run_indexing_checks(db, client, settings, config, example(), None, None, None)
    wos = wos_check(rep)
    assert wos["status"] == "error" and wos["reason"] == "key_rejected"


def test_refused_key_falls_back_to_the_list_file(config: ConfigBundle, db: Session, tmp_path: Path) -> None:
    mjl = tmp_path / "mjl.csv"
    mjl.write_text("Journal title,ISSN,eISSN,Web of Science Core Collection\n"
                   "Journal of Example Studies,1234-5679,2049-3630,Social Sciences Citation Index\n",
                   encoding="utf-8")  # fmt: skip
    load_list_file(db, config, "wos_mjl", mjl, loaded_by=None)
    settings = fake_settings(clarivate_api_key="wrong-key")
    client = make_client(clarivate_web(), config, settings)
    wos = wos_check(run_indexing_checks(db, client, settings, config, example(), None, None, None))
    assert wos["status"] == "listed" and wos["source"].startswith("Master Journal List file")
    assert wos["reason"] == "clarivate_api_failed" and wos["api_reason"] == "key_rejected"


def test_rate_limit_is_retried_then_reported(config: ConfigBundle) -> None:
    web = FakeWeb()
    web.routes[(HOST, f"{PREFIX}/journals")] = Reply(429, '{"error": "too many"}', "application/json")
    settings = fake_settings(clarivate_api_key=KEY)
    res = clarivate.journal_coverage(make_client(web, config, settings), settings, "1234-5679")
    assert res["status"] == "error" and res["reason"] == "rate_limited"
    assert len(web.hits(HOST)) == 4  # first try and three retries with backoff


@pytest.mark.parametrize("reason", ["key_rejected", "rate_limited", "timeout", "clarivate_api_failed"])
@pytest.mark.parametrize("lang", ["en", "ms"])
def test_reasons_have_messages(reason: str, lang: str) -> None:
    assert has_key(f"indexing.reason.{reason}", lang)
    assert t(f"indexing.reason.{reason}", lang) != f"indexing.reason.{reason}"
