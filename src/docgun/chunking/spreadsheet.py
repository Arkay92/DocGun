from __future__ import annotations

from docgun.domain.models import DocumentElement


def chunk_sheet_rows(element: DocumentElement, rows_per_chunk: int = 100) -> list[list[list[object]]]:
    if not element.table:
        return []
    header = element.table[:1]
    body = element.table[1:]
    return [header + body[index : index + rows_per_chunk] for index in range(0, len(body), rows_per_chunk)]
