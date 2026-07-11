from __future__ import annotations

from pathlib import Path

from docgun.agents.confidence import table_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class PyArrowCSVParser(DocumentParser):
    name = "pyarrow"

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        try:
            import pyarrow.csv as pv
        except ImportError as exc:
            raise OptionalDependencyError("pyarrow is required for CSV parsing") from exc

        reader = pv.open_csv(path)
        elements: list[DocumentElement] = []
        batch_index = 0
        while True:
            try:
                batch = reader.read_next_batch()
            except StopIteration:
                break
            batch_index += 1
            rows = zip(*[column.to_pylist() for column in batch.itercolumns()])
            table = [list(row) for row in rows]
            elements.append(
                DocumentElement(
                    element_id=f"csv-{batch_index}",
                    type="table",
                    text=inspection.source_name or path.name,
                    table=table,
                    metadata={
                        "parser": self.name,
                        "batch_index": batch_index,
                        "rows": len(table),
                        "columns": batch.schema.names,
                        "includes_header": False,
                        "configured_encoding": "pyarrow-default",
                        "dialect_policy": "pyarrow-default",
                    },
                    confidence=table_confidence(table),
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
