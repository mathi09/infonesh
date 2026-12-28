"""Phase 5: annotated .docx, report exports, the pre-submission checklist and version comparison."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pypdfium2
import pytest
from docx import Document
from docx.oxml.ns import qn
from fastapi.testclient import TestClient

from app.main import create_app
from app.models.db import new_session
from app.models.issue import Issue, Location, Severity
from app.models.orm import RunTarget
from app.reports.annotated_docx import CommentSpec, annotate_docx, body_paragraph_elements
from app.reports.versions import match_issues
from app.workers.retention import strip_checklist_text
from tests.ai_fakes import FakeAIProvider
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.test_api import create_profile, start_run, upload

PDFS = Path(__file__).resolve().parent / "fixtures" / "pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture(scope="module")
def two_journal_run(client: TestClient) -> dict[str, Any]:
    ms = upload(client, "m1_quant_en")
    pa, pb = create_profile(client, "journal_a"), create_profile(client, "journal_b")
    r = start_run(client, ms["id"], [pa, pb])
    assert r.status_code == 200, r.text
    return {"manuscript": ms, "run": r.json(), "profiles": [pa, pb]}


# ---------------------------------------------------------------------------------------------------------------
# Word comments


def _docx(paragraphs: list[list[str]]) -> bytes:
    """A small document; each paragraph is given as its runs, so a quote can cross run boundaries."""
    doc = Document()
    for runs in paragraphs:
        p = doc.add_paragraph()
        for text in runs:
            p.add_run(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _commented_text(doc: Any) -> dict[str, str]:
    """Comment id -> the document text between its range start and end."""
    out: dict[str, str] = {}
    body = doc.element.body
    for start in body.iter(qn("w:commentRangeStart")):
        cid = start.get(qn("w:id"))
        texts, on = [], False
        for el in body.iter():
            if el.tag == qn("w:commentRangeStart") and el.get(qn("w:id")) == cid:
                on = True
            elif el.tag == qn("w:commentRangeEnd") and el.get(qn("w:id")) == cid:
                break
            elif on and el.tag == qn("w:t"):
                texts.append(el.text or "")
        out[cid] = "".join(texts)
    return out


def _body_text(doc: Any) -> list[str]:
    return [p.text for p in doc.paragraphs]


def test_comment_is_anchored_at_the_quote_and_the_text_is_unchanged() -> None:
    original = _docx([["Title of the paper"], ["The final sample was n = ", "348 owner-managers", " in Kedah."]])
    sentence = "The final sample was n = 348 owner-managers in Kedah."
    start = sentence.index("n = 348")
    data, counts = annotate_docx(
        original, [CommentSpec(1, start, start + len("n = 348"), "Sample size differs from the abstract.")],
        [], author="Readiness Checker", initials="RC", general_title="General",
    )  # fmt: skip
    assert counts == {"anchored": 1, "general": 0}
    doc = Document(io.BytesIO(data))
    assert _body_text(doc) == _body_text(Document(io.BytesIO(original)))
    comments = list(doc.comments)
    assert len(comments) == 1 and comments[0].author == "Readiness Checker"
    assert "Sample size differs" in comments[0].text
    assert list(_commented_text(doc).values()) == ["n = 348"]


def test_unlocated_findings_go_into_one_general_comment() -> None:
    original = _docx([["Title"], ["Body text of the manuscript."]])
    data, counts = annotate_docx(
        original, [CommentSpec(99, 0, 4, "Out of range")], ["A finding with no place"],
        author="RC", initials="RC", general_title="Findings without a location",
    )  # fmt: skip
    assert counts == {"anchored": 0, "general": 2}
    doc = Document(io.BytesIO(data))
    comments = list(doc.comments)
    assert len(comments) == 1
    text = comments[0].text
    assert text.startswith("Findings without a location") and "Out of range" in text and "A finding with no place" in text


def test_existing_comments_are_kept() -> None:
    doc = Document()
    p = doc.add_paragraph()
    run = p.add_run("A sentence a co-author already commented on.")
    doc.add_comment(run, text="Co-author note", author="Co-author", initials="CA")
    buf = io.BytesIO()
    doc.save(buf)
    data, counts = annotate_docx(
        buf.getvalue(), [CommentSpec(0, 2, 10, "New finding")], [], author="RC", initials="RC", general_title="G"
    )
    texts = sorted(c.text for c in Document(io.BytesIO(data)).comments)
    assert counts["anchored"] == 1 and texts == ["Co-author note", "New finding"]


def test_paragraph_numbering_matches_the_parser() -> None:
    """Comments are placed by the parser's paragraph index, which counts table cells in document order."""
    from app.parsing.docx_reader import read_docx

    data = build_one(load_spec("m1_quant_en"), planted=True)
    content = read_docx(data)
    elements = body_paragraph_elements(Document(io.BytesIO(data)))
    body = [p for p in content.paragraphs if p.part == "body"]
    assert max(p.index for p in body) < len(elements)  # empty paragraphs keep their number but are not parsed
    for p in body:
        texts = "".join(t.text or "" for t in elements[p.index].iter(qn("w:t")))
        assert " ".join(texts.split()) == " ".join(p.text.split())


