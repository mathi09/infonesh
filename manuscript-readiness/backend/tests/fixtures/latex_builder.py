"""Write a fixture spec as a LaTeX project (main.tex in a .zip, or a single .tex), for the LaTeX input tests.

The text is the same as the Word version. Headings are unnumbered (\\section*) because the fixture headings carry
their own text, figures and tables are real floats with \\caption (the reader numbers them, as LaTeX does), the
reference list is a hand-written list of paragraphs, and the Word author property becomes hyperref's pdfauthor.
LaTeX has no "company" or "last modified by" property, so those planted metadata values have nothing to go into.
"""

from __future__ import annotations

import io
import re
import zipfile

from tests.fixtures.build_fixtures import Block, Spec, apply_ops

_CAPTION = re.compile(r"^(Figure|Table|Rajah|Jadual)\s+\d+\.\s*")
_ITALIC = re.compile(r"<i>(.*?)</i>")
_ESCAPE = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
}
_HEADING = {"h1": "section", "h2": "subsection", "h3": "subsubsection"}
# hyperref keys for the Word core properties that LaTeX can carry.
_PDF_KEYS = {"author": "pdfauthor", "title": "pdftitle", "subject": "pdfsubject", "keywords": "pdfkeywords"}


def escape(text: str) -> str:
    """Escape LaTeX's special characters and turn <i>..</i> into \\emph."""
    out, pos = [], 0
    for m in _ITALIC.finditer(text):
        out.append("".join(_ESCAPE.get(c, c) for c in text[pos : m.start()]))
        out.append(r"\emph{" + "".join(_ESCAPE.get(c, c) for c in m.group(1)) + "}")
        pos = m.end()
    out.append("".join(_ESCAPE.get(c, c) for c in text[pos:]))
    return "".join(out)


def _table(rows: list[list[str]]) -> str:
    cols = "l" * len(rows[0])
    body = "\n".join(" & ".join(escape(c) for c in row) + r" \\" for row in rows)
    return f"\\begin{{tabular}}{{{cols}}}\n\\hline\n{body}\n\\hline\n\\end{{tabular}}"


def render_latex(blocks: list[Block], meta: dict[str, str], language: str) -> str:
    """The blocks as one LaTeX document."""
    pre = [r"\documentclass[12pt]{article}", r"\usepackage[T1]{fontenc}", r"\usepackage{graphicx}"]
    if language == "ms":
        pre.append(r"\usepackage[malay]{babel}")
    pdf = ", ".join(f"{_PDF_KEYS[k]}={{{escape(v)}}}" for k, v in meta.items() if k in _PDF_KEYS and v)
    pre.append(r"\usepackage{hyperref}")
    if pdf:
        pre.append(f"\\hypersetup{{{pdf}}}")
    title = next((escape(v) for k, v in blocks if k == "title"), "")
    pre += [f"\\title{{{title}}}", r"\author{}", r"\date{}", r"\begin{document}"]
    body: list[str] = []
    i = 0
    while i < len(blocks):
        kind, value = blocks[i]
        nxt = blocks[i + 1] if i + 1 < len(blocks) else ("", None)
        if kind == "title":
            body.append(r"\maketitle")
        elif kind in _HEADING:
            body.append(f"\\{_HEADING[kind]}*{{{escape(value)}}}")
        elif kind == "p":
            body.append(escape(value))
        elif kind == "bullet":
            items = []
            while i < len(blocks) and blocks[i][0] == "bullet":
                items.append(r"\item " + escape(blocks[i][1]))
                i += 1
            body.append("\\begin{itemize}\n" + "\n".join(items) + "\n\\end{itemize}")
            continue
        elif kind == "figure":
            caption = ""
            if nxt[0] == "caption":
                caption = f"\n\\caption{{{escape(_CAPTION.sub('', nxt[1]))}}}"
                i += 1
            body.append(f"\\begin{{figure}}[ht]\n\\centering\n\\includegraphics{{model.png}}{caption}\n\\end{{figure}}")
        elif kind == "caption" and nxt[0] == "table":
            body.append(
                f"\\begin{{table}}[ht]\n\\caption{{{escape(_CAPTION.sub('', value))}}}\n{_table(nxt[1])}\n\\end{{table}}"
            )
            i += 1
        elif kind == "table":
            body.append(f"\\begin{{table}}[ht]\n{_table(value)}\n\\end{{table}}")
        elif kind == "caption":
            raise ValueError(f"caption without a figure or table: {value!r}")
        else:
            raise ValueError(kind)
        i += 1
    return "\n".join(pre) + "\n\n" + "\n\n".join(body) + "\n\n\\end{document}\n"


def build_latex(spec: Spec, planted: bool, archive: bool = True) -> bytes:
    """The clean or planted version of a spec as an Overleaf-style .zip (or a single .tex when archive is False)."""
    blocks = list(spec.blocks)
    meta = dict(spec.metadata)
    if planted:
        for p in spec.planted:
            apply_ops(blocks, meta, p.ops)
    tex = render_latex(blocks, meta, spec.language)
    if not archive:
        return tex.encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("main.tex", tex)
        z.writestr("model.png", b"\x89PNG\r\n\x1a\n")
    return buf.getvalue()
