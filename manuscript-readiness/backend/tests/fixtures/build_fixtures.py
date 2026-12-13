"""Build the synthetic test manuscripts (clean and planted versions) from the specs in specs/.

Every manuscript is synthetic: the text, data, authors, university and journals are invented.
Cited works are real, well-known publications whose DOIs were checked against Crossref when the
fixtures were written (see specs/README.md). The planted "reference that does not exist" is fictional.

Usage:  python -m tests.fixtures.build_fixtures      (writes tests/fixtures/generated/)
"""

from __future__ import annotations

import base64
import importlib
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import docx
from docx.shared import Cm

HERE = Path(__file__).resolve().parent
GENERATED = HERE / "generated"
SPEC_MODULES = ["m1_quant_en", "m2_conceptual_en", "m3_quant_ms", "m4_slr_en"]
FIXED_DATE = datetime(2026, 1, 15, 9, 0, tzinfo=UTC)

# A 1x1 white PNG, used as the figure image.
_PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC")

Block = tuple[str, Any]


@dataclass
class Planted:
    """One planted error: what it is, which rule codes should catch it, and how to plant it."""

    id: str
    error_type: str
    description: str
    expected: list[str]
    ops: list[tuple[Any, ...]]
    phase: int = 1
    note: str = ""


@dataclass
class Spec:
    id: str
    title: str
    language: str
    article_type: str
    profile: str
    author_names: list[str]
    blocks: list[Block]
    planted: list[Planted]
    metadata: dict[str, str] = field(default_factory=dict)


def load_spec(name: str) -> Spec:
    """Import a spec module and return its SPEC."""
    mod = importlib.import_module(f"tests.fixtures.specs.{name}")
    return mod.SPEC  # type: ignore[no-any-return]


def _block_text(block: Block) -> str:
    kind, value = block
    if kind == "table":
        return "\n".join(" | ".join(row) for row in value)
    return str(value) if value is not None else ""


def _find(blocks: list[Block], anchor: str) -> int:
    hits = [i for i, b in enumerate(blocks) if anchor in _block_text(b)]
    if len(hits) != 1:
        raise ValueError(f"anchor {anchor!r} found {len(hits)} times")
    return hits[0]


def apply_ops(blocks: list[Block], meta: dict[str, str], ops: list[tuple[Any, ...]]) -> None:
    """Apply planting operations in place."""
    for op in ops:
        kind = op[0]
        if kind == "replace":
            _, old, new = op
            i = _find(blocks, old)
            k, v = blocks[i]
            if k == "table":
                blocks[i] = (k, [[c.replace(old, new) for c in row] for row in v])
            else:
                blocks[i] = (k, v.replace(old, new, 1))
        elif kind == "insert_after":
            _, anchor, *new_blocks = op
            i = _find(blocks, anchor)
            blocks[i + 1 : i + 1] = list(new_blocks)
        elif kind == "insert_before":
            _, anchor, *new_blocks = op
            i = _find(blocks, anchor)
            blocks[i:i] = list(new_blocks)
        elif kind == "delete":
            del blocks[_find(blocks, op[1])]
        elif kind == "move_after":
            _, anchor, target = op
            b = blocks.pop(_find(blocks, anchor))
            j = _find(blocks, target)
            blocks.insert(j + 1, b)
        elif kind == "meta":
            meta[op[1]] = op[2]
        else:
            raise ValueError(f"unknown op {kind}")


_ITALIC = re.compile(r"<i>(.*?)</i>")


def _add_runs(par: Any, text: str) -> None:
    pos = 0
    for m in _ITALIC.finditer(text):
        if m.start() > pos:
            par.add_run(text[pos : m.start()])
        par.add_run(m.group(1)).italic = True
        pos = m.end()
    if pos < len(text):
        par.add_run(text[pos:])


