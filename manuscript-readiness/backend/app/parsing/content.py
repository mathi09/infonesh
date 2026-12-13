"""What a file reader hands to the parser, whatever the input format."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.manuscript import DocProperties, Paragraph, TableBlock


@dataclass
class DocumentContent:
    """Paragraphs in reading order, table ranges and file metadata."""

    paragraphs: list[Paragraph]
    tables: list[TableBlock]
    properties: DocProperties
