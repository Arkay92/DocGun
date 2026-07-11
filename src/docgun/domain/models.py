from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


ElementType = Literal[
    "title",
    "heading",
    "paragraph",
    "list_item",
    "table",
    "image",
    "formula",
    "cell_range",
]


@dataclass(slots=True)
class BoundingBox:
    page: int | None
    x0: float | None = None
    y0: float | None = None
    x1: float | None = None
    y1: float | None = None


@dataclass(slots=True)
class DocumentElement:
    element_id: str
    type: ElementType
    text: str | None
    hierarchy: list[str] = field(default_factory=list)
    table: list[list[Any]] | None = None
    location: BoundingBox | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0


@dataclass(slots=True)
class IngestedDocument:
    document_id: str
    source_name: str
    mime_type: str
    sha256: str
    elements: list[DocumentElement]
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class FileInspection:
    mime_type: str
    extension: str
    size_bytes: int
    sha256: str
    source_name: str | None = None
    page_count: int | None = None
    sheet_count: int | None = None
    page_inspections: tuple[PageInspection, ...] = ()
    likely_scanned: bool = False
    encrypted: bool = False
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PageInspection:
    page_number: int
    character_count: int
    word_count: int
    image_count: int
    needs_vision: bool
