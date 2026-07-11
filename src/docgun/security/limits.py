from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IngestionLimits:
    max_file_size_bytes: int = 100 * 1024 * 1024
    max_pdf_pages: int = 2_000
    max_workbook_sheets: int = 200
    max_sheet_cells: int = 5_000_000
