"""Basic PDF input: the same checks on the PDF of a manuscript, layout handling, metadata and refusals."""

from __future__ import annotations

import io
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.config import get_settings
from app.core.security import validate_upload
from app.core.upload_errors import UploadRejected
from app.core.yaml_config import ConfigBundle
from app.main import create_app
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.settings import ArticleType, CheckSettings
from app.parsing.parse import parse_manuscript
from app.parsing.pdf_reader import read_pdf
from app.reports.pdf_tools import PdfNote, annotate_pdf, clean_pdf
from app.workers.pipeline import review_manuscript
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.fixtures.pdf_builder import Page, PdfDoc, text_width
from tests.fixtures.run_fixture import load_profile
from tests.refs_fakes import fake_verification
from tests.test_api import create_profile, start_run

PDFS = Path(__file__).resolve().parent / "fixtures" / "pdf"
LOREM = (
    "The adoption of digital tools by small firms depends on the owner's view of their benefits and on the "
    "support that is available locally. Earlier studies found that training and peer examples matter more than price. "
)
# Word properties that LibreOffice does not copy into the PDF it saves.
DOCX_ONLY_PROPERTIES = {"company", "last_modified_by"}


def _review(ms: Manuscript, spec_id: str, config: ConfigBundle) -> list[Issue]:
    spec = load_spec(spec_id)
    settings = CheckSettings(
        article_type=ArticleType(spec.article_type),
        manuscript_language=ms.language,
        author_names=spec.author_names,
        current_year=2026,
        config=config,
    )
    settings.reference_verification = fake_verification(ms, config)
    return review_manuscript(ms, load_profile(spec.profile), settings)


def _keys(issues: list[Issue]) -> set[tuple[str, str, str]]:
    return {(i.rule_code, (i.location.quote or "")[:60], str(sorted(i.params.items()))) for i in issues}


@pytest.mark.parametrize(("spec_id", "planted"), [("m1_quant_en", True), ("m1_quant_en", False), ("m3_quant_ms", True)])
def test_pdf_gives_the_same_findings_as_the_docx(spec_id: str, planted: bool, config: ConfigBundle) -> None:
    name = f"{spec_id}_{'planted' if planted else 'clean'}"
    docx_ms = parse_manuscript(build_one(load_spec(spec_id), planted), config)
    pdf_ms = parse_manuscript((PDFS / f"{name}.pdf").read_bytes(), config)
    assert pdf_ms.source_format == "pdf" and docx_ms.source_format == "docx"
    assert [s.kind for s in pdf_ms.sections] == [s.kind for s in docx_ms.sections]
    assert [r.raw for r in pdf_ms.references] == [r.raw for r in docx_ms.references]
    assert len(pdf_ms.citations) == len(docx_ms.citations)
    assert pdf_ms.word_counts == docx_ms.word_counts
    assert pdf_ms.language == docx_ms.language
    from_docx = {
        k
        for k in _keys(_review(docx_ms, spec_id, config))
        if not (k[0] == "A13.metadata_identity" and any(f"'{f}'" in k[2] for f in DOCX_ONLY_PROPERTIES))
    }
    assert _keys(_review(pdf_ms, spec_id, config)) == from_docx


def test_pdf_tables_are_table_paragraphs(config: ConfigBundle) -> None:
    ms = parse_manuscript((PDFS / "m1_quant_en_planted.pdf").read_bytes(), config)
    assert len(ms.tables) == 2
    first = ms.paragraphs[ms.tables[0].first_par : ms.tables[0].last_par + 1]
    assert all(p.part == "table" and p.table_index == 0 for p in first)
    assert [p.text for p in first[:5]] == ["Construct", "Items", "Loadings", "Composite", "AVE"]
    tables = {ft.number: ft for ft in ms.figures_tables if ft.kind == "table"}
    assert tables[1].object_par is not None


# ---------------------------------------------------------------------------------------------------------------
# Layout, with PDFs drawn line by line


def _page_of_text(page: Page, n: int, y: float = 72.0) -> float:
    for k in range(3):
        y = page.paragraph(72, y, 450, f"Paragraph {n}.{k}. " + LOREM * 2, first_indent=24)
    return y


def _manuscript_pdf(line_numbers: bool = False) -> bytes:
    doc = PdfDoc(info={"Author": "Siti Aminah", "Title": "Draft"})
    for n in range(4):
        page = doc.new_page()
        page.text(72, 30, "Running head: DIGITAL TOOLS IN SMALL FIRMS", 9)
        page.text(290, 800, f"Page {n + 1} of 4", 9)
        y = 72.0
        if n == 0:
            page.text(72, y, "Digital Tools in Small Firms", 18, "F2")
            page.text(72, y + 40, "Introduction", 13, "F2")
            y += 62
        y = _page_of_text(page, n, y)
        if line_numbers:
            for i, yy in enumerate(range(72, int(y), 14)):
                page.text(40, yy, str(n * 60 + i + 1), 8)
    return doc.build()


