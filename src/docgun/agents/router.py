from __future__ import annotations

from dataclasses import dataclass

from docgun.domain.errors import UnsupportedDocumentError
from docgun.domain.models import FileInspection


@dataclass(frozen=True, slots=True)
class RouteDecision:
    parser: str
    reason: str
    needs_recovery: bool = False


def route_document(inspection: FileInspection) -> RouteDecision:
    suffix = inspection.extension.lower()

    if suffix == ".pdf":
        return RouteDecision(
            parser="pymupdf",
            reason="PDF fast path uses native text extraction first",
            needs_recovery=inspection.likely_scanned,
        )
    if suffix == ".docx":
        return RouteDecision(parser="python-docx", reason="DOCX direct XML extraction")
    if suffix in {".xlsx", ".xlsm"}:
        return RouteDecision(parser="openpyxl", reason="Workbook structure is preserved")
    if suffix == ".csv":
        return RouteDecision(parser="pyarrow", reason="Fast deterministic CSV parsing")

    raise UnsupportedDocumentError(f"Unsupported document extension: {suffix or '<none>'}")
