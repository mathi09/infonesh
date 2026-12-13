"""LaTeX input: the same checks on the LaTeX of a manuscript, the reader, BibTeX, archive safety and the API."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.core.security import validate_upload
from app.core.upload_errors import UploadRejected
from app.core.yaml_config import ConfigBundle
from app.main import create_app
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.settings import ArticleType, CheckSettings
from app.parsing import latex_source
from app.parsing.formats import file_type, sniff_format
from app.parsing.latex_bib import names, parse_bib
from app.parsing.latex_reader import LatexDocument, read_latex
from app.parsing.latex_text import Inline
from app.parsing.parse import parse_manuscript
from app.workers.pipeline import review_manuscript
from tests.fixtures.build_fixtures import build_one, load_spec
from tests.fixtures.latex_builder import build_latex, escape
from tests.fixtures.run_fixture import load_profile
from tests.refs_fakes import fake_verification
from tests.test_api import create_profile, start_run

# Word properties that LaTeX has no place for.
DOCX_ONLY_PROPERTIES = {"company", "last_modified_by"}


def _settings(ms: Manuscript, spec_id: str, config: ConfigBundle) -> CheckSettings:
    spec = load_spec(spec_id)
    settings = CheckSettings(
        article_type=ArticleType(spec.article_type),
        manuscript_language=ms.language,
        author_names=spec.author_names,
        current_year=2026,
        config=config,
    )
    settings.reference_verification = fake_verification(ms, config)
    return settings


def _review(ms: Manuscript, spec_id: str, config: ConfigBundle) -> list[Issue]:
    return review_manuscript(ms, load_profile(load_spec(spec_id).profile), _settings(ms, spec_id, config))


def _keys(issues: list[Issue]) -> set[tuple[str, str, str]]:
    return {(i.rule_code, (i.location.quote or "")[:60], str(sorted(i.params.items()))) for i in issues}


def _zip(files: dict[str, str | bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def _texts(doc: LatexDocument) -> list[str]:
    return [p.text for p in doc.content.paragraphs]


def _doc(body: str, preamble: str = "", files: dict[str, str | bytes] | None = None) -> LatexDocument:
    tex = f"\\documentclass{{article}}\n{preamble}\n\\begin{{document}}\n{body}\n\\end{{document}}\n"
    if files is None:
        return read_latex(tex.encode())
    return read_latex(_zip({"main.tex": tex, **files}))


# ---------------------------------------------------------------------------------------------------------------
# The fixtures as LaTeX projects


@pytest.mark.parametrize("spec_id", ["m1_quant_en", "m2_conceptual_en", "m3_quant_ms", "m4_slr_en"])
@pytest.mark.parametrize("planted", [True, False])
def test_latex_gives_the_same_findings_as_the_docx(spec_id: str, planted: bool, config: ConfigBundle) -> None:
    spec = load_spec(spec_id)
    docx_ms = parse_manuscript(build_one(spec, planted), config)
    tex_ms = parse_manuscript(build_latex(spec, planted), config)
    assert tex_ms.source_format == "latex" and docx_ms.source_format == "docx"
    assert [(p.part, p.text) for p in tex_ms.paragraphs if p.text] == [
        (p.part, p.text) for p in docx_ms.paragraphs if p.text
    ]
    assert [s.kind for s in tex_ms.sections] == [s.kind for s in docx_ms.sections]
    assert [r.raw for r in tex_ms.references] == [r.raw for r in docx_ms.references]
    assert tex_ms.language == docx_ms.language and tex_ms.parse_notes == []

    def comparable(issues: list[Issue]) -> set[tuple[str, str, str]]:
        return _keys([i for i in issues if i.params.get("field") not in DOCX_ONLY_PROPERTIES])

    docx_issues, tex_issues = _review(docx_ms, spec_id, config), _review(tex_ms, spec_id, config)
    assert comparable(tex_issues) == comparable(docx_issues)


def test_a_single_tex_file_reads_like_the_project(config: ConfigBundle) -> None:
    spec = load_spec("m1_quant_en")
    single = parse_manuscript(build_latex(spec, True, archive=False), config)
    project = parse_manuscript(build_latex(spec, True), config)
    assert [p.text for p in single.paragraphs] == [p.text for p in project.paragraphs]


def test_blind_review_uses_latex_wording(config: ConfigBundle) -> None:
    ms = parse_manuscript(build_latex(load_spec("m1_quant_en"), True), config)
    found = [i for i in _review(ms, "m1_quant_en", config) if i.rule_code == "A13.metadata_identity"]
    assert found and all(i.message_key == "A13.metadata_identity_latex" for i in found)
    assert found[0].params == {"field": "author", "value": "Aminah Rahman"}


def test_escape_round_trip() -> None:
    text = "50% of R&D_firms {sic} cost $5 #1 ~ x^2 a\\b <509::AID> in <i>situ</i>"
    doc = _doc(escape(text))
    assert _texts(doc) == ["50% of R&D_firms {sic} cost $5 #1 ~ x^2 a\\b <509::AID> in situ"]
    assert [r.text for r in doc.content.paragraphs[0].runs if r.italic] == ["situ"]


# ---------------------------------------------------------------------------------------------------------------
# The reader

PROJECT_BIB = r"""
@string{ebr = {European Business Review}}
@article{hair2019, author={Hair, Joseph F. and Risher, Jeffrey J.}, title={When to use {PLS-SEM}},
  journal=ebr, year={2019}, volume={31}, number={1}, pages={2--24}, doi={10.1108/EBR-11-2018-0203}}