def _paragraphs(data: bytes) -> list[str]:
    return [p.text for p in read_pdf(data).paragraphs]


def test_running_heads_and_page_numbers_are_removed() -> None:
    texts = _paragraphs(_manuscript_pdf())
    assert not any("Running head" in t or t.startswith("Page ") for t in texts)


def test_paragraphs_follow_first_line_indents_across_pages() -> None:
    texts = _paragraphs(_manuscript_pdf())
    body = [t for t in texts if t.startswith("Paragraph")]
    assert [t.split(".", 2)[0] + "." + t.split(".", 2)[1] for t in body] == [
        f"Paragraph {n}.{k}" for n in range(4) for k in range(3)
    ]
    assert all(t.endswith("matter more than price.") for t in body)


def test_margin_line_numbers_are_removed() -> None:
    assert _paragraphs(_manuscript_pdf(line_numbers=True)) == _paragraphs(_manuscript_pdf())


def test_title_and_headings_from_font_size(config: ConfigBundle) -> None:
    content = read_pdf(_manuscript_pdf())
    levels = {p.text: p.heading_level for p in content.paragraphs if p.heading_level is not None}
    assert levels == {"Digital Tools in Small Firms": 0, "Introduction": 1}
    ms = parse_manuscript(_manuscript_pdf(), config)
    assert ms.title == "Digital Tools in Small Firms"
    assert "introduction" in [s.kind for s in ms.sections]


def _detail_pdf() -> bytes:
    doc = PdfDoc()
    page = doc.new_page()
    y = 72.0
    # Hyphens at line ends: "manu-script" rejoins (the word is used elsewhere); "self-efficacy" keeps its hyphen.
    page.text(72, y, "The manuscript was read twice. Each item in the questionnaire about self-efficacy and the manu-")
    page.text(72, y + 14, "script quality was coded by two raters. The measure of the respondents' self-")
    page.text(72, y + 28, "efficacy was adapted from earlier work.")
    y += 56
    # A superscript note number directly after a word.
    page.text(72, y, "Adoption rose sharply")
    page.text(72 + text_width("Adoption rose sharply", 11) + 0.4, y - 3, "12", 7)
    page.text(72 + text_width("Adoption rose sharply", 11) + 12, y, "in 2020.")
    y += 28
    for item in ("• Training sessions for owners", "• Peer examples from the same sector"):
        page.text(72, y, item)
        y += 14
    y += 14
    # Hanging-indent references, with a page range broken after the dash.
    y = page.paragraph(
        72,
        y,
        450,
        "Rahman, A., & Lim, W. J. (2021). Digital readiness of small firms in northern Malaysia. Journal of Small "
        "Business Studies, 12(3), 45–67. https://doi.org/10.1234/jsbs.2021.045",
        hanging=24,
    )
    page.paragraph(
        72, y, 450, "Tan, K. (2019). Owner attitudes and cloud accounting. Asian Journal of Management.", hanging=24
    )
    page.image(72, 500, 200, 120)
    page.text(72, 630, "Figure 1. Research model")
    page.paragraph(72, 660, 450, "As Figure 1 shows, " + LOREM)
    return doc.build()


def test_words_split_by_a_hyphen_are_rejoined() -> None:
    text = _paragraphs(_detail_pdf())[0]
    assert "the manuscript quality was coded" in text
    assert "respondents' self-efficacy was adapted" in text


def test_superscripts_bullets_and_hanging_indents() -> None:
    content = read_pdf(_detail_pdf())
    pars = {p.text: p for p in content.paragraphs}
    note = pars["Adoption rose sharply12 in 2020."]
    assert [r.text for r in note.runs if r.superscript] == ["12"]
    assert pars["• Training sessions for owners"].is_list
    assert pars["• Peer examples from the same sector"].is_list
    refs = [t for t in pars if t.startswith(("Rahman", "Tan"))]
    assert len(refs) == 2
    assert "12(3), 45–67. https://doi.org/10.1234/jsbs.2021.045" in refs[0]


def test_images_become_figure_paragraphs(config: ConfigBundle) -> None:
    ms = parse_manuscript(_detail_pdf(), config)
    images = [p for p in ms.paragraphs if p.has_image]
    assert len(images) == 1
    figure = next(ft for ft in ms.figures_tables if ft.kind == "figure")
    assert figure.object_par == images[0].index