def test_annotated_docx_from_a_review(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    run = two_journal_run["run"]
    target = run["journals"][0]["target_id"]
    r = client.get(f"/api/runs/{run['id']}/annotated.docx", params={"target_id": target})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == DOCX
    anchored, general = int(r.headers["X-Comments-Anchored"]), int(r.headers["X-Comments-General"])
    assert anchored >= 10
    doc = Document(io.BytesIO(r.content))
    assert len(list(doc.comments)) == anchored + (1 if general else 0)
    original = build_one(load_spec("m1_quant_en"), planted=True)
    assert _body_text(doc) == _body_text(Document(io.BytesIO(original)))
    # Every anchored comment covers text from the manuscript; the planted sample-size mismatch is among them.
    report = client.get(f"/api/runs/{run['id']}/report", params={"target_id": target}).json()
    quotes = {i["location"]["quote"] for i in report["issues"] if i["location"].get("quote")}
    covered = set(_commented_text(doc).values())
    assert covered & quotes


def test_annotated_docx_needs_a_word_file_and_the_manuscript(client: TestClient) -> None:
    data = (PDFS / "m1_quant_en_planted.pdf").read_bytes()
    ms = client.post("/api/manuscripts", files={"file": ("paper.pdf", data, "application/pdf")}).json()
    pa = create_profile(client, "journal_a")
    run = start_run(client, ms["id"], [pa]).json()
    r = client.get(f"/api/runs/{run['id']}/annotated.docx")
    assert r.status_code == 409 and r.json()["detail"]["message_key"] == "export.docx_only"

    ms2 = upload(client, "m2_conceptual_en")
    run2 = start_run(client, ms2["id"], [pa], article_type="conceptual").json()
    assert client.delete(f"/api/manuscripts/{ms2['id']}").status_code == 200
    r = client.get(f"/api/runs/{run2['id']}/annotated.docx")
    assert r.status_code == 410 and r.json()["detail"]["message_key"] == "export.manuscript_deleted"
    # The report exports still work after Delete now: they carry no manuscript text.
    assert client.get(f"/api/runs/{run2['id']}/report.pdf").status_code == 200


# ---------------------------------------------------------------------------------------------------------------
# Report as .docx and .pdf


def _pdf_text(data: bytes) -> str:
    pdf = pypdfium2.PdfDocument(data)
    return "\n".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))


def _docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.extend(c.text for c in row.cells)
    return "\n".join(parts)


@pytest.mark.parametrize(
    ("lang", "title", "comparison"),
    [
        ("en", "Submission Readiness Report", "Journal comparison"),
        ("ms", "Laporan Kesediaan Penyerahan", "Perbandingan jurnal"),
    ],
)
def test_report_exports_in_both_languages(
    client: TestClient, two_journal_run: dict[str, Any], lang: str, title: str, comparison: str
) -> None:
    run = two_journal_run["run"]
    target = run["journals"][1]["target_id"]
    params = {"target_id": target, "lang": lang}
    d = client.get(f"/api/runs/{run['id']}/report.docx", params=params)
    p = client.get(f"/api/runs/{run['id']}/report.pdf", params=params)
    assert d.status_code == 200 and p.status_code == 200
    assert p.content.startswith(b"%PDF") and p.headers["content-type"] == "application/pdf"
    assert "attachment" in d.headers["content-disposition"]
    for text in (_docx_text(d.content), _pdf_text(p.content)):
        assert title in text and comparison in text
        assert "Asian Journal of Test Digital Entrepreneurship" in text
        assert "iThenticate" in text  # the integrity notice is in every export
    # The Word report carries no author name in its properties.
    assert Document(io.BytesIO(d.content)).core_properties.author == ""


