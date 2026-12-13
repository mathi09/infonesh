"""Numbering, cross-references, citations and the reference list for LaTeX input.

A first pass over the body numbers sections, figures, tables and equations the way LaTeX does, so that \\ref
and \\cref print the same numbers. Citations are rendered in the paper's citation mode, which is worked out
from natbib or biblatex options and the bibliography style (a heuristic: a journal's own style file can
differ). The reference list comes from thebibliography, a .bbl file, or the cited entries of the .bib files.
"""

from __future__ import annotations

import re
from typing import Any

from app.models.manuscript import ParseNote, TextRun
from app.parsing.latex_bib import BibItem, Rendered, names, natbib_label, parse_bib, parse_bibitems, render_entries
from app.parsing.latex_text import Inline, read_arg, tidy

MAX_NOTES_PER_KIND = 25
FIGURE_ENVS = {"figure", "wrapfigure", "SCfigure", "sidewaysfigure"}
TABLE_ENVS = {"table", "sidewaystable", "threeparttable", "wraptable", "SCtable"}
EQUATION_ENVS = {"equation", "align", "gather", "multline", "eqnarray", "flalign", "alignat", "dmath"}
_SCAN = re.compile(
    r"\\begin\s*\{(?P<benv>[^}]+)\}|\\end\s*\{(?P<eenv>[^}]+)\}"
    r"|\\(?P<sec>chapter|section|subsection|subsubsection)(?P<star>\*?)(?![A-Za-z@])"
    r"|\\label\s*\{(?P<label>[^}]*)\}|\\(?P<appendix>appendix)(?![A-Za-z@])|\\(?P<caption>caption)(?![A-Za-z@])"
)
_CITE_SCAN = re.compile(
    r"\\(?P<name>(?:no)?(?:[Cc]ite|[Pp]arencite|[Tt]extcite|[Aa]utocite|[Ff]ootcite|[Ss]martcite)\w*)\*?"
    r"(?:\s*\[[^\]]*\]){0,2}\s*\{(?P<keys>[^}]*)\}"
)
_AUTHOR_DATE_STYLES = {
    "plainnat", "abbrvnat", "apalike", "apa", "apacite", "apa6", "apa7", "agsm", "dcu", "kluwer", "chicago", "harvard",
    "jmb", "newapa", "elsarticle-harv", "spbasic", "model2-names", "model5-names", "cas-model2-names", "aer", "aea",
    "ecta", "jf", "rfs", "informs2014", "sageh", "tfcad", "tfs", "tfq", "apsr", "ama-harvard", "authordate1",
    "natbib", "chicago-authordate", "authoryear", "harvard-ref", "plainnat-doi",
}  # fmt: skip
_NUMERIC_STYLES = {
    "plain", "unsrt", "abbrv", "alpha", "ieeetr", "ieeetran", "vancouver", "unsrtnat", "elsarticle-num",
    "elsarticle-num-names", "model1-num-names", "splncs04", "splncs", "spmpsci", "spphys", "naturemag", "nature",
    "achemso", "acm", "siam", "ama", "nlm", "sagev", "mdpi", "numeric", "ieee", "phys", "chem-acs", "science",
}  # fmt: skip
_ALPHABETICAL_NUMERIC = {"plain", "abbrv", "alpha", "plainnat", "abbrvnat", "siam", "acm"}