def test_two_column_pages_are_read_column_by_column() -> None:
    doc = PdfDoc()
    for n in range(2):
        page = doc.new_page()
        if n == 0:
            page.text(72, 60, "A Two Column Article About Small Firms And Their Use Of Digital Tools", 16, "F2")
        page.paragraph(72, 100, 220, f"LEFT{n} " + LOREM * 6)
        page.paragraph(320, 100, 220, f"RIGHT{n} " + LOREM * 6)
    texts = _paragraphs(doc.build())
    assert [t.split()[0] for t in texts] == ["A", "LEFT0", "RIGHT0", "LEFT1", "RIGHT1"]
    assert all(t.endswith("matter more than price.") for t in texts[1:])


# ---------------------------------------------------------------------------------------------------------------
# Metadata for the blind review check


def test_document_information_and_comment_authors(config: ConfigBundle) -> None:
    doc = PdfDoc(info={"Author": "Siti Aminah", "Title": "AI adoption draft", "Keywords": "MSME; AI"})
    page = doc.new_page()
    _page_of_text(page, 0)
    page.comment("Dr Rahim Yusof", "Please check this sentence.")
    ms = parse_manuscript(doc.build(), config)
    assert ms.properties.author == "Siti Aminah"
    assert ms.properties.title == "AI adoption draft"
    assert ms.properties.comment_authors == ["Dr Rahim Yusof"]


def test_xmp_creator_is_used_when_the_author_field_is_empty(config: ConfigBundle) -> None:
    doc = PdfDoc(xmp_creators=["Nur Aisyah Hamid"])
    _page_of_text(doc.new_page(), 0)
    assert parse_manuscript(doc.build(), config).properties.author == "Nur Aisyah Hamid"


def test_blind_review_uses_pdf_wording(config: ConfigBundle) -> None:
    ms = parse_manuscript((PDFS / "m1_quant_en_planted.pdf").read_bytes(), config)
    found = [i for i in _review(ms, "m1_quant_en", config) if i.rule_code == "A13.metadata_identity"]
    assert found and all(i.message_key == "A13.metadata_identity_pdf" for i in found)
    assert found[0].params == {"field": "author", "value": "Aminah Rahman"}


# ---------------------------------------------------------------------------------------------------------------
# Refusals


def _rejected(call: Callable[[], object]) -> str:
    with pytest.raises(UploadRejected) as exc:
        call()
    return exc.value.message_key


