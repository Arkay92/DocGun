from __future__ import annotations

from pathlib import Path

from docgun.agents.confidence import table_confidence, text_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import BoundingBox, DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class PyMuPDFParser(DocumentParser):
    name = "pymupdf"

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            import pymupdf
        except ImportError as exc:
            raise OptionalDependencyError("PyMuPDF is required for PDF parsing") from exc

        elements: list[DocumentElement] = []
        with pymupdf.open(path) as document:
            for page_index, page in enumerate(document, start=1):
                table_bboxes = self._extract_tables(page, page_index, elements)
                blocks = page.get_text("blocks", sort=True)
                for block_index, block in enumerate(blocks, start=1):
                    x0, y0, x1, y1, text, *_ = block
                    clean = str(text).strip()
                    if not clean:
                        continue
                    if any(_overlap_ratio((x0, y0, x1, y1), bbox) >= 0.70 for bbox in table_bboxes):
                        continue
                    location = BoundingBox(page=page_index, x0=x0, y0=y0, x1=x1, y1=y1)
                    elements.append(
                        DocumentElement(
                            element_id=f"p{page_index}-b{block_index}",
                            type="paragraph",
                            text=clean,
                            location=location,
                            metadata={"parser": self.name},
                            confidence=text_confidence(clean, location, element_type="paragraph"),
                        )
                    )

        return IngestedDocument(
            document_id=inspection.sha256,
            source_name=inspection.source_name or path.name,
            mime_type=inspection.mime_type,
            sha256=inspection.sha256,
            elements=elements,
            metadata={"parser": self.name, "page_count": inspection.page_count},
        )

    def _extract_tables(self, page: object, page_index: int, elements: list[DocumentElement]) -> list[tuple[float, float, float, float]]:
        table_bboxes: list[tuple[float, float, float, float]] = []
        try:
            tables = page.find_tables()
        except Exception:
            return table_bboxes

        for table_index, table in enumerate(getattr(tables, "tables", []), start=1):
            rows = table.extract()
            bbox = tuple(table.bbox)
            table_bboxes.append(bbox)
            location = BoundingBox(
                page=page_index,
                x0=bbox[0],
                y0=bbox[1],
                x1=bbox[2],
                y1=bbox[3],
            )
            elements.append(
                DocumentElement(
                    element_id=f"p{page_index}-t{table_index}",
                    type="table",
                    text=None,
                    table=rows,
                    location=location,
                    metadata={
                        "parser": self.name,
                        "page": page_index,
                        "table_index": table_index,
                        "rows": len(rows),
                        "columns": max((len(row) for row in rows), default=0),
                    },
                    confidence=table_confidence(rows),
                )
            )
        return table_bboxes


def _overlap_ratio(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> float:
    ax0, ay0, ax1, ay1 = first
    bx0, by0, bx1, by1 = second
    intersection_width = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    intersection_height = max(0.0, min(ay1, by1) - max(ay0, by0))
    intersection_area = intersection_width * intersection_height
    first_area = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
    return intersection_area / first_area if first_area else 0.0
