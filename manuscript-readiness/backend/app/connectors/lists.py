"""Indexing list files uploaded by the Master Admin (SJR, Master Journal List, Scopus discontinued, hijacked).

Rows are stored by ISSN with the columns named in config/indexing_lists.yaml. A newly loaded file replaces the
previous file of the same type. Each match carries the file name and the date it was loaded.
"""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.connectors.issn import find_issn, normalise
from app.core.yaml_config import ConfigBundle
from app.models.orm import IndexingList, IndexingListEntry


class ListFormatError(ValueError):
    """The file has none of the expected ISSN columns."""


def _rows_from_file(path: Path, delimiter: str | None) -> list[dict[str, str]]:
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        rows = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows, [])]
        out = [{header[i]: "" if v is None else str(v) for i, v in enumerate(r) if i < len(header)} for r in rows]
        wb.close()
        return out
    raw = path.read_bytes().decode("utf-8-sig", errors="replace")
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(raw[:5000], delimiters=",;\t").delimiter
        except csv.Error:
            delimiter = ","
    return [
        {(k or "").strip(): (v or "") for k, v in row.items()}
        for row in csv.DictReader(io.StringIO(raw), delimiter=delimiter)
    ]


def _pick(row: dict[str, str], names: list[str]) -> list[str]:
    lower = {k.lower(): v for k, v in row.items()}
    return [lower[n.lower()] for n in names if lower.get(n.lower())]


def row_issns(value: str) -> list[str]:
    """ISSNs in a cell: '1234-5678', '12345678' and '15424863, 00079235' (SCImago style) all work."""
    found: list[str] = []
    for part in value.replace(";", ",").split(","):
        part = part.strip()
        n = normalise(part) or find_issn(part)
        if n and n not in found:
            found.append(n)
    return found


def load_list_file(
    db: Session,
    config: ConfigBundle,
    list_type: str,
    path: Path,
    loaded_by: str | None,
    source_note: str | None = None,
    file_date: date | None = None,
) -> IndexingList:
    """Load one file. Raises ListFormatError when no expected ISSN column is present."""
    spec = (config.get_path("indexing_lists:lists", {}) or {}).get(list_type)
    if spec is None:
        raise ValueError(f"Unknown list type {list_type!r}")
    rows = _rows_from_file(path, spec.get("delimiter"))
    issn_cols = spec.get("issn_columns") or []
    if rows and not any(c.lower() in {k.lower() for k in rows[0]} for c in issn_cols):
        raise ListFormatError(f"None of the ISSN columns {issn_cols} is in the file. Columns found: {list(rows[0])[:15]}")
    for old in db.scalars(select(IndexingList).where(IndexingList.list_type == list_type, IndexingList.active.is_(True))):
        old.active = False
        db.execute(delete(IndexingListEntry).where(IndexingListEntry.list_id == old.id))
    lst = IndexingList(
        list_type=list_type, file_name=path.name, source_note=source_note, file_date=file_date, loaded_by=loaded_by
    )
    db.add(lst)
    db.flush()
    count = 0
    keep = spec.get("keep_columns") or []
    for row in rows:
        issns: list[str] = []
        for cell in _pick(row, issn_cols):
            issns += [i for i in row_issns(cell) if i not in issns]
        if not issns:
            continue
        title = next(iter(_pick(row, spec.get("title_columns") or [])), None)
        data = {k: v for k, v in row.items() if k.lower() in {c.lower() for c in keep} and v}
        for issn in issns:
            db.add(IndexingListEntry(list_id=lst.id, issn=issn, title=title, data=data))
        count += 1
    lst.row_count = count
    db.flush()
    return lst


def lookup(db: Session, list_type: str, issns: list[str]) -> tuple[IndexingList | None, IndexingListEntry | None]:
    """The active list of a type (None when not loaded) and the matching row (None when not listed)."""
    lst = db.scalars(
        select(IndexingList)
        .where(IndexingList.list_type == list_type, IndexingList.active.is_(True))
        .order_by(IndexingList.loaded_at.desc())
    ).first()
    if lst is None or not issns:
        return lst, None
    entry = db.scalars(
        select(IndexingListEntry).where(IndexingListEntry.list_id == lst.id, IndexingListEntry.issn.in_(issns))
    ).first()
    return lst, entry


def list_summary(db: Session) -> list[dict[str, Any]]:
    """Loaded lists, for the admin page and the report's source notes."""
    return [
        {
            "list_type": lst.list_type,
            "file_name": lst.file_name,
            "file_date": lst.file_date.isoformat() if lst.file_date else None,
            "loaded_at": lst.loaded_at.isoformat(),
            "row_count": lst.row_count,
            "source_note": lst.source_note,
        }
        for lst in db.scalars(select(IndexingList).where(IndexingList.active.is_(True)).order_by(IndexingList.list_type))
    ]