def test_report_export_errors(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    run = two_journal_run["run"]
    r = client.get(f"/api/runs/{run['id']}/report.pdf", params={"lang": "xx"})
    assert r.status_code == 422
    r = client.get(f"/api/runs/{run['id']}/report.docx", params={"target_id": "nope"})
    assert r.status_code == 404
    assert client.get("/api/runs/does-not-exist/report.pdf").status_code == 404


def test_report_export_includes_the_ai_review(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    provider = FakeAIProvider()
    monkeypatch.setattr("app.workers.ai_stage.get_provider", lambda: provider)
    ms = upload(client, "m1_quant_en")
    run = start_run(client, ms["id"], [create_profile(client, "journal_a")]).json()
    for lang, label, gt in (
        ("en", "Simulated review for self-assessment. Not a prediction of the editor's decision.", "Golden Thread"),
        ("ms", "Semakan simulasi untuk penilaian kendiri. Bukan ramalan keputusan editor.", "Golden Thread"),
    ):
        text = _docx_text(client.get(f"/api/runs/{run['id']}/report.docx", params={"lang": lang}).content)
        assert label in text and gt in text
        pdf = _pdf_text(client.get(f"/api/runs/{run['id']}/report.pdf", params={"lang": lang}).content)
        assert label.split(".")[0] in pdf.replace("\r", "").replace("\n", " ")


# ---------------------------------------------------------------------------------------------------------------
# Pre-submission checklist


def test_checklist_detects_items_and_keeps_ticks(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    run = two_journal_run["run"]
    target = run["journals"][0]["target_id"]
    report = client.get(f"/api/runs/{run['id']}/report", params={"target_id": target}).json()
    checklist = report["checklist"]
    assert checklist["available"] is True
    items = {i["id"]: i for i in checklist["items"]}
    assert list(items) == ["cover_letter", "suggested_reviewers", "orcid", "credit", "data_availability",
                           "ai_disclosure", "figure_permissions"]  # fmt: skip
    assert items["data_availability"]["status"] == "found" and items["data_availability"]["quote"]
    assert items["credit"]["status"] == "not_found"
    assert items["orcid"]["status"] == "not_found"
    # Suggested reviewers are guidance only: the system never proposes names.
    assert not items["suggested_reviewers"].get("points")

    r = client.patch(f"/api/runs/{run['id']}/checklist", json={"target_id": target, "item": "orcid", "done": True,
                                                              "note": "  Added for both authors  "})  # fmt: skip
    assert r.status_code == 200 and r.json()["note"] == "Added for both authors"
    again = client.get(f"/api/runs/{run['id']}/report", params={"target_id": target}).json()
    orcid = next(i for i in again["checklist"]["items"] if i["id"] == "orcid")
    assert orcid["done"] is True and orcid["note"] == "Added for both authors"
    # The other journal's checklist is separate.
    other = client.get(f"/api/runs/{run['id']}/report", params={"target_id": run["journals"][1]["target_id"]}).json()
    assert next(i for i in other["checklist"]["items"] if i["id"] == "orcid")["done"] is False

    r = client.patch(f"/api/runs/{run['id']}/checklist", json={"target_id": target, "item": "nonsense", "done": True})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "checklist.unknown_item"


def test_checklist_in_malay(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    run = two_journal_run["run"]
    report = client.get(f"/api/runs/{run['id']}/report", params={"lang": "ms"}).json()
    assert report["checklist"]["title"] != client.get(f"/api/runs/{run['id']}/report").json()["checklist"]["title"]


def test_purge_removes_checklist_text() -> None:
    detected = {
        "version": 1,
        "items": {
            "data_availability": {"found": True, "par_index": 40, "quote": "Data are available on request"},
            "figure_permissions": {"found": True, "items": [{"label": "Figure 1", "quote": "Adapted from Tornatzky"}]},
        },
    }
    stripped = strip_checklist_text(detected)
    assert "quote" not in stripped["items"]["data_availability"]
    assert stripped["items"]["data_availability"]["found"] is True
    assert "items" not in stripped["items"]["figure_permissions"]
    assert stripped["items"]["figure_permissions"]["reused_count"] == 1


def test_purged_review_keeps_ticks_but_drops_notes(client: TestClient) -> None:
    from datetime import timedelta

    from app.models.orm import ManuscriptRecord, utcnow
    from app.workers.retention import purge_expired

    ms = upload(client, "m4_slr_en")
    run = start_run(client, ms["id"], [create_profile(client, "journal_a")], article_type="systematic_review").json()
    target = run["journals"][0]["target_id"]
    client.patch(f"/api/runs/{run['id']}/checklist", json={"target_id": target, "item": "credit", "done": True,
                                                         "note": "Private note"})  # fmt: skip
    with new_session() as db:
        db.get(ManuscriptRecord, ms["id"]).expires_at = utcnow() - timedelta(days=1)
        db.commit()
    assert purge_expired() >= 1
    with new_session() as db:
        tg = db.get(RunTarget, target)
        assert tg.checklist_state == {"credit": {"done": True}}
    report = client.get(f"/api/runs/{run['id']}/report").json()
    # The checklist still shows what was found and what was ticked, without any manuscript text or notes.
    items = {i["id"]: i for i in report["checklist"]["items"]}
    assert report["checklist"]["available"] is True
    assert items["credit"]["done"] is True and not items["credit"]["note"]
    assert not any(i.get("quote") for i in items.values())


# ---------------------------------------------------------------------------------------------------------------
# Version comparison


def _issue(rule: str, quote: str | None = None, section: str | None = None, **params: Any) -> Issue:
    return Issue(module=rule.split(".")[0], rule_code=rule, severity=Severity.MAJOR, message_key="x",
                 location=Location(quote=quote, section=section), params=params)  # fmt: skip


def test_match_issues() -> None:
    same = _issue("A10.n_mismatch", "n = 348 owner-managers")
    edited = _issue("A09.undefined", "The TOE framework explains adoption by small firms")
    no_quote = _issue("A04.declaration_missing.funding", section="back_matter")
    fixed = _issue("A05.uncited", "Smith (2020)")
    earlier = [same, edited, no_quote, fixed]
    later = [
        _issue("A10.n_mismatch", "n = 348 owner-managers"),
        _issue("A09.undefined", "The TOE framework explains adoption by smaller firms"),
        _issue("A04.declaration_missing.funding", section="back_matter"),
        _issue("A12.stock_phrase", "plays a pivotal role"),
    ]
    pairs, gone, added = match_issues(earlier, later, quote_similarity=85)
    assert {a.rule_code for a, _ in pairs} == {"A10.n_mismatch", "A09.undefined", "A04.declaration_missing.funding"}
    assert [i.rule_code for i in gone] == ["A05.uncited"]
    assert [i.rule_code for i in added] == ["A12.stock_phrase"]
    # A different rule with the same quote is never paired.
    pairs, gone, added = match_issues([_issue("A09.undefined", "same words here")], [_issue("A12.x", "same words here")])
    assert not pairs and len(gone) == 1 and len(added) == 1


def test_version_comparison(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    first = two_journal_run["run"]
    pa, pb = two_journal_run["profiles"]
    v2 = upload(client, "m1_quant_en", planted=False, version_of=two_journal_run["manuscript"]["id"])
    second = start_run(client, v2["id"], [pa, pb]).json()
    assert second["previous_run_id"] == first["id"] and second["manuscript_version_no"] == 2
    r = client.get("/api/versions/compare", params={"earlier": first["id"], "later": second["id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["journals"]) == 2
    for j in body["journals"]:
        assert j["score"]["after"] > j["score"]["before"] and j["score"]["direction"] == "up"
        assert len(j["fixed"]) > 10
        assert all(i["rule_code"] for i in j["fixed"] + j["still_open"] + j["new"])
        assert j["summary"].startswith("Fixed: ")
    by_name = {j["journal_name"]: j for j in body["journals"]}
    # Journal B asks for numbered citations and US spelling, which the clean version still does not meet.
    still_b = {
        i["rule_code"]
        for i in by_name["Asian Journal of Test Digital Entrepreneurship (fictional test journal)"]["still_open"]
    }
    assert "A06.citation_type_mismatch" in still_b
    groups = client.get("/api/versions").json()
    group = next(g for g in groups if g["version_group_id"] == v2["version_group_id"])
    assert [v["version_no"] for v in group["versions"]] == [1, 2]


def test_version_comparison_errors(client: TestClient, two_journal_run: dict[str, Any]) -> None:
    run = two_journal_run["run"]
    r = client.get("/api/versions/compare", params={"earlier": run["id"], "later": run["id"]})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "versions.same_review"
    ms = upload(client, "m2_conceptual_en")
    other = start_run(client, ms["id"], [create_profile(client, "journal_c")], article_type="conceptual").json()
    r = client.get("/api/versions/compare", params={"earlier": run["id"], "later": other["id"]})
    assert r.status_code == 422 and r.json()["detail"]["message_key"] == "versions.no_common_journal"
    assert client.get("/api/versions/compare", params={"earlier": run["id"], "later": "missing"}).status_code == 404