class CitationMixin:
    """Methods of the LaTeX reader that deal with numbers, labels, citations and the reference list."""

    def _prescan(self, body: str) -> None:
        sec = [0, 0, 0]
        counters = {"figure": 0, "table": 0, "equation": 0}
        stack: list[tuple[str, int]] = []  # open float environments and their index in self.floats
        eq_env: list[str] = []
        last_section = ""
        appendix = False
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        for m in _SCAN.finditer(body):
            if m.group("benv"):
                name = m.group("benv").strip()
                base = name.rstrip("*")
                if base in FIGURE_ENVS | TABLE_ENVS or (base == "longtable" and not stack):
                    kind = "figure" if base in FIGURE_ENVS else "table"
                    self.floats.append(None)
                    stack.append((kind, len(self.floats) - 1))
                elif base in ("subfigure", "subtable", "minipage"):
                    stack.append(("sub", -1))
                elif base in EQUATION_ENVS:
                    if not name.endswith("*"):
                        counters["equation"] += 1
                    eq_env.append(name)
                elif base in ("appendices", "appendix"):
                    appendix = True
                    sec = [0, 0, 0]
            elif m.group("eenv"):
                base = m.group("eenv").strip().rstrip("*")
                if stack and (base in FIGURE_ENVS | TABLE_ENVS | {"longtable", "subfigure", "subtable", "minipage"}):
                    if base == "longtable" and stack[-1][0] != "table":
                        continue
                    stack.pop()
                elif eq_env and base == eq_env[-1].rstrip("*"):
                    eq_env.pop()
            elif m.group("sec"):
                if m.group("star"):
                    continue
                level = {"chapter": 0, "section": 0, "subsection": 1, "subsubsection": 2}[m.group("sec")]
                sec[level] += 1
                for i in range(level + 1, 3):
                    sec[i] = 0
                first = letters[(sec[0] - 1) % 26] if appendix else str(sec[0])
                last_section = ".".join([first, *[str(n) for n in sec[1 : level + 1]]])
            elif m.group("appendix"):
                appendix = True
                sec = [0, 0, 0]
            elif m.group("caption"):
                outer = next((s for s in reversed(stack) if s[0] != "sub"), None)
                if outer and self.floats[outer[1]] is None:
                    counters[outer[0]] += 1
                    self.floats[outer[1]] = f"{outer[0]}:{counters[outer[0]]}"
            elif m.group("label"):
                label = m.group("label").strip()
                outer = next((s for s in reversed(stack) if s[0] != "sub"), None)
                if outer and self.floats[outer[1]]:
                    kind, num = self.floats[outer[1]].split(":")  # type: ignore[union-attr]
                    self.labels[label] = (kind, num)
                elif eq_env:
                    self.labels[label] = ("equation", str(counters["equation"]))
                elif last_section:
                    self.labels[label] = ("appendix" if appendix else "section", last_section)

    def _mode(self, items: list[BibItem]) -> str:
        if items:
            labelled = sum(1 for i in items if natbib_label(i.label, self.inline))
            return "author_date" if labelled > len(items) / 2 else "numeric"
        hint = getattr(self, "mode_hint", None)
        if hint:
            return hint
        style = self.style.lower().replace("biblatex ", "")
        if style in _AUTHOR_DATE_STYLES or "harv" in style or "apa" in style or ("names" in style and "num" not in style):
            return "author_date"
        if style in _NUMERIC_STYLES or "num" in style or "ieee" in style:
            return "numeric"
        cls, opts = self.docclass
        if cls == "elsarticle":
            return "author_date" if "authoryear" in opts else "numeric"
        return "author_date" if self.natbib else "numeric"

    def _setup_citations(self, body: str) -> None:
        cited: list[str] = []
        nocite: list[str] = []
        for m in _CITE_SCAN.finditer(body):
            keys = [k.strip() for k in m.group("keys").split(",") if k.strip()]
            target = nocite if m.group("name").startswith("no") else cited
            target.extend(k for k in keys if k not in target)
        env = re.search(r"\\begin\s*\{thebibliography\}", body)
        wants_bib = re.search(r"\\(bibliography|addbibresource|printbibliography)(?![A-Za-z@])", body + self.src.text)
        items: list[BibItem] = []
        if env:
            self.bib_source = "thebibliography"
            _, q = read_arg(body, env.end())
            items = parse_bibitems(body[q:])
        elif wants_bib and self.src.bbl:
            self.bib_source = "bbl"
            items = parse_bibitems(self.src.bbl)
        self.mode = self._mode(items)
        if items:
            for n, item in enumerate(items, 1):
                lab = natbib_label(item.label, self.inline)
                r = Rendered(item.key, [], False, None, number=n)
                if lab:
                    r.fields = {"short": lab[0], "year": lab[1]}
                self.cite[item.key] = r
                self.list_items.append((item.key, item))
            return
        if not wants_bib:
            return
        files = self._bib_files(body)
        if not files:
            self.bib_source = "missing"
            requested = self._requested_bibs(body)
            self.notes.append(
                ParseNote(module="A05", code="latex_bib_missing", params={"files": ", ".join(requested) or ".bib"})
            )
            return
        self.bib_source = "bib"
        entries: dict[str, Any] = {}
        for text in files:
            for k, v in parse_bib(text).items():
                entries.setdefault(k, v)
        wanted = list(entries) if "*" in nocite else [k for k in [*cited, *nocite] if k != "*"]
        chosen = [entries[k] for k in wanted if k in entries]
        numeric = self.mode == "numeric"
        if numeric:
            style = self.style.lower().replace("biblatex ", "")
            alphabetical = style in _ALPHABETICAL_NUMERIC or (
                self.style.startswith("biblatex") and getattr(self, "biblatex_sorting", "nty") != "none"
            )
            if alphabetical:
                chosen = sorted(chosen, key=lambda e: _sort_key(e, self.inline))
        else:
            chosen = sorted(chosen, key=lambda e: _sort_key(e, self.inline))
        for r in render_entries(chosen, numeric, self.inline):
            self.cite[r.key] = r
            self.list_items.append((r.key, r))

    def _requested_bibs(self, body: str) -> list[str]:
        names: list[str] = []
        for m in re.finditer(r"\\bibliography\s*\{([^}]*)\}", body + "\n" + self.src.text):
            names += [n.strip() for n in m.group(1).split(",") if n.strip()]
        for m in re.finditer(r"\\addbibresource\s*(?:\[[^\]]*\])?\s*\{([^}]*)\}", self.src.text):
            names.append(m.group(1).strip())
        out = []
        for n in names:
            n = n if n.endswith(".bib") else n + ".bib"
            if n not in out:
                out.append(n)
        return out

    def _bib_files(self, body: str) -> list[str]:
        found = []
        by_base = {k.rsplit("/", 1)[-1]: v for k, v in self.src.bib.items()}
        for name in self._requested_bibs(body):
            text = self.src.bib.get(name) or by_base.get(name.rsplit("/", 1)[-1])
            if text is not None:
                found.append(text)
        return found

    def _cite(self, name: str, opts: list[str], keys: list[str]) -> str:
        lname = name.lower()
        rendered = []
        for k in keys:
            r = self.cite.get(k)
            if r is None:
                if self.bib_source != "missing" and k not in self.undefined_cites:
                    self.undefined_cites.append(k)
                    self._note_at("A05", "latex_undefined_citation", {"key": k})
                rendered.append(None)
            else:
                rendered.append(r)
        if all(r is None for r in rendered):
            return "[" + ", ".join(keys) + "]"
        pre, post = ("", opts[0]) if len(opts) == 1 else (opts[0], opts[1]) if len(opts) == 2 else ("", "")
        known = [r for r in rendered if r is not None]
        if lname.startswith("citeauthor"):
            return "; ".join(self._short(r, narrative=True) for r in known)
        if lname.startswith("citeyear"):
            years = ", ".join(self._year(r) for r in known)
            return f"({years})" if lname == "citeyearpar" else years
        narrative = lname.startswith(("citet", "textcite")) or (
            lname == "cite" and self.natbib and self.mode == "author_date"
        )
        if self.mode == "numeric":
            nums = ", ".join(str(r.number) for r in known)
            inner = ", ".join(x for x in (pre, nums, post) if x) if (pre or post) else nums
            if narrative:
                return " and ".join(f"{self._short(r, narrative=True)} [{r.number}]" for r in known)
            return f"[{inner}]"
        if narrative:
            parts = [f"{self._short(r, narrative=True)} ({self._year(r)}" for r in known]
            if post and parts:
                parts[-1] += f", {post}"
            return " and ".join(p + ")" for p in parts)
        body = "; ".join(f"{self._short(r)}, {self._year(r)}" for r in known)
        if pre:
            body = f"{pre} {body}"
        if post:
            body = f"{body}, {post}"
        if lname.startswith(("citealp", "citealt")):
            return body
        return f"({body})"

    @staticmethod
    def _short(r: Rendered, narrative: bool = False) -> str:
        if "short" in r.fields:
            return str(r.fields["short"])
        return r.short("and" if narrative else "&") or r.key

    @staticmethod
    def _year(r: Rendered) -> str:
        if "short" in r.fields:
            return str(r.fields.get("year") or "")
        return r.year_text()

    def _ref(self, name: str, label: str) -> str:
        hit = self.labels.get(label)
        if hit is None:
            if label not in self.undefined_refs:
                self.undefined_refs.append(label)
                self._note_at("A08", "latex_undefined_ref", {"label": label})
            return "??"
        kind, num = hit
        if name == "eqref":
            return f"({num})"
        if name in ("autoref", "cref", "Cref", "Autoref", "vref", "Vref", "labelcref"):
            word = {"figure": self.names["figure"], "table": self.names["table"], "equation": "Equation",
                    "section": "Section", "appendix": "Appendix"}[kind]  # fmt: skip
            return f"{word} {num}"
        return num

    def _note_at(self, module: str, code: str, params: dict[str, str]) -> None:
        same = [n for n in self.notes if n.code == code]
        if len(same) < MAX_NOTES_PER_KIND:
            self.notes.append(ParseNote(module=module, code=code, params=params, par_index=len(self.paragraphs)))

    def _final_notes(self) -> None:
        if self.bib_source == "bib" and self.bib_done:
            style = self.style or "LaTeX default"
            self.notes.append(ParseNote(module="A06", code="latex_generated_list", params={"style": style}))

    def _emit_bibliography(self, title: str | None = None) -> None:
        if self.bib_done or not self.list_items:
            return
        self.bib_done = True
        self._heading(title or self.names["references"])
        numeric = self.mode == "numeric"
        for key, item in self.list_items:
            if isinstance(item, Rendered):
                idx = self._add(item.text)
                self.ref_fields[idx] = dict(item.fields, year=item.year, year_suffix=item.suffix, key=key)
            else:
                text, runs = self.inline.runs(item.body)
                if not text:
                    continue
                r = self.cite.get(key)
                if numeric and r is not None and not item.label:
                    prefix = f"[{r.number}] "
                    runs = [TextRun(start=x.start + len(prefix), text=x.text, italic=x.italic) for x in runs]
                    runs.insert(0, TextRun(start=0, text=prefix))
                    text = prefix + text
                self._add(text, runs)


def _sort_key(e: Any, inline: Inline) -> tuple[str, str, str]:
    authors, _ = names(e.fields.get("author") or e.fields.get("editor") or "", inline)
    first = tidy(authors[0].last).lower() if authors else inline.plain(e.fields.get("title") or "").lower()
    rest = " ".join(a.last.lower() for a in authors[1:])
    return (first, rest, re.sub(r"\D", "", e.fields.get("year") or e.fields.get("date") or ""))
