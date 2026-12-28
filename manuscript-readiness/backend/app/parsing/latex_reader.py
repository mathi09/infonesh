"""Reads LaTeX source into the paragraphs every check works on (Phase 7).

The source is not compiled. The reader rebuilds what the compiled paper shows, as far as the checks need it:
title and author block, abstract, keywords, headings, paragraphs with italic runs, lists, figure and table
captions with their numbers, table cells, footnotes, cross-references (\\ref) and citations rendered in the
paper's citation mode, and the reference list from thebibliography, a .bbl file or the .bib files.

What it cannot do is reported as parse notes (missing \\input files, a missing .bib file, undefined citation
keys and labels), which the rule modules turn into issues. Display maths is skipped: it is not prose.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.models.manuscript import DocProperties, Paragraph, ParseNote, TableBlock, TextRun
from app.parsing.content import DocumentContent
from app.parsing.latex_bib import BibItem, Rendered
from app.parsing.latex_refs import FIGURE_ENVS, MAX_NOTES_PER_KIND, TABLE_ENVS, CitationMixin
from app.parsing.latex_source import LatexSource, load_source
from app.parsing.latex_text import Inline, find_end, keyvals, read_arg, read_optional, split_top

_SECTION_LEVEL = {"part": 1, "chapter": 1, "section": 1, "subsection": 2, "subsubsection": 3, "paragraph": 4,
                  "subparagraph": 5, "bmhead": 2}  # fmt: skip
_BLOCK = re.compile(
    r"\n[ \t]*\n"
    r"|\\begin\s*\{(?P<env>[^}]+)\}"
    r"|\\(?P<sec>part|chapter|section|subsection|subsubsection|paragraph|subparagraph|bmhead)(?P<star>\*?)(?![A-Za-z@])"
    r"|\\(?P<cmd>maketitle|appendix|par|printbibliography|bibliography|title|subtitle|author|affil|affiliation|"
    r"address|institute|email|ead|thanks|keywords|date|titlerunning|authorrunning|item|bibliographystyle|"
    r"addbibresource)(?![A-Za-z@])"
    r"|(?<!\\)\\\[|\$\$"
)
_SKIP_ENVS = {"equation", "align", "gather", "multline", "eqnarray", "displaymath", "flalign", "alignat",
              "verbatim", "Verbatim", "lstlisting", "minted", "comment", "filecontents", "tikzpicture", "dmath"}  # fmt: skip
_LIST_ENVS = {"itemize", "enumerate", "description", "compactitem", "compactenum", "inparaenum", "outline",
              "tablenotes", "asparaenum", "asparaitem"}  # fmt: skip
_TABULAR_ENVS = {"tabular", "tabularx", "tabulary", "longtable", "tabu", "longtabu", "xltabular", "array",
                 "supertabular", "tblr", "longtblr"}  # fmt: skip
_TWO_ARG_TABULARS = {"tabularx", "tabulary", "xltabular", "tabular*"}
_ACK_ENVS = {"acknowledgements", "acknowledgments", "acks", "acknowledgement", "acknowledgment"}
_ROW_RULES = re.compile(
    r"\\(?:hline|toprule|midrule|bottomrule|endfirsthead|endhead|endfoot|endlastfoot|addlinespace|morecmidrules|"
    r"specialrule|hhline|noalign|rowcolor|cellcolor)\b(?:\s*\[[^\]]*\])?(?:\s*\{[^}]*\})*|\\(?:cline|cmidrule)\s*(?:\([^)]*\))?\s*\{[^}]*\}"
)
# Bibliography styles, by the citation mode they produce. A heuristic: a journal's own style file can differ.
_MALAY = {"figure": "Rajah", "table": "Jadual", "references": "Rujukan", "abstract": "Abstrak"}
_ENGLISH = {"figure": "Figure", "table": "Table", "references": "References", "abstract": "Abstract"}


_DEFINITION = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand|DeclareRobustCommand)\*?\s*\{?\\([A-Za-z@]+)\}?\s*(?:\[(\d)\])?\s*"
    r"(?:\[[^\]]*\])?\s*\{|\\def\s*\\([A-Za-z@]+)\s*\{"
)


def _strip_definitions(text: str) -> str:
    """Macro definitions written in the document body print nothing: remove them, body included."""
    out, p = [], 0
    for m in _DEFINITION.finditer(text):
        if m.start() < p:
            continue
        _, end = read_arg(text, m.end() - 1)
        out.append(text[p : m.start()])
        p = end
    out.append(text[p:])
    return "".join(out)


@dataclass
class LatexDocument:
    """Everything the parser needs from a LaTeX upload."""

    content: DocumentContent
    reference_fields: dict[int, dict[str, Any]] = field(default_factory=dict)
    notes: list[ParseNote] = field(default_factory=list)
    citation_mode: str = "author_date"
    style_name: str = ""
    generated_list: bool = False


def read_latex(data: bytes) -> LatexDocument:
    """Read a .tex file or a project .zip."""
    return _Reader(load_source(data)).read()


class _Reader(CitationMixin):
    def __init__(self, src: LatexSource) -> None:
        self.src = src
        self.paragraphs: list[Paragraph] = []
        self.tables: list[TableBlock] = []
        self.notes: list[ParseNote] = []
        self.ref_fields: dict[int, dict[str, Any]] = {}
        self.front: dict[str, list[str]] = {"title": [], "authors": [], "affiliations": [], "emails": [], "notes": []}
        self.front_done = False
        self._in_front = False
        self.appendix = False
        self.appendix_n = 0
        self.list_depth = 0
        self.names = dict(_ENGLISH)
        self.labels: dict[str, tuple[str, str]] = {}
        self.floats: list[str | None] = []
        self.float_i = 0
        self.cite: dict[str, Rendered] = {}
        self.list_items: list[tuple[str, Rendered | BibItem]] = []
        self.bib_source = "none"  # thebibliography | bbl | bib | missing | none
        self.bib_done = False
        self.mode = "author_date"
        self.natbib = False
        self.style = ""
        self.undefined_cites: list[str] = []
        self.undefined_refs: list[str] = []
        self.inline = Inline(cite=self._cite, ref=self._ref)
        self.macros: dict[str, tuple[int, str]] = {}
        self.properties = DocProperties()

    # ---- top level ------------------------------------------------------------------------------------
    def read(self) -> LatexDocument:
        text = self.src.text
        m = re.search(r"\\begin\s*\{document\}", text)
        pre, body = (text[: m.start()], text[m.end() :]) if m else ("", text)
        e = re.search(r"\\end\s*\{document\}", body)
        body = body[: e.start()] if e else body
        self._collect_macros(pre + "\n" + body)
        body = _strip_definitions(body)
        pre, body = self._expand_macros(pre), self._expand_macros(body)
        self._preamble(pre, body)
        self._prescan(body)
        self._setup_citations(body)
        for name in self.src.missing_inputs[:MAX_NOTES_PER_KIND]:
            self.notes.append(ParseNote(module="A01", code="latex_missing_input", params={"file": name}))
        self._blocks(pre_front(pre) + "\n\n" + body)
        self._ensure_front()
        for text_ in self.inline.footnotes:
            if text_:
                self._add(text_, part="footnote")
        self._final_notes()
        content = DocumentContent(self.paragraphs, self.tables, self.properties)
        return LatexDocument(
            content,
            self.ref_fields,
            self.notes,
            self.mode,
            self.style,
            generated_list=self.bib_source == "bib" and self.bib_done,
        )

    # ---- macros ---------------------------------------------------------------------------------------
    def _collect_macros(self, text: str) -> None:
        for m in _DEFINITION.finditer(text):
            name = m.group(1) or m.group(3)
            n_args = int(m.group(2)) if m.group(2) else 0
            body, _ = read_arg(text, m.end() - 1)
            if name in ("figurename", "tablename", "refname", "bibname", "abstractname"):
                key = {"figurename": "figure", "tablename": "table", "refname": "references", "bibname": "references",
                       "abstractname": "abstract"}[name]  # fmt: skip
                self.names[key] = Inline().plain(body) or self.names[key]
                continue
            if n_args <= 3 and len(body) < 2000:
                self.macros[name] = (n_args, body)

    def _expand_macros(self, text: str) -> str:
        if not self.macros:
            return text
        rx = re.compile(
            r"\\(" + "|".join(re.escape(n) for n in sorted(self.macros, key=len, reverse=True)) + r")(?![A-Za-z@])"
        )
        defn = re.compile(r"\\(?:newcommand|renewcommand|providecommand|def|DeclareRobustCommand)")
        for _ in range(4):
            out, p, changed, count = [], 0, False, 0
            for m in rx.finditer(text):
                if m.start() < p:
                    continue
                before = text[max(0, m.start() - 40) : m.start()]
                if defn.search(before.split("\n")[-1]):
                    continue  # the definition itself
                n_args, body = self.macros[m.group(1)]
                q = m.end()
                for i in range(1, n_args + 1):
                    arg, q = read_arg(text, q)
                    body = body.replace(f"#{i}", arg)
                out.append(text[p : m.start()])
                out.append(body)
                p = q
                changed = True
                count += 1
                if count > 20000:
                    break
            out.append(text[p:])
            text = "".join(out)
            if not changed:
                break
        return text

    # ---- preamble -------------------------------------------------------------------------------------
    def _preamble(self, pre: str, body: str) -> None:
        both = pre + "\n" + body
        for m in re.finditer(r"\\usepackage\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}", pre):
            opts = (m.group(1) or "").lower()
            pkgs = {p.strip() for p in m.group(2).split(",")}
            if "natbib" in pkgs:
                self.natbib = True
                if re.search(r"\b(numbers|super)\b", opts):
                    self.mode_hint = "numeric"
                elif "authoryear" in opts:
                    self.mode_hint = "author_date"
            if "biblatex" in pkgs:
                kv = keyvals(m.group(1) or "")
                style = (kv.get("citestyle") or kv.get("style") or "numeric").lower()
                self.style = "biblatex " + style
                self.biblatex_sorting = kv.get("sorting", "nty")
                self.mode_hint = (
                    "numeric" if not re.search(r"authoryear|apa|chicago|harvard|authortitle", style) else "author_date"
                )
            if ("babel" in pkgs or "polyglossia" in pkgs) and re.search(r"\b(malay|bahasam|bahasai|bahasa)\b", opts):
                self._malay_names()
            if "hyperref" in pkgs and m.group(1):
                self._pdfinfo(keyvals(m.group(1)))
        if re.search(r"\\setdefaultlanguage\s*\{malay\}", pre):
            self._malay_names()
        for m in re.finditer(r"\\hypersetup\s*\{", both):
            arg, _ = read_arg(both, m.end() - 1)
            self._pdfinfo(keyvals(arg))
        bst = re.search(r"\\bibliographystyle\s*\{([^}]*)\}", both)
        if bst and not self.style.startswith("biblatex"):
            self.style = bst.group(1).strip()
        dc = re.search(r"\\documentclass\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}", pre)
        self.docclass = (dc.group(2).strip() if dc else "", (dc.group(1) or "") if dc else "")

    def _malay_names(self) -> None:
        """babel's Malay captions, unless the author renamed them. ⚠ VERIFY against the installed babel-malay."""
        for k, v in _MALAY.items():
            if self.names[k] == _ENGLISH[k]:
                self.names[k] = v

    def _pdfinfo(self, kv: dict[str, str]) -> None:
        plain = Inline().plain
        if kv.get("pdfauthor"):
            self.properties.author = plain(kv["pdfauthor"])
        if kv.get("pdftitle"):
            self.properties.title = plain(kv["pdftitle"])
        if kv.get("pdfsubject"):
            self.properties.subject = plain(kv["pdfsubject"])
        if kv.get("pdfkeywords"):
            self.properties.keywords = plain(kv["pdfkeywords"])

    # ---- paragraphs -----------------------------------------------------------------------------------
    def _add(
        self,
        text: str,
        runs: list[TextRun] | None = None,
        *,
        style: str = "",
        level: int | None = None,
        part: str = "body",
        table_index: int | None = None,
        has_image: bool = False,
        bold_all: bool = False,
    ) -> int:
        if part == "body" and not self._in_front:
            self._ensure_front()
        idx = len(self.paragraphs)
        self.paragraphs.append(
            Paragraph(
                index=idx,
                text=text,
                style_name=style,
                heading_level=level,
                part=part,  # type: ignore[arg-type]
                table_index=table_index,
                has_image=has_image,
                is_list=self.list_depth > 0 and level is None and part == "body",
                bold_all=bold_all,
                runs=runs if runs is not None else ([TextRun(start=0, text=text)] if text else []),
            )
        )
        return idx

    def _text_par(self, raw: str, **kw: Any) -> int | None:
        if not self._in_front:
            self._ensure_front()
        text, runs = self.inline.runs(raw)
        if not text:
            return None
        return self._add(text, runs, **kw)

    def _heading(self, text: str, level: int = 1) -> int:
        return self._add(text, style=f"Heading {level}", level=level, bold_all=True)

    def _ensure_front(self) -> None:
        if self.front_done:
            return
        self.front_done = True
        self._in_front = True
        for t in self.front["title"][:1]:
            self._add(t, style="Title", level=0, bold_all=True)
        for key in ("authors", "affiliations", "emails"):
            for t in self.front[key]:
                self._add(t)
        for t in self.front["notes"] + self.inline.thanks:
            self._add(t)
        self.inline.thanks.clear()
        self._in_front = False

    # ---- block structure ------------------------------------------------------------------------------
    def _blocks(self, src: str) -> None:
        buf: list[str] = []
        p = 0

        def flush() -> None:
            raw = "".join(buf).strip()
            buf.clear()
            if raw:
                self._text_par(raw)

        while True:
            m = _BLOCK.search(src, p)
            if not m:
                buf.append(src[p:])
                break
            buf.append(src[p : m.start()])
            p = m.end()
            tok = m.group(0)
            if tok.startswith("\n"):
                flush()
            elif m.group("env"):
                name = m.group("env").strip()
                start, end = find_end(src, name, p)
                inner, p = src[p:start], end
                if name in ("math", "inlinemath"):
                    buf.append("$" + inner + "$")
                    continue
                flush()
                self._env(name, inner)
            elif m.group("sec"):
                flush()
                p = self._section(m.group("sec"), bool(m.group("star")), src, p)
            elif m.group("cmd"):
                p = self._command(m.group("cmd"), src, p, buf, flush)
            elif tok == "\\[":
                close = src.find("\\]", p)
                p = len(src) if close < 0 else close + 2
            elif tok == "$$":
                close = src.find("$$", p)
                p = len(src) if close < 0 else close + 2
        flush()

    def _section(self, kind: str, star: bool, src: str, p: int) -> int:
        _, p = read_optional(src, p)
        raw, p = read_arg(src, p)
        text = self.inline.plain(raw)
        level = _SECTION_LEVEL[kind]
        if self.appendix and kind in ("section", "chapter") and not star:
            letter = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[self.appendix_n % 26]
            self.appendix_n += 1
            text = f"Appendix {letter}. {text}" if not re.match(r"(?i)appendix|lampiran", text) else text
        if text:
            self._heading(text, level)
        return p

    def _command(self, cmd: str, src: str, p: int, buf: list[str], flush: Any) -> int:
        if cmd in ("par", "item"):
            flush()
            return p
        if cmd == "maketitle":
            flush()
            self._ensure_front()
            return p
        if cmd == "appendix":
            flush()
            self.appendix = True
            return p
        if cmd in ("bibliography", "addbibresource", "bibliographystyle"):
            _, p = read_optional(src, p)
            _, p = read_arg(src, p)
            if cmd == "bibliography":
                flush()
                self._emit_bibliography()
            return p
        if cmd == "printbibliography":
            flush()
            opt, p = read_optional(src, p)
            title = keyvals(opt).get("title")
            self._emit_bibliography(Inline().plain(title) if title else None)
            return p
        opt, p = read_optional(src, p)
        raw, p = read_arg(src, p)
        if cmd in ("date", "titlerunning", "authorrunning"):
            return p
        if cmd == "keywords":
            flush()
            text = self.inline.plain(re.sub(r"\\(?:and|sep)\b", ";", raw))
            if text:
                self._add(text if re.match(r"(?i)(key\s*words|kata\s*kunci)", text) else f"Keywords: {text}")
            return p
        if self.front_done and cmd in (
            "title",
            "subtitle",
            "author",
            "affil",
            "affiliation",
            "address",
            "institute",
            "email",
            "ead",
        ):
            return p  # after \maketitle these change nothing that is printed
        text = self.inline.plain(re.sub(r"\\and\b", ",", raw).replace("\\\\", ", "))
        text = re.sub(r"\s*,\s*(,\s*)*", ", ", text).strip(" ,")
        if cmd == "title":
            if text:
                self.front["title"].append(text)
        elif cmd == "subtitle":
            if text:
                self.front["notes"].append(text)
        elif cmd == "author":
            if text:
                self.front["authors"].append(text)
        elif cmd in ("affil", "affiliation", "address", "institute"):
            if text:
                self.front["affiliations"].append(text)
        elif cmd in ("email", "ead"):
            if text:
                self.front["emails"].append(text)
        elif cmd == "thanks" and text:
            self.front["notes"].append(text)
        return p

    def _env(self, name: str, inner: str) -> None:
        base = name.rstrip("*")
        if base in _SKIP_ENVS:
            return
        if base == "abstract":
            self._heading(self.names["abstract"])
            self._blocks(inner)
        elif base in ("keyword", "keywords"):
            text = self.inline.plain(re.sub(r"\\(?:sep|and)\b", ";", inner))
            if text:
                self._add(text if re.match(r"(?i)(key\s*words|kata\s*kunci)", text) else f"Keywords: {text}")
        elif base == "highlights":
            self._heading("Highlights")
            self._list(inner)
        elif base in _LIST_ENVS:
            self._list(inner)
        elif base in FIGURE_ENVS:
            self._float("figure", inner)
        elif base in TABLE_ENVS:
            self._float("table", inner)
        elif base in _TABULAR_ENVS:
            if base == "longtable":
                self._float("table", inner, longtable=True)
            else:
                self._tabular(name, inner)
        elif base == "thebibliography":
            self._emit_bibliography()
        elif base == "frontmatter":
            self._blocks(inner)
            self._ensure_front()
        elif base in ("appendices", "appendix", "subappendices"):
            self.appendix = True
            self._blocks(inner)
        elif base in _ACK_ENVS:
            self._heading("Acknowledgements")
            self._blocks(inner)
        elif base == "minipage":
            _, q = read_optional(inner, 0)
            _, q = read_arg(inner, q)
            self._blocks(inner[q:])
        elif base in ("multicols", "adjustbox", "resizebox"):
            _, q = read_arg(inner, 0)
            self._blocks(inner[q:])
        else:
            self._blocks(inner)

    def _list(self, inner: str) -> None:
        _, q = read_optional(inner, 0)
        items = split_top(inner[q:], re.compile(r"\\item(?![A-Za-z@])"))
        self.list_depth += 1
        try:
            for item in items[1:]:
                label, q = read_optional(item, 0)
                body = item[q:] if q else item
                if label:
                    body = f"\\textbf{{{label}}} {body}"
                self._blocks(body)
        finally:
            self.list_depth -= 1

    def _float(self, kind: str, inner: str, longtable: bool = False) -> None:
        number = None
        if self.float_i < len(self.floats):
            tag = self.floats[self.float_i]
            number = tag.split(":")[1] if tag else None
        self.float_i += 1
        cap = re.search(r"\\caption\*?(?![A-Za-z@])", inner)
        caption_pos = cap.start() if cap else -1
        caption = ""
        if cap:
            _, q = read_optional(inner, cap.end())
            raw, _ = read_arg(inner, q)
            caption = self.inline.plain(raw)
        word = self.names[kind]

        def add_caption() -> None:
            if cap is None:
                return
            head = f"{word} {number}" if number else word
            self._add(f"{head}. {caption}" if caption else head, style="Caption")

        if kind == "figure":
            pic = re.search(r"\\includegraphics|\\begin\s*\{tikzpicture\}|\\input\b|\\includesvg|\\includepdf", inner)
            if cap is not None and (pic is None or caption_pos < pic.start()):
                add_caption()
                if pic:
                    self._add("", has_image=True)
            else:
                if pic:
                    self._add("", has_image=True)
                add_caption()
            return
        if longtable:
            rows = inner
            if cap:
                end = rows.find("\\\\", cap.end())
                rows = rows[: cap.start()] + (rows[end + 2 :] if end >= 0 else "")
            add_caption()
            self._tabular("longtable", rows)
            return
        tab = re.search(
            r"\\begin\s*\{(" + "|".join(sorted(_TABULAR_ENVS | {"tabular*"}, key=len, reverse=True)) + r")\}", inner
        )
        if cap is not None and (tab is None or caption_pos < tab.start()):
            add_caption()
        if tab:
            name = tab.group(1)
            start, end = find_end(inner, name, tab.end())
            self._tabular(name, inner[tab.end() : start])
            notes = re.search(r"\\begin\s*\{tablenotes\}", inner)
            if notes:
                n_start, _ = find_end(inner, "tablenotes", notes.end())
                self._list(inner[notes.end() : n_start])
        if cap is not None and tab is not None and caption_pos > tab.start():
            add_caption()

    def _tabular(self, name: str, inner: str) -> None:
        q = 0
        if name in _TWO_ARG_TABULARS:
            _, q = read_arg(inner, q)  # width
        _, q = read_optional(inner, q)
        _, q = read_arg(inner, q)  # column specification
        rows = split_top(inner[q:], re.compile(r"\\\\(?:\s*\[[^\]]*\])?|\\tabularnewline\b"))
        t_index = len(self.tables)
        first = len(self.paragraphs)
        for row in rows:
            row = _ROW_RULES.sub(" ", row)
            for cell in split_top(row, re.compile(r"(?<!\\)&")):
                if cell.strip():
                    text, runs = self.inline.runs(cell)
                    if text:
                        self._add(text, runs, part="table", table_index=t_index)
        if len(self.paragraphs) > first:
            self.tables.append(TableBlock(table_index=t_index, first_par=first, last_par=len(self.paragraphs) - 1))


def pre_front(pre: str) -> str:
    """Front-matter commands written in the preamble (\\title, \\author ...), so the walker sees them."""
    rx = re.compile(r"\\(title|subtitle|author|affil|affiliation|address|institute|email|ead|thanks|keywords)(?![A-Za-z@])")
    out, p = [], 0
    while (m := rx.search(pre, p)) is not None:
        opt, q = read_optional(pre, m.end())
        arg, p = read_arg(pre, q)  # continue after the argument, so \\thanks inside \\author is not taken twice
        out.append(f"\\{m.group(1)}" + (f"[{opt}]" if opt else "") + "{" + arg + "}")
    return "\n".join(out)
