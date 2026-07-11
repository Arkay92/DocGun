from __future__ import annotations

from pathlib import Path
import re

from docgun.agents.confidence import table_confidence, text_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class DocxParser(DocumentParser):
    name = "python-docx"

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            from docx import Document
            from docx.table import Table
            from docx.text.paragraph import Paragraph
        except ImportError as exc:
            raise OptionalDependencyError("python-docx is required for DOCX parsing") from exc

        document = Document(path)
        elements: list[DocumentElement] = []
        hierarchy: list[str] = []
        paragraph_index = 0
        table_index = 0
        order_index = 0

        for child in document.element.body.iterchildren():
            order_index += 1
            if child.tag.endswith("}p"):
                paragraph_index += 1
                paragraph = Paragraph(child, document)
                text = paragraph.text.strip()
                if not text:
                    continue
                style_name = paragraph.style.name if paragraph.style else ""
                heading_level = _heading_level(style_name)
                has_numbering = _has_numbering(paragraph)
                if heading_level:
                    element_type = "heading"
                elif has_numbering:
                    element_type = "list_item"
                else:
                    element_type = "paragraph"
                if heading_level:
                    hierarchy = hierarchy[: heading_level - 1]
                    hierarchy.append(text)
                metadata = {
                    "parser": self.name,
                    "style": style_name,
                    "order_index": order_index,
                    "paragraph_index": paragraph_index,
                    "list_item": has_numbering,
                }
                elements.append(
                    DocumentElement(
                        element_id=f"docx-p{paragraph_index}",
                        type=element_type,
                        text=text,
                        hierarchy=hierarchy.copy(),
                        metadata=metadata,
                        confidence=text_confidence(text, element_type=element_type),
                    )
                )
            elif child.tag.endswith("}tbl"):
                table_index += 1
                table = Table(child, document)
                rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
                elements.append(
                    DocumentElement(
                        element_id=f"docx-t{table_index}",
                        type="table",
                        text=None,
                        hierarchy=hierarchy.copy(),
                        table=rows,
                        metadata={
                            "parser": self.name,
                            "table_index": table_index,
                            "order_index": order_index,
                            "rows": len(rows),
                            "columns": max((len(row) for row in rows), default=0),
                            "style": table.style.name if table.style else None,
                        },
                        confidence=table_confidence(rows),
                    )
                )

        return IngestedDocument(
            document_id=inspection.sha256,
            source_name=inspection.source_name or path.name,
            mime_type=inspection.mime_type,
            sha256=inspection.sha256,
            elements=elements,
            metadata={"parser": self.name},
        )


def _heading_level(style_name: str) -> int | None:
    match = re.match(r"heading\s+([1-9])$", style_name.strip().lower())
    if not match:
        return None
    return int(match.group(1))


def _has_numbering(paragraph: object) -> bool:
    p_pr = getattr(paragraph._p, "pPr", None)
    return bool(p_pr is not None and p_pr.numPr is not None)
