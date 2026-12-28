"""Journal Connector, offline: polite fetching, search, retrieval, adapters, crawler, refusals, indexing lists."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.connectors import search as journal_search
from app.connectors.adapter_check import check_adapters
from app.connectors.adapters.engine import JournalIdentity, find_adapter, load_adapters
from app.connectors.crawler import LinkTerms, PageBudget, candidate_links, crawl
from app.connectors.extract import Link
from app.connectors.http import AccessStatus, LocalRateLimiter, classify_response
from app.connectors.indexing import registrable_domain, run_indexing_checks
from app.connectors.lists import ListFormatError, load_list_file, lookup, row_issns
from app.connectors.retrieval import retrieve
from app.core.yaml_config import ConfigBundle
from app.models.db import new_session
from tests.connector_fakes import CONTACT, FakeWeb, Reply, fake_settings, make_client, page, standard_web


@pytest.fixture
def db() -> Iterator[Session]:
    s = new_session()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def ident(title: str, publisher: str | None, issn: str, homepage: str | None, **kw: object) -> JournalIdentity:
    return JournalIdentity(title=title, publisher=publisher, issn_print=issn, homepage_url=homepage, **kw)  # type: ignore[arg-type]


# ---------------------------------------------------------------- polite client


def test_user_agent_names_system_and_contact(config: ConfigBundle) -> None:
    web = standard_web()
    client = make_client(web, config)
    client.get_page("https://link.springer.com/journal/11187/submission-guidelines")
    ua = web.requests[-1].headers["user-agent"]
    assert "ManuscriptReadinessChecker" in ua and CONTACT in ua


def test_no_contact_email_means_no_connector(config: ConfigBundle) -> None:
    from app.connectors.http import ConnectorNotConfigured

    with pytest.raises(ConnectorNotConfigured):
        make_client(FakeWeb(), config, fake_settings(contact_email=""))


def test_crossref_gets_mailto(config: ConfigBundle) -> None:
    web = standard_web()
    make_client(web, config).get_api("https://api.crossref.org/journals/0921-898X")
    assert web.requests[-1].url.params.get("mailto") == CONTACT


def test_rate_limit_one_request_per_second_per_host() -> None:
    now = [0.0]
    slept: list[float] = []

    def sleep(s: float) -> None:
        slept.append(s)
        now[0] += s

    lim = LocalRateLimiter(1.0, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        lim.wait("example.org")
    lim.wait("other.org")
    assert slept == [1.0, 1.0]  # third call waits again; a different host does not wait


def test_robots_txt_is_obeyed(config: ConfigBundle) -> None:
    web = standard_web()
    res = make_client(web, config).get_page(
        "https://www.tandfonline.com/action/authorSubmission?show=instructions&journalCode=ctas20"
    )
    assert res.status == AccessStatus.ROBOTS_DISALLOWED
    assert not web.hits("www.tandfonline.com", "/action")  # robots.txt only, never the page


@pytest.mark.parametrize("fixture", ["challenge_emerald_403.html", "challenge_wiley_403.html"])
def test_bot_challenge_is_recognised_and_not_retried(config: ConfigBundle, fixture: str) -> None:
    web = FakeWeb()
    web.add("https://publisher.example/guide", Reply(403, page(fixture)))
    res = make_client(web, config).get_page("https://publisher.example/guide")
    assert res.status in (AccessStatus.BOT_CHALLENGE, AccessStatus.BLOCKED)
    assert res.status.stops_journal and res.body == b""
    assert len(web.hits("publisher.example", "/guide")) == 1


def test_challenge_page_with_http_200_is_still_a_challenge(config: ConfigBundle) -> None:
    html = page("challenge_emerald_403.html")
    status, _ = classify_response(200, "https://x.example/", "text/html", html, config.get_path("connector:block_markers"))
    assert status in (AccessStatus.BOT_CHALLENGE, AccessStatus.CAPTCHA)


def test_ieee_page_with_passive_bot_script_is_not_a_challenge(config: ConfigBundle) -> None:
    html = page("ieee_authorcenter_200_with_bot_script.html")
    status, _ = classify_response(200, "https://x.example/", "text/html", html, config.get_path("connector:block_markers"))
    assert status == AccessStatus.OK


def test_login_wall(config: ConfigBundle) -> None:
    web = FakeWeb()
    web.add(
        "https://journal.example/login", Reply(body="<html><title>Log in</title><form><input type=password></form></html>")
    )
    web.add("https://journal.example/guide", Reply(302, location="https://journal.example/login"))
    assert make_client(web, config).get_page("https://journal.example/guide").status == AccessStatus.LOGIN_WALL


# ---------------------------------------------------------------- search and identification


def test_search_by_issn_merges_sources(config: ConfigBundle, db: Session) -> None:
    out = journal_search.search(make_client(standard_web(), config), db, "0921-898X")
    assert out["issn_query"] == "0921-898X"
    [c] = out["candidates"]
    assert c["title"] == "Small Business Economics"
    assert set(c["sources"]) == {"crossref", "openalex"}
    assert "0921-898X" in c["issns"] and c["homepage_url"]


def test_search_by_title_lists_every_candidate(config: ConfigBundle, db: Session) -> None:
    out = journal_search.search(make_client(standard_web(), config), db, "Technovation")
    titles = [c["title"] for c in out["candidates"]]
    assert titles[0] == "Technovation"  # exact title first
    assert len(titles) >= 3  # OpenAlex and Crossref results are all shown, never silently dropped


def test_similar_names_force_a_choice() -> None:
    recs = [
        {"title": "Journal of Business Research", "issns": ["0148-2963"], "source": "openalex", "publisher": "Elsevier"},
        {"title": "Journal of Business Researches", "issns": ["1234-5679"], "source": "openalex", "publisher": "Unknown"},
    ]
    cands = journal_search._flag(journal_search._merge(recs), "Journal of Business Research")
    assert all("similar_names" in c["warnings"] for c in cands)


def test_search_results_are_cached(config: ConfigBundle, db: Session) -> None:
    web = standard_web()
    client = make_client(web, config)
    journal_search.search(client, db, "1462-6004")
    n = len(web.requests)
    journal_search.search(client, db, "1462-6004")
    assert len(web.requests) == n


# ---------------------------------------------------------------- adapters and retrieval


def test_adapter_choice(config: ConfigBundle) -> None:
    adapters = load_adapters(config["publishers"])
    pick = lambda **kw: find_adapter(adapters, JournalIdentity(title="x", **kw))  # noqa: E731
    assert pick(publisher="Springer Science+Business Media").id == "springer_nature"
    assert pick(publisher="Emerald Publishing Limited").id == "emerald"
    assert pick(publisher="Multidisciplinary Digital Publishing Institute").id == "mdpi"
    assert (
        pick(publisher="Universiti Utara Malaysia", homepage_url="https://e-journal.uum.edu.my/index.php/ijms").id == "ojs"
    )
    assert pick(publisher="University of Malaya", is_ojs=True).id == "ojs"
    assert pick(publisher="Unknown Press", homepage_url="https://unknown.example") is None


def test_retrieve_springer(config: ConfigBundle, db: Session) -> None:
    j = ident("Small Business Economics", "Springer Science+Business Media", "0921-898X",
              "http://www.springer.com/business+%26+management/business+for+professionals/journal/11187")  # fmt: skip
    res = retrieve(db, make_client(standard_web(), config), config, j, None, None)
    assert res.adapter_id == "springer_nature"
    assert res.outcome == "connected"
    types = {p.row.page_type for p in res.usable}
    assert {"author_guidelines", "aims_scope"} <= types
    gp = next(p for p in res.usable if p.row.page_type == "author_guidelines")
    assert gp.row.content_hash and gp.row.retrieved_at and gp.row.found_by == "adapter:springer_nature"


def test_retrieve_mdpi(config: ConfigBundle, db: Session) -> None:
    j = ident("Sustainability", "Multidisciplinary Digital Publishing Institute", "2071-1050",
              "http://www.mdpi.com/journal/sustainability")  # fmt: skip
    res = retrieve(db, make_client(standard_web(), config), config, j, None, None)
    assert res.outcome == "connected" and res.adapter_id == "mdpi"


def test_retrieve_ojs_follows_redirect_to_base(config: ConfigBundle, db: Session) -> None:
    j = ident("Malaysian Journal of Library & Information Science", "University of Malaya", "1394-6234",
              "http://mjlis.um.edu.my", is_ojs=True)  # fmt: skip
    res = retrieve(db, make_client(standard_web(), config), config, j, None, None)
    assert res.adapter_id == "ojs"
    assert res.outcome == "connected"
    gp = next(p for p in res.usable if p.row.page_type == "author_guidelines")
    assert gp.row.url.endswith("/index.php/MJLIS/about/submissions")


def test_bot_challenge_stops_and_offers_manual_route(config: ConfigBundle, db: Session) -> None:
    web = standard_web()
    j = ident("Journal of Small Business and Enterprise Development", "Emerald Publishing Limited", "1462-6004",
              "http://www.emeraldinsight.com/1462-6004.htm")  # fmt: skip
    res = retrieve(db, make_client(web, config), config, j, None, None)
    assert res.outcome == "not_accessible"
    assert "emerald.com" in res.blocked_sites
    assert len(web.hits("www.emerald.com", "/insight")) == 1  # stopped at the first refusal, no retry


def test_robots_disallow_stops_taylor_francis(config: ConfigBundle, db: Session) -> None:
    web = standard_web()
    j = ident("Technology Analysis and Strategic Management", "Taylor & Francis", "0953-7325",
              "https://www.tandfonline.com/toc/ctas20/current")  # fmt: skip
    res = retrieve(db, make_client(web, config), config, j, None, None)
    assert res.outcome == "not_accessible"
    assert not web.hits("www.tandfonline.com", "/action/authorSubmission")


def test_doaj_links_are_tried_first(config: ConfigBundle, db: Session) -> None:
    web = standard_web()
    j = ident("PLOS ONE", "Public Library of Science", "1932-6203", None)
    res = retrieve(db, make_client(web, config), config, j, None, None)
    assert res.doaj_record is not None
    tried = [p.row.url for p in res.pages]
    assert tried and all(p.row.found_by in ("doaj", "crawler", "linked") for p in res.pages)
    assert res.doaj_record["author_instructions_url"] in tried


# ---------------------------------------------------------------- crawler


def _links(*pairs: tuple[str, str]) -> list[Link]:
    return [Link(url=u, text=t) for u, t in pairs]


def test_crawler_link_terms_english_and_malay(config: ConfigBundle) -> None:
    terms = LinkTerms.from_config(config)
    links = _links(
        ("https://j.example/guide", "Guide for Authors"),
        ("https://j.example/panduan", "Panduan Penulis"),
        ("https://j.example/scope", "Aims and Scope"),
        ("https://other.example/guide", "Author Guidelines"),
        ("https://j.example/template.docx", "Templat manuskrip"),
        ("https://j.example/news", "Latest news"),
    )
    cands = candidate_links(links, "https://j.example/", terms, 1, {"j.example"})
    by_url = {c.url: c for c in cands}
    assert by_url["https://j.example/guide"].page_type == "author_guidelines"
    assert by_url["https://j.example/panduan"].page_type == "author_guidelines"
    assert by_url["https://j.example/scope"].page_type == "aims_scope"
    assert by_url["https://j.example/template.docx"].is_document
    assert "https://other.example/guide" not in by_url  # same site only
    assert "https://j.example/news" not in by_url


def test_crawler_respects_depth_and_page_limits(config: ConfigBundle) -> None:
    terms = LinkTerms.from_config(config)
    fetched: list[str] = []
    budget = PageBudget(15)

    def fetch(step):  # type: ignore[no-untyped-def]
        if not budget.take(step.url):
            return False, []
        fetched.append(step.url)
        n = len(fetched)
        # every page links to 30 more "author guidelines" pages, one level deeper
        return True, _links(*[(f"https://j.example/p{n}-{i}", "Author guidelines") for i in range(30)])

    crawl(["https://j.example/"], fetch, terms, budget, max_depth=2, max_documents=4, allowed_sites={"j.example"})
    assert len(fetched) == 15  # the page budget
    assert all(u.count("-") <= 1 for u in fetched)  # never deeper than two links from the homepage


# ---------------------------------------------------------------- check-adapters (offline)


def test_check_adapters_reports_works_blocked_and_layout_change(config: ConfigBundle) -> None:
    web = standard_web()
    web.add(
        "https://www.mdpi.com/journal/sustainability/instructions",
        Reply(body="<html><title>Moved</title><p>We redesigned this page.</p></html>"),
    )
    web.add(
        "https://www.sciencedirect.com/journal/technovation/publish/guide-for-authors",
        Reply(403, page("challenge_emerald_403.html")),
    )
    web.add("https://journals.sagepub.com/author-instructions/ISB", Reply(403, "<html><title>Forbidden</title></html>"))
    rows = {r["adapter"]: r for r in check_adapters(make_client(web, config), config)}
    assert rows["springer_nature"]["result"] == "works"
    assert rows["ojs"]["result"] == "works"
    assert rows["mdpi"] == rows["mdpi"] | {"result": "broke", "why": "layout_change"}
    assert rows["elsevier"]["result"] == "broke" and rows["elsevier"]["why"] in ("bot_challenge", "blocked")
    assert rows["sage"]["why"] == "blocked"
    assert rows["taylor_francis"]["why"] == "robots_disallowed"
    assert rows["ieee"] == rows["ieee"] | {"result": "not_checked", "why": "browser_not_available"}


# ---------------------------------------------------------------- indexing lists and legitimacy


def test_row_issns() -> None:
    assert row_issns("15424863, 00079235") == ["1542-4863", "0007-9235"]
    assert row_issns("0921-898X") == ["0921-898X"]


def _sjr_file(tmp: Path) -> Path:
    p = tmp / "scimagojr 2025.csv"
    p.write_text(
        "Rank;Sourceid;Title;Type;Issn;SJR;SJR Best Quartile;H index\n"
        '1;123;"Small Business Economics";journal;"15730913, 0921898X";"3,100";Q1;150\n'
        '2;456;"Some Other Journal";journal;"12345679";"0,500";Q3;10\n',
        encoding="utf-8",
    )
    return p


def test_load_sjr_file_and_lookup(config: ConfigBundle, db: Session, tmp_path: Path) -> None:
    lst = load_list_file(db, config, "sjr", _sjr_file(tmp_path), loaded_by=None, source_note="test")
    assert lst.row_count == 2
    found_list, entry = lookup(db, "sjr", ["0921-898X"])
    assert found_list is not None and entry is not None
    assert lookup(db, "sjr", ["0000-0000"])[1] is None


def test_list_without_issn_column_is_refused(config: ConfigBundle, db: Session, tmp_path: Path) -> None:
    p = tmp_path / "bad.csv"
    p.write_text("Name,Country\nA journal,MY\n", encoding="utf-8")
    with pytest.raises(ListFormatError):
        load_list_file(db, config, "sjr", p, loaded_by=None)


def test_indexing_not_checked_without_keys_or_files(config: ConfigBundle, db: Session) -> None:
    client = make_client(standard_web(), config)
    j = ident("Technovation", "Elsevier BV", "0166-4972", "https://www.journals.elsevier.com/technovation")
    rep = run_indexing_checks(db, client, fake_settings(), config, j, None, None, None)
    status = {c["index"]: c["status"] for c in rep.checks}
    assert status["scopus"] == "not_checked" and status["wos"] == "not_checked" and status["sjr"] == "not_checked"
    assert status["doaj"] == "not_listed"
    assert not rep.metrics  # nothing invented


def test_sjr_quartile_comes_with_source_and_date(config: ConfigBundle, db: Session, tmp_path: Path) -> None:
    load_list_file(db, config, "sjr", _sjr_file(tmp_path), loaded_by=None)
    client = make_client(standard_web(), config)
    j = ident("Small Business Economics", "Springer", "0921-898X", None)
    rep = run_indexing_checks(db, client, fake_settings(), config, j, None, None, None)
    sjr = next(c for c in rep.checks if c["index"] == "sjr")
    assert sjr["status"] == "listed" and sjr["source"] and sjr["retrieved_at"]
    quartile = next(m for m in rep.metrics if m["name"] == "quartile")
    assert quartile["value"] == "Q1" and quartile["source"] and quartile["retrieved_at"]


def test_hijack_warnings(config: ConfigBundle, db: Session) -> None:
    client = make_client(standard_web(), config)
    j = ident("Small Business Economics", "Springer", "0921-898X", None,
              official_homepages={"openalex": "https://link.springer.com/journal/11187"})  # fmt: skip
    rep = run_indexing_checks(
        db,
        client,
        fake_settings(),
        config,
        j,
        {"is_suspected_hijacked": True},
        None,
        "https://small-business-economics.example.net/",
    )
    keys = {w["key"] for w in rep.warnings}
    assert {"legit.openalex_suspected_hijacked", "legit.homepage_mismatch"} <= keys
    same = run_indexing_checks(db, client, fake_settings(), config, j, None, None, "https://www.springer.com/journal/11187")
    assert not same.warnings  # springer.com and link.springer.com belong to the same publisher


def test_registrable_domain() -> None:
    assert registrable_domain("https://e-journal.uum.edu.my/index.php/ijms") == "uum.edu.my"
    assert registrable_domain("https://link.springer.com/journal/1") == "springer.com"
