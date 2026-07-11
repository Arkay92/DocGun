from __future__ import annotations

from pathlib import Path
from typing import Any

from docgun.agents.confidence import table_confidence, text_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import BoundingBox, DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class DoclingParser(DocumentParser):
    name = "docling"

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            from docling.document_converter import DocumentConverter
        except ImportError as exc:
            raise OptionalDependencyError("Install docgun[full] to enable Docling parsing") from exc

        source = DocumentConverter().convert(str(path)).document
        elements: list[DocumentElement] = []
        iterator = getattr(source, "iterate_items", None)
        if iterator is None:
            raise ValueError("Docling result does not expose structured document items")
        for index, entry in enumerate(iterator(), start=1):
            item = entry[0] if isinstance(entry, tuple) else entry
            kind = _element_kind(item)
            if kind is None:
                continue
            location, provenance = _provenance(item)
            text = getattr(item, "text", None)
            table = _table_data(item) if kind == "table" else None
            if not text and not table and kind not in {"image", "formula"}:
                continue
            confidence = table_confidence(table) if table else text_confidence(
                text, location, element_type="heading" if kind == "heading" else "paragraph"
            )
            elements.append(DocumentElement(
                element_id=f"docling-{index}", type=kind, text=text, table=table,
                location=location, confidence=confidence,
                metadata={"parser": self.name, "docling_label": str(getattr(item, "label", "")), "provenance": provenance},
            ))
        if not elements:
            raise ValueError("Docling returned no useful structured elements")
        return IngestedDocument(
            inspection.sha256, inspection.source_name or path.name, inspection.mime_type,
            inspection.sha256, elements, {"parser": self.name, "page_count": inspection.page_count},
        )


def _element_kind(item: Any) -> str | None:
    label = str(getattr(item, "label", item.__class__.__name__)).lower()
    if any(value in label for value in ("section_header", "title", "heading")):
        return "heading"
    if "table" in label:
        return "table"
    if any(value in label for value in ("picture", "image", "figure")):
        return "image"
    if any(value in label for value in ("formula", "equation")):
        return "formula"
    if any(value in label for value in ("text", "paragraph", "list_item", "caption", "code")):
        return "paragraph"
    return None


def _provenance(item: Any) -> tuple[BoundingBox | None, list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    location = None
    for prov in getattr(item, "prov", None) or []:
        page = getattr(prov, "page_no", None) or getattr(prov, "page", None)
        bbox = getattr(prov, "bbox", None)
        coords = [getattr(bbox, name, None) for name in ("l", "t", "r", "b")] if bbox else [None] * 4
        if bbox and all(value is None for value in coords):
            coords = [getattr(bbox, name, None) for name in ("x0", "y0", "x1", "y1")]
        record = {"page": page, "bbox": coords}
        records.append(record)
        if location is None and page is not None:
            location = BoundingBox(int(page), *coords)
    return location, records


def _table_data(item: Any) -> list[list[Any]] | None:
    exporter = getattr(item, "export_to_dataframe", None)
    if exporter:
        frame = exporter()
        columns = list(getattr(frame, "columns", []))
        values = getattr(frame, "values", None)
        rows = values.tolist() if values is not None else []
        return [columns, *rows] if columns else rows
    data = getattr(item, "data", None)
    grid = getattr(data, "grid", None)
    return grid if isinstance(grid, list) else None
