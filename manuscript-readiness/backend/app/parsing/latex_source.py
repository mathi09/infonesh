"""LaTeX sources: one .tex file, or a whole project exported as .zip (for example from Overleaf).

Only text is read, in memory. Nothing is compiled or run, no member is written to disk, and in a .zip only
.tex, .bib and .bbl members are opened; figures and other files are ignored. Archives with encrypted members,
absolute paths or '..' in a path, too many members or an unusual compression ratio are refused.

The main file is the one with \\documentclass and \\begin{document}. \\input, \\include, \\subfile and \\import are
expanded from the archive (relative to the main file's folder, as TeX does), up to a fixed depth. A file named
but not in the upload is listed in missing_inputs, so the report can say which text was not checked.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from dataclasses import dataclass, field

from app.core.upload_errors import UploadRejected

TEXT_EXTENSIONS = (".tex", ".bib", ".bbl")
MAX_MEMBERS = 2000
MAX_TEXT_BYTES = 20 * 1024 * 1024  # all text members together, uncompressed
MAX_RATIO = 200  # uncompressed / compressed size of one member
MAX_DEPTH = 8
MAX_EXPANDED_CHARS = 5_000_000
_MAIN_NAMES = ("main.tex", "manuscript.tex", "paper.tex", "article.tex")
_DOCCLASS = re.compile(r"\\documentclass\b")
_BEGIN_DOC = re.compile(r"\\begin\s*\{document\}")
_INPUT = re.compile(
    r"\\(?:input|include|subfile|includeonly)\s*\{([^}]*)\}"
    r"|\\(?:sub)?import\*?\s*\{([^}]*)\}\s*\{([^}]*)\}"
    r"|\\input\s+([A-Za-z0-9_./-]+)"
)
# A block that fills whole lines goes with its line break, so that removing it does not leave a blank line
# (which LaTeX would read as a paragraph break).
_COMMENT_ENV = re.compile(r"(^[ \t]*)?\\begin\s*\{comment\}.*?\\end\s*\{comment\}(?(1)[ \t]*\n?)", re.DOTALL | re.MULTILINE)
_IFFALSE = re.compile(r"(^[ \t]*)?\\iffalse\b.*?\\fi\b(?(1)[ \t]*\n?)", re.DOTALL | re.MULTILINE)


@dataclass
class LatexSource:
    """The main file with its inputs expanded and comments removed, plus bibliography files."""

    main_name: str
    text: str
    bib: dict[str, str] = field(default_factory=dict)
    bbl: str | None = None
    missing_inputs: list[str] = field(default_factory=list)
    is_archive: bool = False


def decode(data: bytes) -> str:
    """UTF-8 first (with or without BOM), then Windows-1252, then Latin-1, which never fails."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _rejoin(lines: list[str]) -> list[str]:
    """Remove % comments as TeX does: an unescaped % ends the line and joins it to the next one."""
    out: list[str] = []
    join = False
    for raw in lines:
        line = raw.lstrip(" \t") if join else raw
        cut = _comment_at(line)
        if cut is None:
            out.append(line + "\n")
            join = False
            continue
        kept = line[:cut]
        if not kept.strip():
            join = True  # a comment-only line disappears entirely
            continue
        out.append(kept)
        join = True
    return out


def _comment_at(line: str) -> int | None:
    i = 0
    while i < len(line):
        if line[i] == "\\":
            i += 2
            continue
        if line[i] == "%":
            return i
        i += 1
    return None


def clean_source(text: str) -> str:
    """Comments, comment environments and \\iffalse blocks removed."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(_rejoin(text.split("\n")))
    text = _COMMENT_ENV.sub("", text)
    return _IFFALSE.sub("", text)


def _safe_name(name: str) -> str:
    if name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name):
        raise UploadRejected("upload.latex_bad_archive", {})
    norm = posixpath.normpath(name.replace("\\", "/"))
    if norm == ".." or norm.startswith("../") or "/../" in norm:
        raise UploadRejected("upload.latex_bad_archive", {})
    return norm


def read_archive(data: bytes) -> dict[str, str]:
    """The text members of a project .zip, by normalised path. Raises UploadRejected when it must be refused."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UploadRejected("upload.latex_bad_archive", {}) from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_MEMBERS:
            raise UploadRejected("upload.latex_bad_archive", {})
        if any(i.filename == "word/document.xml" for i in infos):
            raise UploadRejected("upload.wrong_type", {})  # a Word file renamed to .zip
        files: dict[str, str] = {}
        total = 0
        for info in infos:
            if info.is_dir():
                continue
            name = _safe_name(info.filename)
            base = posixpath.basename(name)
            if name.startswith("__MACOSX/") or base.startswith("."):
                continue
            if not name.lower().endswith(TEXT_EXTENSIONS):
                continue
            if info.flag_bits & 0x1:
                raise UploadRejected("upload.latex_bad_archive", {})
            if info.file_size > 1024 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
                raise UploadRejected("upload.latex_bad_archive", {})
            total += info.file_size
            if total > MAX_TEXT_BYTES:
                raise UploadRejected("upload.latex_bad_archive", {})
            files[name] = decode(zf.read(info))
        return files


