from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path

from docgun.domain.errors import (
    OptionalDependencyError,
    PDFPageLimitExceeded,
    WorkbookSheetLimitExceeded,
    WorksheetCellLimitExceeded,
)
from docgun.domain.models import FileInspection, PageInspection
from docgun.security.limits import IngestionLimits
from docgun.security.validation import validate_file_signature, validate_file_size


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_file(
    path: Path,
    limits: IngestionLimits | None = None,
    source_name: str | None = None,
) -> FileInspection:
    limits = limits or IngestionLimits()
    validate_file_size(path, limits)
    validate_file_signature(path)

    suffix = path.suffix.lower()
    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    warnings: list[str] = []
    page_count: int | None = None
    sheet_count: int | None = None
    page_inspections: tuple[PageInspection, ...] = ()
    likely_scanned = False
    encrypted = False

    if suffix == ".pdf":
        pdf_info, encrypted = inspect_pdf(path)
        page_inspections = tuple(pdf_info)
        page_count = len(page_inspections)
        if page_count > limits.max_pdf_pages:
            raise PDFPageLimitExceeded(
                f"{path.name} has {page_count} pages, exceeding limit {limits.max_pdf_pages}"
            )
        likely_scanned = bool(page_inspections) and all(
            page.needs_vision for page in page_inspections
        )
    elif suffix in {".xlsx", ".xlsm"}:
        sheet_count = inspect_workbook(path, limits)

    return FileInspection(
        mime_type=mime_type,
        extension=suffix,
        size_bytes=path.stat().st_size,
        sha256=sha256_file(path),
        source_name=source_name or path.name,
        page_count=page_count,
        sheet_count=sheet_count,
        page_inspections=page_inspections,
        likely_scanned=likely_scanned,
        encrypted=encrypted,
        warnings=tuple(warnings),
    )


def inspect_pdf(path: Path) -> tuple[list[PageInspection], bool]:
    try:
        import pymupdf
    except ImportError as exc:
        raise OptionalDependencyError("PyMuPDF is required for PDF inspection") from exc

    results: list[PageInspection] = []
    with pymupdf.open(path) as document:
        encrypted = bool(getattr(document, "is_encrypted", False) or getattr(document, "needs_pass", False))
        if encrypted:
            return results, True
        for index, page in enumerate(document):
            text = page.get_text("text").strip()
            words = page.get_text("words")
            images = page.get_images(full=True)
            usable_chars = sum(char.isprintable() for char in text)
            needs_vision = usable_chars < 80 and len(words) < 15 and len(images) > 0
            results.append(
                PageInspection(
                    page_number=index + 1,
                    character_count=usable_chars,
                    word_count=len(words),
                    image_count=len(images),
                    needs_vision=needs_vision,
                )
            )
    return results, False


def inspect_workbook(path: Path, limits: IngestionLimits) -> int:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise OptionalDependencyError("openpyxl is required for workbook inspection") from exc

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet_count = len(workbook.sheetnames)
        if sheet_count > limits.max_workbook_sheets:
            raise WorkbookSheetLimitExceeded(
                f"{path.name} has {sheet_count} sheets, exceeding limit {limits.max_workbook_sheets}"
            )
        for sheet in workbook.worksheets:
            cells = (sheet.max_row or 0) * (sheet.max_column or 0)
            if cells > limits.max_sheet_cells:
                raise WorksheetCellLimitExceeded(
                    f"{sheet.title} has {cells} cells, exceeding limit {limits.max_sheet_cells}"
                )
        return sheet_count
    finally:
        workbook.close()
