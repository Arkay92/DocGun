from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

from docgun.agents.confidence import table_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class OpenPyXLParser(DocumentParser):
    name = "openpyxl"
    batch_size = 1_000

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            from openpyxl import load_workbook
            from openpyxl.utils import get_column_letter
        except ImportError as exc:
            raise OptionalDependencyError("openpyxl is required for XLSX parsing") from exc

        workbook = load_workbook(path, read_only=True, data_only=True)
        elements: list[DocumentElement] = []
        try:
            for sheet in workbook.worksheets:
                for batch_index, rows in enumerate(
                    _batched(sheet.iter_rows(values_only=True), self.batch_size),
                    start=1,
                ):
                    table = [_trim_trailing_empty_cells(list(row)) for row in rows]
                    if not any(any(cell not in (None, "") for cell in row) for row in table):
                        continue
                    max_columns = max((len(row) for row in table), default=0)
                    start_row = ((batch_index - 1) * self.batch_size) + 1
                    end_row = start_row + len(table) - 1
                    end_column = get_column_letter(max_columns) if max_columns else "A"
                    elements.append(
                        DocumentElement(
                            element_id=f"sheet-{sheet.title}-{batch_index}",
                            type="cell_range",
                            text=sheet.title,
                            table=table,
                            metadata={
                                "sheet": sheet.title,
                                "range": f"A{start_row}:{end_column}{end_row}",
                                "formula_mode": "cached_values",
                                "calculation_verified": False,
                                "rows": len(table),
                                "columns": max_columns,
                            },
                            confidence=table_confidence(table),
                        )
                    )
        finally:
            workbook.close()

        return IngestedDocument(
            document_id=inspection.sha256,
            source_name=inspection.source_name or path.name,
            mime_type=inspection.mime_type,
            sha256=inspection.sha256,
            elements=elements,
            metadata={
                "parser": self.name,
                "sheet_count": inspection.sheet_count,
                "formula_mode": "cached_values",
                "calculation_verified": False,
            },
        )


def _batched(iterator: Iterable[object], batch_size: int) -> Iterator[list[object]]:
    batch: list[object] = []
    for item in iterator:
        batch.append(item)
        if len(batch) == batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


def _trim_trailing_empty_cells(row: list[object]) -> list[object]:
    while row and row[-1] in (None, ""):
        row.pop()
    return row