def render(blocks: list[Block], meta: dict[str, str]) -> bytes:
    """Write blocks to a .docx file and return its bytes."""
    d = docx.Document()
    for kind, value in blocks:
        if kind == "title":
            _add_runs(d.add_paragraph(style="Title"), value)
        elif kind in ("h1", "h2", "h3"):
            _add_runs(d.add_paragraph(style=f"Heading {kind[1]}"), value)
        elif kind == "p":
            _add_runs(d.add_paragraph(), value)
        elif kind == "bullet":
            _add_runs(d.add_paragraph(style="List Bullet"), value)
        elif kind == "caption":
            _add_runs(d.add_paragraph(style="Caption"), value)
        elif kind == "figure":
            d.add_paragraph().add_run().add_picture(io.BytesIO(_PNG), width=Cm(8))
        elif kind == "table":
            rows = value
            table = d.add_table(rows=len(rows), cols=len(rows[0]))
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    table.cell(r, c).text = cell
        else:
            raise ValueError(kind)
    cp = d.core_properties
    for name in ("author", "last_modified_by", "title", "subject", "keywords", "comments", "category"):
        setattr(cp, name, meta.get(name, ""))
    cp.created = cp.modified = FIXED_DATE
    cp.revision = 1
    if "company" in meta:
        _set_company(d, meta["company"])
    buf = io.BytesIO()
    d.save(buf)
    return _fixed_zip_times(buf.getvalue())


def _fixed_zip_times(data: bytes) -> bytes:
    """python-docx stamps each zip entry with the current time: rewrite them with FIXED_DATE so builds are identical."""
    stamp = FIXED_DATE.timetuple()[:6]
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            fixed = zipfile.ZipInfo(info.filename, date_time=stamp)
            fixed.compress_type = zipfile.ZIP_DEFLATED
            dst.writestr(fixed, src.read(info.filename))
    return out.getvalue()


def _set_company(d: Any, company: str) -> None:
    """python-docx has no app.xml API: set <Company> in the extended properties part, creating it if needed."""
    from lxml import etree

    ns = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    package = d.part.package
    part = next((p for p in package.iter_parts() if str(p.partname) == "/docProps/app.xml"), None)
    if part is None:
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part

        blob = f'<Properties xmlns="{ns}"/>'.encode()
        part = Part(
            PackURI("/docProps/app.xml"),
            "application/vnd.openxmlformats-officedocument.extended-properties+xml",
            blob,
            package,
        )
        package.relate_to(part, RT.EXTENDED_PROPERTIES)
    root = etree.fromstring(part.blob)
    el = root.find(f"{{{ns}}}Company")
    if el is None:
        el = etree.SubElement(root, f"{{{ns}}}Company")
    el.text = company
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def build_one(spec: Spec, planted: bool) -> bytes:
    """Render the clean or the planted version of one spec."""
    blocks = list(spec.blocks)
    meta = dict(spec.metadata)
    if planted:
        for p in spec.planted:
            apply_ops(blocks, meta, p.ops)
    return render(blocks, meta)


def build_all(out_dir: Path = GENERATED) -> dict[str, Any]:
    """Write every fixture and the manifest of planted errors. Returns the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {"fixtures": []}
    for name in SPEC_MODULES:
        spec = load_spec(name)
        clean, planted = build_one(spec, False), build_one(spec, True)
        (out_dir / f"{spec.id}_clean.docx").write_bytes(clean)
        (out_dir / f"{spec.id}_planted.docx").write_bytes(planted)
        manifest["fixtures"].append(
            {
                "id": spec.id,
                "title": spec.title,
                "language": spec.language,
                "article_type": spec.article_type,
                "profile": spec.profile,
                "author_names": spec.author_names,
                "clean": f"{spec.id}_clean.docx",
                "planted_file": f"{spec.id}_planted.docx",
                "planted": [
                    {
                        "id": p.id,
                        "error_type": p.error_type,
                        "description": p.description,
                        "expected": p.expected,
                        "phase": p.phase,
                        "note": p.note,
                    }
                    for p in spec.planted
                ],
            }
        )
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = build_all()
    for f in m["fixtures"]:
        print(f"{f['id']}: {len(f['planted'])} planted errors")
