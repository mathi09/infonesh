"""Figure and table caption detection (English and Bahasa Melayu labels)."""

from __future__ import annotations

import re

from app.models.manuscript import FigTab, Manuscript

CAPTION = re.compile(r"^\s*(Figure|Fig\.|Table|Rajah|Jadual)\s+(\d+)\s*(?:[.:\-–]\s*)?(.*)$")
KIND = {"figure": "figure", "fig.": "figure", "rajah": "figure", "table": "table", "jadual": "table"}


def extract_figures_tables(ms: Manuscript) -> None:
    """Fill ms.figures_tables with caption paragraphs and the objects they label."""
    items: list[FigTab] = []
    skip = ms.excluded_pars(("references",))
    for p in ms.paragraphs:
        if p.part != "body" or p.index in skip:
            continue
        m = CAPTION.match(p.text)
        if not m or len(p.text.split()) > 60:
            continue
        is_caption_style = "caption" in p.style_name.lower()
        rest = m.group(3)
        if not is_caption_style and rest and rest[:1].islower():
            continue  # a sentence such as "Table 2 shows ..." rather than a caption
        if not is_caption_style and re.match(
            r"(shows|presents|illustrates|indicates|reports|menunjukkan|"
            r"memaparkan)\b",
            rest,
            re.IGNORECASE,
        ):
            continue
        kind = KIND[m.group(1).lower()]
        items.append(
            FigTab(
                kind=kind,
                label=f"{m.group(1)} {m.group(2)}",
                number=int(m.group(2)),  # type: ignore[arg-type]
                caption_par=p.index,
                caption_text=p.text.strip(),
            )
        )
    for ft in items:
        ft.object_par = _locate_object(ms, ft)
    ms.figures_tables = items


def _locate_object(ms: Manuscript, ft: FigTab) -> int | None:
    lo, hi = max(0, ft.caption_par - 3), min(len(ms.paragraphs), ft.caption_par + 4)
    best: int | None = None
    for i in range(lo, hi):
        p = ms.paragraphs[i]
        hit = (ft.kind == "figure" and p.has_image) or (ft.kind == "table" and p.part == "table")
        if hit and (best is None or abs(i - ft.caption_par) < abs(best - ft.caption_par)):
            best = i
    return best