@article{venkatesh2003, author={Venkatesh, Viswanath and Morris, Michael G. and Davis, Gordon B. and Davis, Fred D.},
  title={User acceptance of information technology}, journal={MIS Quarterly}, year={2003}, volume={27},
  number={3}, pages={425--478}}
@book{dosm2020, author={{Department of Statistics Malaysia}}, title={Economic census}, publisher={DOSM}, year={2020}}
@article{unused, author={Nobody, A.}, title={Never cited}, journal={J}, year={2001}}
"""

PROJECT = r"""\documentclass[12pt]{article}
\usepackage[authoryear]{natbib}
\usepackage[pdfauthor={Aminah Hassan}]{hyperref}
\newcommand{\pls}{PLS-SEM}
\newcommand{\hl}[1]{\textbf{#1}}
\title{AI adoption among SMEs: a \pls{} study}
\author{Aminah Hassan\thanks{Universiti Contoh, aminah@example.edu.my} \and Lee Wei}
\begin{document}
\maketitle
\begin{abstract}
This study examines AI adoption in 384 SMEs using \pls. % a comment that must go
Results show strong effects.
\end{abstract}
\keywords{AI adoption, SMEs, TOE}

\section{Introduction}
AI is spreading \citep{venkatesh2003}. \citet{hair2019} recommend \pls{} reporting, as in
Figure~\ref{fig:model} and Table~\ref{tab:results}.\footnote{See also \citealp{dosm2020}.}
It is \emph{important} to say so.

\section{Methodology}\label{sec:method}
We surveyed $n = 384$ firms ($R^2 = 0.45$). See Section~\ref{sec:method}.
\begin{figure}[ht]
\centering
\includegraphics[width=\linewidth]{fig/model.png}
\caption{Research model}\label{fig:model}
\end{figure}
\begin{table}[ht]
\caption{Results of hypothesis testing}\label{tab:results}
\begin{tabular}{lcc}
\toprule
Hypothesis & $\beta$ & Decision \\
\midrule
H1 & 0.32 & Supported \\
H2 & \multicolumn{2}{c}{Not supported} \\
\bottomrule
\end{tabular}
\end{table}
\begin{itemize}
\item First point
\item Second point with \hl{bold}
\end{itemize}
\input{sections/discussion}
\bibliographystyle{apalike}
\bibliography{refs}
\appendix
\section{Survey items}
Items were adapted \citep[p.~12]{hair2019}.
\end{document}
"""


@pytest.fixture(scope="module")
def project() -> LatexDocument:
    return read_latex(
        _zip(
            {
                "main.tex": PROJECT,
                "sections/discussion.tex": "\\section{Discussion}\nThe findings agree with \\citet{venkatesh2003}.\n",
                "refs.bib": PROJECT_BIB,
                "fig/model.png": b"\x89PNG",
            }
        )
    )


def test_project_text_headings_and_front_matter(project: LatexDocument) -> None:
    texts = _texts(project)
    paras = project.content.paragraphs
    assert texts[0] == "AI adoption among SMEs: a PLS-SEM study" and paras[0].style_name == "Title"
    assert "Aminah Hassan, Lee Wei" in texts
    assert texts.count("Universiti Contoh, aminah@example.edu.my") == 1
    i = texts.index("Abstract")
    assert paras[i].heading_level == 1
    assert texts[i + 1] == "This study examines AI adoption in 384 SMEs using PLS-SEM. Results show strong effects."
    assert "Keywords: AI adoption, SMEs, TOE" in texts
    headings = [p.text for p in paras if p.heading_level == 1]
    assert headings == [
        "Abstract",
        "Introduction",
        "Methodology",
        "Discussion",
        "References",
        "Appendix A. Survey items",
    ]
    assert project.content.properties.author == "Aminah Hassan"


def test_citations_and_cross_references_are_rendered(project: LatexDocument) -> None:
    texts = _texts(project)
    intro = next(t for t in texts if t.startswith("AI is spreading"))
    assert intro.startswith(
        "AI is spreading (Venkatesh et al., 2003). Hair and Risher (2019) recommend PLS-SEM reporting, as in "
        "Figure 1 and Table 1."
    )
    assert "We surveyed n = 384 firms (R² = 0.45). See Section 2." in texts
    assert "The findings agree with Venkatesh et al. (2003)." in texts
    assert "Items were adapted (Hair & Risher, 2019, p. 12)." in texts  # APA 7: "&" inside parentheses
    footnotes = [p.text for p in project.content.paragraphs if p.part == "footnote"]
    assert footnotes == ["See also Department of Statistics Malaysia, 2020."]
    italic = [r.text for p in project.content.paragraphs for r in p.runs if r.italic]
    assert "important" in italic


def test_floats_tables_and_lists(project: LatexDocument) -> None:
    paras = project.content.paragraphs
    texts = _texts(project)
    fig = texts.index("Figure 1. Research model")
    assert paras[fig - 1].has_image and paras[fig].style_name == "Caption"
    assert texts.index("Table 1. Results of hypothesis testing") < texts.index("Hypothesis")
    cells = [p.text for p in paras if p.part == "table"]
    assert cells[:3] == ["Hypothesis", "β", "Decision"] and "Not supported" in cells
    assert len(project.content.tables) == 1
    items = [p.text for p in paras if p.is_list]
    assert items == ["First point", "Second point with bold"]


def test_reference_list_from_bibtex(project: LatexDocument, config: ConfigBundle) -> None:
    assert project.citation_mode == "author_date" and project.style_name == "apalike" and project.generated_list
    texts = _texts(project)
    refs = texts[texts.index("References") + 1 : texts.index("Appendix A. Survey items")]
    assert len(refs) == 3  # cited entries only: "unused" is not listed
    assert refs[0].startswith("Department of Statistics Malaysia. (2020). Economic census.")
    assert refs[1].startswith("Hair, J. F., & Risher, J. J. (2019). When to use PLS-SEM. European Business Review")
    assert refs[2].startswith("Venkatesh, V., Morris, M. G., Davis, G. B., & Davis, F. D. (2003).")
    fields = list(project.reference_fields.values())
    hair = next(f for f in fields if f["year"] == "2019")
    assert hair["authors"] == ["Hair", "Risher"] and hair["doi"] == "10.1108/EBR-11-2018-0203"
    assert hair["volume"] == "31" and hair["issue"] == "1" and hair["pages"] == "2-24"


def test_parsed_references_carry_the_bibtex_fields(config: ConfigBundle) -> None:
    data = _zip({"main.tex": PROJECT, "refs.bib": PROJECT_BIB, "sections/discussion.tex": "\\section{Discussion}\n"})
    ms = parse_manuscript(data, config)
    assert ms.source_format == "latex"
    assert all(r.parsed_by == "bibtex" and r.parse_confidence == 1.0 for r in ms.references)
    hair = next(r for r in ms.references if r.year == "2019")
    assert hair.authors[:2] == ["Hair", "Risher"] and hair.doi == "10.1108/EBR-11-2018-0203"
    assert hair.type_guess == "journal"
    assert {s.kind for s in ms.sections} >= {"abstract", "introduction", "methodology", "references"}


def test_numeric_styles_number_in_citation_order() -> None:
    doc = _doc(
        r"See \cite{b} and \cite{a,b}. \bibliographystyle{unsrt}\bibliography{refs}",
        files={"refs.bib": "@article{a, author={Alpha, A.}, title={A}, journal={J}, year={2001}}\n"
               "@article{b, author={Beta, B.}, title={B}, journal={J}, year={2002}}"},
    )  # fmt: skip
    texts = _texts(doc)
    assert doc.citation_mode == "numeric"
    assert "See [1] and [2, 1]." in texts
    refs = texts[texts.index("References") + 1 :]
    assert refs[0].startswith("[1] Beta, B. (2002).") and refs[1].startswith("[2] Alpha, A. (2001).")


def test_thebibliography_and_bbl() -> None:
    body = r"""As shown by \citet{smith}.
\begin{thebibliography}{9}
\bibitem[Smith(2020)]{smith} Smith, J. (2020). \newblock A title. \newblock \emph{A Journal}, 1, 1--2.
\end{thebibliography}"""
    doc = _doc(body, r"\usepackage{natbib}")
    texts = _texts(doc)
    assert "As shown by Smith (2020)." in texts
    assert "Smith, J. (2020). A title. A Journal, 1, 1–2." in texts
    assert not doc.generated_list  # the author wrote the entries
    bbl = r"\begin{thebibliography}{1}\bibitem{k} Kim, Y. (2019). Paper. \emph{Journal}.\end{thebibliography}"
    doc = _doc(r"Cited \cite{k}. \bibliographystyle{plain}\bibliography{refs}", files={"main.bbl": bbl})
    assert "Cited [1]." in _texts(doc) and "[1] Kim, Y. (2019). Paper. Journal." in _texts(doc)


def test_problems_become_notes_for_the_rule_modules() -> None:
    doc = _doc(
        r"See \ref{nowhere} and \cite{ghost}. \input{missing} \bibliography{refs}",
        files={"refs.bib": "@article{a, author={Alpha, A.}, title={A}, journal={J}, year={2001}}"},
    )
    notes = {(n.module, n.code): n for n in doc.notes}
    assert notes[("A08", "latex_undefined_ref")].params == {"label": "nowhere"}
    assert notes[("A05", "latex_undefined_citation")].params == {"key": "ghost"}
    assert notes[("A01", "latex_missing_input")].params == {"file": "missing.tex"}
    assert "See ?? and [ghost]." in _texts(doc)
    no_bib = _doc(r"See \cite{a}. \bibliography{refs}")
    assert [n.code for n in no_bib.notes if n.module == "A05"] == ["latex_bib_missing"]


def test_notes_reach_the_report(config: ConfigBundle) -> None:
    tex = (
        "\\documentclass{article}\\begin{document}\\section{Introduction}\nSee Figure~\\ref{fig:x} and "
        "\\cite{ghost}.\n\\input{gone}\n\\bibliography{refs}\\end{document}"
    )
    bib = "@article{a, author={Alpha, A.}, title={A}, journal={J}, year={2001}}"
    ms = parse_manuscript(_zip({"main.tex": tex, "refs.bib": bib}), config)
    codes = {i.rule_code for i in _review(ms, "m1_quant_en", config)}
    assert {"A01.latex_missing_input", "A05.latex_undefined_citation", "A08.latex_undefined_ref"} <= codes
    ms = parse_manuscript(_zip({"main.tex": tex}), config)
    codes = {i.rule_code for i in _review(ms, "m1_quant_en", config)}
    assert "A05.latex_bib_missing" in codes  # one note for the missing file, not one per citation
    assert "A05.latex_undefined_citation" not in codes


def test_generated_reference_lists_skip_formatting_checks(project: LatexDocument, config: ConfigBundle) -> None:
    data = _zip({"main.tex": PROJECT, "refs.bib": PROJECT_BIB, "sections/discussion.tex": "\\section{Discussion}\n"})
    ms = parse_manuscript(data, config)
    issues = [i for i in _review(ms, "m1_quant_en", config) if i.module == "A06"]
    codes = {i.rule_code for i in issues}
    assert "A06.latex_generated_list" in codes
    assert not codes & {"A06.order_alphabetical", "A06.doi_format_mixed", "A06.ampersand_mixed"}
    assert "A06.doi_missing" in codes  # Venkatesh et al. has no DOI in the .bib file
    note = next(i for i in issues if i.rule_code == "A06.latex_generated_list")
    assert note.params == {"style": "apalike"}


def test_malay_babel_names_floats_in_malay(config: ConfigBundle) -> None:
    doc = _doc(
        r"\begin{table}\caption{Keputusan}\begin{tabular}{l}x\\\end{tabular}\end{table}",
        r"\usepackage[malay]{babel}",
    )
    assert "Jadual 1. Keputusan" in _texts(doc)


def test_comments_macros_and_conditionals_are_handled() -> None:
    body = (
        "\\newcommand{\\org}[1]{the #1 sector}\n"
        "Firms in \\org{retail} grew. % 50% of this comment is dropped\n"
        "\\iffalse Hidden text.\\fi\n"
        "\\begin{comment}Also hidden.\\end{comment}\n"
        "A 10\\% rise."
    )
    texts = _texts(_doc(body, r"\usepackage{comment}"))
    assert texts == ["Firms in the retail sector grew. A 10% rise."]


def test_bibtex_names_and_strings() -> None:
    people, et_al = names("Ismail, Abdul Rahman bin and Siti Aishah binti Ahmad and others", Inline())
    assert [n.last for n in people] == ["Ismail", "binti Ahmad"] and et_al  # BibTeX reads lower-case "binti" as a particle
    group, _ = names("{Department of Statistics Malaysia} and van der Berg, Jan", Inline())
    assert [n.last for n in group] == ["Department of Statistics Malaysia", "van der Berg"]
    entries = parse_bib(PROJECT_BIB)
    assert entries["hair2019"].fields["journal"] == "European Business Review"
    assert entries["dosm2020"].fields["author"] == "{Department of Statistics Malaysia}"


# ---------------------------------------------------------------------------------------------------------------
# Format detection and refusals


def _rejected(call: Callable[[], object]) -> str:
    with pytest.raises(UploadRejected) as exc:
        call()
    return exc.value.message_key


def test_format_detection() -> None:
    assert sniff_format(build_latex(load_spec("m1_quant_en"), False)) == "latex"
    assert sniff_format(b"\\documentclass{article}\\begin{document}x\\end{document}") == "latex"
    assert sniff_format(build_one(load_spec("m1_quant_en"), False)) == "docx"
    assert file_type("paper.tex") == file_type("overleaf.zip") == "latex"
    assert file_type("paper.docx") == "docx" and file_type("paper.pdf") == "pdf"


def test_refused_latex_uploads(monkeypatch: pytest.MonkeyPatch) -> None:
    word = build_one(load_spec("m1_quant_en"), False)
    tex = b"\\documentclass{article}\\begin{document}Hello.\\end{document}"
    assert _rejected(lambda: validate_upload("a.tex", word)) == "upload.wrong_type"
    assert _rejected(lambda: validate_upload("a.zip", word)) == "upload.wrong_type"
    assert _rejected(lambda: validate_upload("a.zip", tex)) == "upload.wrong_type"
    assert _rejected(lambda: validate_upload("a.tex", b"Just some notes, no LaTeX here.")) == "upload.latex_not_tex"
    assert _rejected(lambda: validate_upload("a.zip", b"PK\x03\x04 broken")) == "upload.latex_bad_archive"
    for evil in ("../evil.tex", "/abs.tex", "C:/win.tex", "a/../../up.tex"):
        data = _zip({"main.tex": tex.decode(), evil: "x"})
        assert _rejected(lambda d=data: validate_upload("a.zip", d)) == "upload.latex_bad_archive", evil
    assert _rejected(lambda: validate_upload("a.zip", _zip({"notes.txt": "x", "a.tex": "no main"}))) == (
        "upload.latex_no_main"
    )
    bomb = _zip({"main.tex": tex.decode(), "big.tex": "%" * (3 * 1024 * 1024)})
    assert _rejected(lambda: validate_upload("a.zip", bomb)) == "upload.latex_bad_archive"
    monkeypatch.setattr(latex_source, "MAX_MEMBERS", 3)
    many = _zip({"main.tex": tex.decode(), **{f"s{i}.tex": "x" for i in range(4)}})
    assert _rejected(lambda: validate_upload("a.zip", many)) == "upload.latex_bad_archive"


def test_main_file_choice_and_ignored_members() -> None:
    doc = read_latex(
        _zip(
            {
                "chapters/intro.tex": "\\section{Intro}\nText from a chapter.",
                "paper.tex": "\\documentclass{article}\\begin{document}\\input{chapters/intro}\\end{document}",
                "__MACOSX/._paper.tex": "junk",
                ".hidden.tex": "\\documentclass{article}\\begin{document}Hidden\\end{document}",
                "notes.txt": "not read",
            }
        )
    )
    assert _texts(doc) == ["Intro", "Text from a chapter."]


# ---------------------------------------------------------------------------------------------------------------
# Upload through the API

ZIP = "application/zip"


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app())


def test_latex_upload_review_and_word_only_downloads(client: TestClient) -> None:
    data = build_latex(load_spec("m1_quant_en"), True)
    r = client.post("/api/manuscripts", files={"file": ("overleaf.zip", data, ZIP)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["file_type"] == "latex"
    assert body["structure"]["references"] == 18
    r = client.get(f"/api/manuscripts/{body['id']}/cleaned")
    assert r.status_code == 409
    assert r.json()["detail"]["message_key"] == "manuscript.cleaned_latex_not_available"
    run = start_run(client, body["id"], [create_profile(client, "journal_a")]).json()
    assert run["manuscript_file_type"] == "latex"
    r = client.get(f"/api/runs/{run['id']}/annotated.docx")
    assert r.status_code == 409 and r.json()["detail"]["message_key"] == "export.docx_only"
    r = client.get(f"/api/runs/{run['id']}/annotated.pdf")
    assert r.status_code == 409 and r.json()["detail"]["message_key"] == "export.pdf_only"
    assert client.get(f"/api/runs/{run['id']}/report.pdf").status_code == 200


def test_latex_upload_refusals_have_messages_in_both_languages(client: TestClient) -> None:
    for name, data, key in [
        ("notes.tex", b"plain words", "upload.latex_not_tex"),
        ("project.zip", _zip({"readme.txt": "x"}), "upload.latex_no_main"),
        ("project.zip", _zip({"main.tex": "\\documentclass{article}", "../x.tex": "x"}), "upload.latex_bad_archive"),
    ]:
        r = client.post("/api/manuscripts", files={"file": (name, data, ZIP)})
        assert r.status_code == 415, r.text
        detail = r.json()["detail"]
        assert detail["message_key"] == key
        assert detail["message"]["en"] and detail["message"]["ms"]
