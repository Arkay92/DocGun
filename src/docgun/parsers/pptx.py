from __future__ import annotations

from pathlib import Path
from docgun.agents.confidence import text_confidence, table_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import BoundingBox, DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class PowerPointParser(DocumentParser):
    name = "python-pptx"
    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            from pptx import Presentation
        except ImportError as exc:
            raise OptionalDependencyError("python-pptx is required for PPTX parsing") from exc
        elements = []
        for page, slide in enumerate(Presentation(path).slides, 1):
            shapes = sorted(slide.shapes, key=lambda s: (s.top, s.left))
            for index, shape in enumerate(shapes, 1):
                loc = BoundingBox(page, float(shape.left), float(shape.top), float(shape.left + shape.width), float(shape.top + shape.height))
                if getattr(shape, "has_table", False):
                    rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                    elements.append(DocumentElement(f"slide-{page}-table-{index}", "table", None, table=rows, location=loc, confidence=table_confidence(rows), metadata={"parser": self.name, "slide": page, "order_index": index}))
                elif text := getattr(shape, "text", "").strip():
                    kind = "heading" if getattr(shape, "is_placeholder", False) and index == 1 else "paragraph"
                    elements.append(DocumentElement(f"slide-{page}-{index}", kind, text, location=loc, confidence=text_confidence(text, loc, element_type=kind), metadata={"parser": self.name, "slide": page, "order_index": index}))
        return IngestedDocument(inspection.sha256, inspection.source_name or path.name, inspection.mime_type, inspection.sha256, elements, {"parser": self.name, "slide_count": len(Presentation(path).slides)})