def _referenced(text: str) -> set[str]:
    names: set[str] = set()
    for m in _INPUT.finditer(text):
        if m.group(1):
            names.update(n.strip() for n in m.group(1).split(","))
        elif m.group(3):
            names.add(posixpath.join(m.group(2).strip(), m.group(3).strip()))
        elif m.group(4):
            names.add(m.group(4))
    return {posixpath.normpath(n if n.endswith(".tex") else n + ".tex") for n in names if n}


def choose_main(tex: dict[str, str]) -> str:
    """The main .tex file of a project."""
    candidates = [n for n, t in tex.items() if _DOCCLASS.search(t) and _BEGIN_DOC.search(t)]
    if not candidates:
        raise UploadRejected("upload.latex_no_main", {})
    if len(candidates) == 1:
        return candidates[0]
    referenced = set().union(*(_referenced(clean_source(tex[n])) for n in tex))
    top = [n for n in candidates if n not in referenced] or candidates
    named = [n for n in top if posixpath.basename(n).lower() in _MAIN_NAMES]
    pool = named or top
    return min(pool, key=lambda n: (n.count("/"), -len(tex[n]), n))


def _resolve(name: str, here: str, root: str, files: dict[str, str]) -> str | None:
    name = name.strip().strip('"')
    for cand in (name, name + ".tex"):
        for base in (root, here, ""):
            path = posixpath.normpath(posixpath.join(base, cand)) if base else posixpath.normpath(cand)
            if path in files:
                return path
    return None


def expand(text: str, here: str, root: str, files: dict[str, str], missing: list[str], depth: int = 0) -> str:
    """Replace \\input and friends with the named file's text (comments already removed)."""

    def repl(m: re.Match[str]) -> str:
        if m.group(0).startswith("\\includeonly"):
            return ""
        if m.group(3):
            target, base = m.group(3), posixpath.join(here, m.group(2).strip())
        else:
            target, base = (m.group(1) or m.group(4) or "").strip(), here
        if not target:
            return ""
        path = _resolve(target, base, root, files)
        if path is None or depth >= MAX_DEPTH:
            missing.append(target if target.endswith(".tex") or "." in posixpath.basename(target) else target + ".tex")
            return ""
        inner = clean_source(files[path])
        return "\n" + expand(inner, posixpath.dirname(path), root, files, missing, depth + 1) + "\n"

    out = _INPUT.sub(repl, text)
    return out[:MAX_EXPANDED_CHARS]


def load_source(data: bytes) -> LatexSource:
    """Read a .tex file or a project .zip."""
    if data[:2] == b"PK":
        files = read_archive(data)
        tex = {n: t for n, t in files.items() if n.lower().endswith(".tex")}
        main = choose_main(tex)
        missing: list[str] = []
        root = posixpath.dirname(main)
        text = expand(clean_source(tex[main]), root, root, files, missing)
        bib = {n: t for n, t in files.items() if n.lower().endswith(".bib")}
        stem = main[:-4]
        bbl = files.get(stem + ".bbl") or next((t for n, t in files.items() if n.lower().endswith(".bbl")), None)
        return LatexSource(main, text, bib, bbl, sorted(set(missing)), is_archive=True)
    text = decode(data)
    if "\x00" in text:
        raise UploadRejected("upload.latex_not_tex", {})
    missing = []
    expanded = expand(clean_source(text), "", "", {}, missing)
    return LatexSource("main.tex", expanded, {}, None, sorted(set(missing)))


def looks_like_latex(data: bytes) -> bool:
    """True for LaTeX source text (checked by content, not by file name)."""
    head = data[:200_000]
    if b"\x00" in head:
        return False
    return bool(re.search(rb"\\documentclass|\\begin\s*\{document\}|\\section\*?\s*\{", head))
