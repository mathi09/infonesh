"""LaTeX inline markup to plain text with italic and superscript runs.

Covers what a manuscript's prose uses: accents and special characters, quotes and dashes, emphasis, inline
maths (Greek letters, relations, R^2), citations and cross-references (through callbacks), footnotes (collected
separately) and the usual formatting commands. Display maths is not prose and is removed by the reader before
this runs. Nothing is evaluated: an unknown command keeps the text of its argument and loses the command.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from app.models.manuscript import TextRun

_ACCENTS = {
    "'": "́", "`": "̀", "^": "̂", '"': "̈", "~": "̃", "=": "̄", ".": "̇",
    "u": "̆", "v": "̌", "H": "̋", "c": "̧", "k": "̨", "r": "̊", "d": "̣",
    "b": "̱",
}  # fmt: skip
_SYMBOLS = {
    "ss": "ß", "aa": "å", "AA": "Å", "o": "ø", "O": "Ø", "ae": "æ", "AE": "Æ", "oe": "œ", "OE": "Œ", "l": "ł",
    "L": "Ł", "i": "ı", "j": "ȷ", "ldots": "…", "dots": "…", "textellipsis": "…", "textendash": "–",
    "textemdash": "—", "textquoteleft": "‘", "textquoteright": "’", "textquotedblleft": "“",
    "textquotedblright": "”", "S": "§", "P": "¶", "copyright": "©", "textcopyright": "©", "textregistered": "®",
    "texttrademark": "™", "pounds": "£", "euro": "€", "texteuro": "€", "textdegree": "°", "LaTeX": "LaTeX",
    "TeX": "TeX", "LaTeXe": "LaTeX2e", "textasciitilde": "~", "textasciicircum": "^", "textbackslash": "\\", "textbar": "|",
    "textless": "<", "textgreater": ">", "textbullet": "•", "dag": "†", "ddag": "‡", "textperthousand": "‰",
    "textpercent": "%", "quad": " ", "qquad": " ", "enspace": " ", "thinspace": " ", "space": " ",
    "newline": " ", "linebreak": " ", "slash": "/", "textunderscore": "_", "ensuremath": "",
}  # fmt: skip
_MATH = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
    "eta": "η", "theta": "θ", "vartheta": "θ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν",
    "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ",
    "chi": "χ", "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥",
    "neq": "≠", "ne": "≠", "times": "×", "pm": "±", "mp": "∓", "approx": "≈", "sim": "~", "simeq": "≃",
    "cdot": "·", "ldots": "…", "cdots": "…", "dots": "…", "infty": "∞", "rightarrow": "→", "to": "→",
    "leftarrow": "←", "Rightarrow": "⇒", "leftrightarrow": "↔", "propto": "∝", "in": "∈", "sum": "Σ",
    "prod": "Π", "partial": "∂", "nabla": "∇", "lt": "<", "gt": ">", "%": "%", "ell": "ℓ", "prime": "′",
    "circ": "°", "degree": "°", "equiv": "≡", "ll": "≪", "gg": "≫", "div": "÷", "quad": " ", "qquad": " ",
}  # fmt: skip
_SUP = str.maketrans("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ")
_SUP_OK = set("0123456789+-=()ni")
_ESCAPES = {"&": "&", "%": "%", "$": "$", "#": "#", "_": "_", "{": "{", "}": "}", " ": " ", ",": " ", ";": " ",
            ":": " ", "!": "", "/": "", "-": "", "@": "", "\\": " "}  # fmt: skip
_ITALIC_ARG = {"emph", "textit", "textsl", "mathit"}
_ITALIC_ON = {"it", "itshape", "sl", "slshape"}
_ITALIC_OFF = {"rm", "upshape", "normalfont", "sffamily", "ttfamily", "rmfamily"}
_TWO_ARGS_KEEP_SECOND = {"textcolor", "colorbox", "href", "foreignlanguage", "texorpdfstring"}
_URL = {"url", "path", "nolinkurl"}
# Commands whose text is in a later argument: (optional arguments before, braced arguments before the text).
_TEXT_IN_ARG = {"multicolumn": (0, 2), "multirow": (1, 2), "parbox": (1, 1), "rotatebox": (1, 1), "makecell": (1, 0),
                "shortstack": (1, 0), "raisebox": (0, 1), "captionof": (0, 1), "tablefootnote": (0, 0)}  # fmt: skip
# Commands dropped with their arguments: (number of optional [..] arguments allowed, number of {..} arguments).
_DROP: dict[str, tuple[int, int]] = {
    "label": (0, 1), "index": (1, 1), "glossary": (0, 1), "vspace": (0, 1), "hspace": (0, 1),
    "includegraphics": (1, 1), "setlength": (0, 2), "addtolength": (0, 2), "setcounter": (0, 2),
    "addcontentsline": (0, 3), "phantom": (0, 1), "hphantom": (0, 1), "vphantom": (0, 1), "rule": (1, 2),
    "fontsize": (0, 2), "color": (1, 1), "pagestyle": (0, 1), "thispagestyle": (0, 1), "linespread": (0, 1),
    "bibliographystyle": (0, 1), "nocite": (0, 1), "todo": (1, 1), "hypertarget": (0, 1), "pagenumbering": (0, 1),
    "enlargethispage": (0, 1), "captionsetup": (1, 1), "graphicspath": (0, 1), "usepackage": (1, 1),
    "orcid": (0, 1), "orcidlink": (0, 1), "ORCID": (0, 1), "corref": (0, 1), "fnref": (0, 1), "cortext": (1, 1),
    "fntext": (1, 1), "tnoteref": (0, 1), "tnotetext": (1, 1), "markboth": (0, 2), "markright": (0, 1),
    "settowidth": (0, 2), "resizebox": (0, 2), "scalebox": (0, 1),
}  # fmt: skip
_NO_OUTPUT = {
    "centering", "raggedright", "raggedleft", "noindent", "indent", "small", "footnotesize", "scriptsize", "tiny",
    "large", "Large", "LARGE", "huge", "Huge", "normalsize", "bfseries", "mdseries", "selectfont", "protect",
    "relax", "newpage", "clearpage", "cleardoublepage", "pagebreak", "nopagebreak", "medskip", "bigskip",
    "smallskip", "hfill", "vfill", "break", "maketitle", "tableofcontents", "listoffigures", "listoftables",
    "sep", "and", "hline", "toprule", "midrule", "bottomrule", "endfirsthead", "endhead", "endfoot",
    "endlastfoot", "item", "par", "nobreak", "allowbreak", "frenchspacing", "sloppy", "fussy", "strut",
    "displaystyle", "textstyle", "left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr",
    "limits", "nolimits", "notag", "nonumber", "linenumbers", "doublespacing", "onehalfspacing", "singlespacing",
}  # fmt: skip
_CITE = re.compile(r"(?:[Cc]ite|[Pp]arencite|[Tt]extcite|[Aa]utocite|[Ff]ootcite|[Ss]martcite|[Ff]ullcite)\w*")
_REF = {"ref", "autoref", "cref", "Cref", "eqref", "pageref", "nameref", "vref", "Vref", "Autoref", "labelcref"}
_LETTERS = re.compile(r"[A-Za-z@]+")


@dataclass
class Seg:
    """A stretch of converted text with one formatting."""

    text: str
    italic: bool = False
    sup: bool = False


@dataclass
class Inline:
    """Converts inline LaTeX. Callbacks render citations and references; footnotes are collected."""

    cite: Callable[[str, list[str], list[str]], str] = lambda name, opts, keys: ""
    ref: Callable[[str, str], str] = lambda name, label: "??"
    footnotes: list[str] = field(default_factory=list)
    thanks: list[str] = field(default_factory=list)
    nocite: list[str] = field(default_factory=list)

    def plain(self, src: str) -> str:
        """Converted text without formatting."""
        return tidy("".join(s.text for s in self.segments(src)))

    def runs(self, src: str) -> tuple[str, list[TextRun]]:
        """Converted text and its italic / superscript runs (offsets into the returned text)."""
        merged: list[Seg] = []
        for seg in self.segments(src):
            if merged and merged[-1].italic == seg.italic and merged[-1].sup == seg.sup:
                merged[-1].text += seg.text
            else:
                merged.append(Seg(seg.text, seg.italic, seg.sup))
        # Collapse white space across run boundaries while keeping offsets right.
        text, runs, prev_space = "", [], True
        for seg in merged:
            out = []
            for ch in seg.text:
                if ch.isspace():
                    if prev_space:
                        continue
                    out.append(" ")
                    prev_space = True
                else:
                    out.append(ch)
                    prev_space = False
            piece = "".join(out)
            if piece:
                runs.append(TextRun(start=len(text), text=piece, italic=seg.italic, superscript=seg.sup))
                text += piece
        stripped = text.rstrip()
        if len(stripped) < len(text) and runs:
            cut = len(text) - len(stripped)
            last = runs[-1]
            last.text = last.text[: len(last.text) - cut] if len(last.text) > cut else ""
            if not last.text:
                runs.pop()
        return stripped, runs

    def segments(self, src: str, italic: bool = False) -> list[Seg]:
        """Convert one stretch of inline LaTeX; switches such as \\em last to the end of the group."""
        out: list[Seg] = []
        state = {"italic": italic}
        p, n = 0, len(src)
        buf: list[str] = []

        def emit(text: str, *, it: bool | None = None, sup: bool = False) -> None:
            if buf:
                out.append(Seg("".join(buf), state["italic"]))
                buf.clear()  # in place: _command holds the same list
            if text:
                out.append(Seg(text, state["italic"] if it is None else it, sup))

        while p < n:
            c = src[p]
            if c == "\\":
                p = self._command(src, p, state, out, emit, buf)
                continue
            if c == "{":
                end = match_brace(src, p)
                emit("")
                out.extend(self.segments(src[p + 1 : end], state["italic"]))
                p = end + 1
                continue
            if c == "}":
                p += 1
                continue
            if c == "$":
                double = src.startswith("$$", p)
                close = src.find("$$" if double else "$", p + (2 if double else 1))
                if close < 0:
                    close = n
                body = src[p + (2 if double else 1) : close]
                emit(math_text(body))
                p = close + (2 if double else 1)
                continue
            if c == "~":
                buf.append(" ")
            elif src.startswith("---", p):
                buf.append("—")
                p += 3
                continue
            elif src.startswith("--", p):
                buf.append("–")
                p += 2
                continue
            elif src.startswith("``", p):
                buf.append("“")
                p += 2
                continue
            elif src.startswith("''", p):
                buf.append("”")
                p += 2
                continue
            elif c == "`":
                buf.append("‘")
            elif c in "\n\t\r":
                buf.append(" ")
            else:
                buf.append(c)
            p += 1
        emit("")
        return out

    def _command(
        self, src: str, p: int, state: dict[str, bool], out: list[Seg], emit: Callable[..., None], buf: list[str]
    ) -> int:
        n = len(src)
        if p + 1 >= n:
            return n
        nxt = src[p + 1]
        if nxt in "()":  # \( maths \)
            close = src.find("\\)", p + 2)
            close = n if close < 0 else close
            emit(math_text(src[p + 2 : close]))
            return close + 2
        if nxt == "[":  # \[ display maths \] left in inline text: not prose
            close = src.find("\\]", p + 2)
            return n if close < 0 else close + 2
        if nxt in _ACCENTS and not (nxt.isalpha() and p + 2 < n and src[p + 2].isalpha()):
            arg, q = read_arg(src, p + 2)
            base = self.plain(arg) if arg else ""
            emit("")
            buf.append(unicodedata.normalize("NFC", (base[:1] + _ACCENTS[nxt] + base[1:]) if base else ""))
            return q
        if nxt in _ESCAPES:
            q = p + 2
            if nxt == "\\":  # line break: \\ or \\* with an optional [length]
                q = skip_star(src, q)
                _, q = read_optional(src, q)
            buf.append(_ESCAPES[nxt])
            return q
        m = _LETTERS.match(src, p + 1)
        if not m:
            buf.append(nxt)
            return p + 2
        name, q = m.group(0), m.end()
        q = skip_star(src, q)
        if name in _ITALIC_ARG:
            arg, q = read_arg(src, q)
            emit("")
            italic = not state["italic"] if name == "emph" else True
            out.extend(self.segments(arg, italic))
            return q
        if name == "em":
            emit("")
            state["italic"] = not state["italic"]
            return q
        if name in _ITALIC_ON or name in _ITALIC_OFF:
            emit("")
            state["italic"] = name in _ITALIC_ON
            return q
        if name in ("textsuperscript", "textsuperscr"):
            arg, q = read_arg(src, q)
            emit(self.plain(arg), sup=True)
            return q
        if name in ("footnote", "footnotetext"):
            _, q = read_optional(src, q)
            arg, q = read_arg(src, q)
            self.footnotes.append(self.plain(arg))
            return q
        if name == "thanks":
            arg, q = read_arg(src, q)
            self.thanks.append(self.plain(arg))
            return q
        if name == "nocite":
            arg, q = read_arg(src, q)
            self.nocite.extend(k.strip() for k in arg.split(",") if k.strip())
            return q
        if _CITE.fullmatch(name):
            opts: list[str] = []
            for _ in range(2):
                opt, q2 = read_optional(src, q)
                if q2 == q:
                    break
                opts.append(self.plain(opt))
                q = q2
            arg, q = read_arg(src, q)
            keys = [k.strip() for k in arg.split(",") if k.strip()]
            emit(self.cite(name, opts, keys))
            return q
        if name in _REF:
            arg, q = read_arg(src, q)
            emit(self.ref(name, arg.split(",")[0].strip()))
            return q
        if name in _URL:
            arg, q = read_arg(src, q)
            emit(arg.strip())
            return q
        if name == "doi":
            arg, q = read_arg(src, q)
            emit("https://doi.org/" + arg.strip())
            return q
        if name in _TEXT_IN_ARG:
            n_opt, n_before = _TEXT_IN_ARG[name]
            for _ in range(n_opt):
                _, q = read_optional(src, q)
            for _ in range(n_before):
                _, q = read_arg(src, q)
            while True:  # \raisebox{h}[d][t]{text}
                _, q2 = read_optional(src, q)
                if q2 == q:
                    break
                q = q2
            arg, q = read_arg(src, q)
            emit("")
            out.extend(self.segments(arg, state["italic"]))
            return q
        if name in _TWO_ARGS_KEEP_SECOND:
            _, q = read_optional(src, q)
            _, q = read_arg(src, q)
            arg, q = read_arg(src, q)
            emit("")
            out.extend(self.segments(arg, state["italic"]))
            return q
        if name in _DROP:
            n_opt, n_arg = _DROP[name]
            for _ in range(n_opt):
                _, q = read_optional(src, q)
            for _ in range(n_arg):
                _, q = read_arg(src, q)
            return q
        if name in _SYMBOLS:
            buf.append(_SYMBOLS[name])
            return skip_control_space(src, q)
        if name in _NO_OUTPUT:
            return skip_control_space(src, q)
        # Anything else: keep the text of a braced argument, drop the command.
        q2 = q
        while True:
            _, q3 = read_optional(src, q2)
            if q3 == q2:
                break
            q2 = q3
        if q2 < n and src[q2] == "{":
            arg, q2 = read_arg(src, q2)
            emit("")
            out.extend(self.segments(arg, state["italic"]))
            return q2
        return skip_control_space(src, q)


def math_text(src: str) -> str:
    """Inline maths as readable text: '$R^2 = .45$' -> 'R² = .45', '$\\beta = 0.32$' -> 'β = 0.32'."""
    out: list[str] = []
    p, n = 0, len(src)
    while p < n:
        c = src[p]
        if c == "\\":
            m = _LETTERS.match(src, p + 1)
            if not m:
                if p + 1 < n:
                    out.append({",": " ", ";": " ", ":": " ", "!": "", " ": " ", "\\": " "}.get(src[p + 1], src[p + 1]))
                p += 2
                continue
            name, q = m.group(0), m.end()
            if name == "frac" or name in ("dfrac", "tfrac"):
                a, q = read_arg(src, q)
                b, q = read_arg(src, q)
                out.append(f"{math_text(a)}/{math_text(b)}")
            elif name == "sqrt":
                _, q = read_optional(src, q)
                a, q = read_arg(src, q)
                out.append("√" + math_text(a))
            elif name in _MATH:
                out.append(_MATH[name])
            elif name in _NO_OUTPUT:
                pass
            elif q < n and src[q] == "{":  # \text{..}, \mathrm{..}, \hat{..} and the like keep their argument
                a, q = read_arg(src, q)
                out.append(math_text(a) if name not in ("text", "textrm", "mbox", "textit") else Inline().plain(a))
            p = q
            continue
        if c in "^_":
            a, q = read_arg(src, p + 1)
            inner = math_text(a)
            if c == "^":
                out.append(inner.translate(_SUP) if inner and set(inner) <= _SUP_OK else "^" + inner)
            else:
                out.append(inner)
            p = q
            continue
        if c in "{}":
            p += 1
            continue
        out.append(" " if c in "&~" else c)
        p += 1
    return re.sub(r"\s+", " ", "".join(out)).strip()


def tidy(text: str) -> str:
    """Collapse white space."""
    return re.sub(r"\s+", " ", text).strip()


def match_brace(src: str, p: int) -> int:
    """Index of the brace closing the one at p (or the end of the text)."""
    depth = 0
    i = p
    while i < len(src):
        c = src[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(src) - 1


def skip_space(src: str, p: int) -> int:
    while p < len(src) and src[p] in " \t\n\r":
        p += 1
    return p


def skip_control_space(src: str, p: int) -> int:
    """After a command word, TeX ignores the following spaces; one is kept so words stay apart."""
    return p


def skip_star(src: str, p: int) -> int:
    return p + 1 if p < len(src) and src[p] == "*" else p


def read_arg(src: str, p: int) -> tuple[str, int]:
    """A mandatory argument: a braced group, or a single character or command."""
    p = skip_space(src, p)
    if p >= len(src):
        return "", p
    if src[p] == "{":
        end = match_brace(src, p)
        return src[p + 1 : end], end + 1
    if src[p] == "\\":
        m = _LETTERS.match(src, p + 1)
        end = m.end() if m else p + 2
        return src[p:end], end
    return src[p], p + 1


def read_optional(src: str, p: int) -> tuple[str, int]:
    """An optional [argument], or ('', p) when there is none. Brackets inside braces do not count."""
    q = skip_space(src, p)
    if q >= len(src) or src[q] != "[":
        return "", p
    depth, i = 0, q + 1
    while i < len(src):
        c = src[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "]" and depth == 0:
            return src[q + 1 : i], i + 1
        i += 1
    return "", p


def find_end(src: str, name: str, p: int) -> tuple[int, int]:
    """(start, end) of the \\end{name} matching a \\begin{name} whose body starts at p."""
    rx = re.compile(r"\\(begin|end)\s*\{" + re.escape(name) + r"\}")
    depth = 1
    for m in rx.finditer(src, p):
        depth += 1 if m.group(1) == "begin" else -1
        if depth == 0:
            return m.start(), m.end()
    return len(src), len(src)


def split_top(src: str, sep: re.Pattern[str]) -> list[str]:
    """Split at a separator outside braces and outside nested environments."""
    parts, depth, env, start, i = [], 0, 0, 0, 0
    while i < len(src):
        c = src[i]
        if c == "\\":
            if src.startswith("\\begin", i):
                env += 1
            elif src.startswith("\\end", i):
                env -= 1
            elif depth == 0 and env == 0:
                m = sep.match(src, i)
                if m:
                    parts.append(src[start:i])
                    start = i = m.end()
                    continue
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0 and env == 0:
            m = sep.match(src, i)
            if m:
                parts.append(src[start:i])
                start = i = m.end()
                continue
        i += 1
    parts.append(src[start:])
    return parts


def keyvals(text: str) -> dict[str, str]:
    out = {}
    for part in split_top(text, re.compile(",")):
        k, sep, v = part.partition("=")
        if sep:
            v = v.strip()
            if v.startswith("{") and v.endswith("}"):
                v = v[1:-1]
            out[k.strip().lower()] = v
    return out