def test_refused_pdfs(config: ConfigBundle, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _rejected(lambda: validate_upload("a.pdf", (PDFS / "encrypted.pdf").read_bytes())) == "upload.pdf_encrypted"
    assert _rejected(lambda: validate_upload("a.pdf", b"%PDF-1.7 broken")) == "upload.not_a_pdf"
    assert _rejected(lambda: validate_upload("a.pdf", b"PK\x03\x04 a zip")) == "upload.not_a_pdf"
    scan = PdfDoc()
    scan.new_page().image(50, 50, 495, 700)
    validate_upload("scan.pdf", scan.build())  # opens fine; the missing text layer is found when it is read
    assert _rejected(lambda: parse_manuscript(scan.build(), config)) == "upload.pdf_no_text"
    two_pages = PdfDoc()
    _page_of_text(two_pages.new_page(), 0)
    _page_of_text(two_pages.new_page(), 1)
    monkeypatch.setattr(get_settings(), "max_pdf_pages", 1)
    assert _rejected(lambda: validate_upload("long.pdf", two_pages.build())) == "upload.pdf_too_many_pages"


# ---------------------------------------------------------------------------------------------------------------
# Upload through the API

PDF = "application/pdf"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


def test_pdf_upload_cleaned_copy_and_notes(client: TestClient, config: ConfigBundle) -> None:
    data = (PDFS / "m1_quant_en_planted.pdf").read_bytes()
    r = client.post("/api/manuscripts", files={"file": ("paper.pdf", data, PDF)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["file_type"] == "pdf"
    assert body["structure"]["references"] == 18
    r = client.get(f"/api/manuscripts/{body['id']}/cleaned")
    assert r.status_code == 200 and r.headers["content-type"] == PDF
    assert 'filename="paper-cleaned.pdf"' in r.headers["content-disposition"]
    cleaned = parse_manuscript(r.content, config)
    assert not cleaned.properties.author and [p.text for p in cleaned.paragraphs] == [
        p.text for p in parse_manuscript(data, config).paragraphs
    ]

    run = start_run(client, body["id"], [create_profile(client, "journal_a")]).json()
    report = client.get(f"/api/runs/{run['id']}/report").json()
    located = [i for i in report["issues"] if i["location"]["paragraph_index"] is not None]
    assert located and all(i["location"]["page"] for i in located)
    assert any(i["where"] and "page" in i["where"] for i in located)
    r = client.get(f"/api/runs/{run['id']}/annotated.pdf")
    assert r.status_code == 200, r.text
    assert int(r.headers["X-Comments-Anchored"]) >= len(located) // 2
    annots = [a.get_object() for page in PdfReader(io.BytesIO(r.content)).pages for a in page.get("/Annots") or []]
    assert {str(a["/Subtype"]) for a in annots} >= {"/Highlight", "/Text"}
    assert all(str(a["/T"]) == "Readiness Checker" for a in annots)
    r = client.get(f"/api/runs/{run['id']}/annotated.docx")
    assert r.status_code == 409 and r.json()["detail"]["message_key"] == "export.docx_only"


def test_cleaned_pdf_removes_metadata_and_comment_authors(config: ConfigBundle) -> None:
    doc = PdfDoc(info={"Author": "Siti Aminah", "Title": "AI adoption draft"}, xmp_creators=["Siti Aminah"])
    page = doc.new_page()
    _page_of_text(page, 0)
    page.comment("Dr Rahim Yusof", "Please check this sentence.")
    original = doc.build()
    cleaned = clean_pdf(original)
    reader = PdfReader(io.BytesIO(cleaned))
    assert not reader.metadata and "/Metadata" not in reader.trailer["/Root"]
    ms = parse_manuscript(cleaned, config)
    assert ms.properties.author == "" and ms.properties.title == ""
    assert ms.properties.comment_authors == ["Anonymous"]
    assert [p.text for p in ms.paragraphs] == [p.text for p in parse_manuscript(original, config).paragraphs]


def test_pdf_paragraphs_know_their_page(config: ConfigBundle) -> None:
    ms = parse_manuscript((PDFS / "m1_quant_en_planted.pdf").read_bytes(), config)
    pages = [p.page for p in ms.paragraphs]
    assert pages[0] == 1 and pages == sorted(pages) and pages[-1] > 3
    issues = _review(ms, "m1_quant_en", config)
    assert all(i.location.page == ms.paragraphs[i.location.paragraph_index].page
               for i in issues if i.location.paragraph_index is not None)  # fmt: skip
    docx = parse_manuscript(build_one(load_spec("m1_quant_en"), True), config)
    assert all(i.location.page is None for i in _review(docx, "m1_quant_en", config))


def test_notes_fall_back_to_the_margin_and_page_one() -> None:
    data = (PDFS / "m1_quant_en_clean.pdf").read_bytes()
    notes = [PdfNote(2, "words that are not on the page anywhere", "margin"), PdfNote(None, None, "nowhere")]
    out, counts = annotate_pdf(data, notes, ["general"], author="RC", general_title="Whole manuscript")
    assert counts == {"anchored": 0, "page_notes": 1, "general": 2}
    pages = PdfReader(io.BytesIO(out)).pages
    first = [a.get_object() for a in pages[0]["/Annots"]]
    assert str(first[0]["/Contents"]).startswith("Whole manuscript") and "nowhere" in str(first[0]["/Contents"])
    assert [str(a.get_object()["/Contents"]) for a in pages[1]["/Annots"]] == ["margin"]


def test_pdf_upload_refusals_have_messages_in_both_languages(client: TestClient) -> None:
    scan = PdfDoc()
    scan.new_page().image(50, 50, 495, 700)
    for data, status, key in [
        ((PDFS / "encrypted.pdf").read_bytes(), 415, "upload.pdf_encrypted"),
        (b"%PDF-1.7", 415, "upload.not_a_pdf"),
        (scan.build(), 422, "upload.pdf_no_text"),
    ]:
        r = client.post("/api/manuscripts", files={"file": ("paper.pdf", data, PDF)})
        assert r.status_code == status, r.text
        detail = r.json()["detail"]
        assert detail["message_key"] == key
        assert detail["message"]["en"] and detail["message"]["ms"]


def test_prior_paper_can_be_a_pdf(client: TestClient) -> None:
    data = (PDFS / "m1_quant_en_clean.pdf").read_bytes()
    r = client.post("/api/prior-papers", files={"file": ("old.pdf", data, PDF)}, data={"label": "Old paper (PDF)"})
    assert r.status_code == 200, r.text
    assert r.json()["word_count"] > 1000
    assert client.delete(f"/api/prior-papers/{r.json()['id']}").status_code == 200
