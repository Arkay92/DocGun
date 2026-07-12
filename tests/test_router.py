from docgun.agents.router import route_document
from docgun.domain.models import FileInspection


def inspection(extension: str, scanned: bool = False) -> FileInspection:
    return FileInspection(
        mime_type="application/octet-stream",
        extension=extension,
        size_bytes=1,
        sha256="abc",
        likely_scanned=scanned,
    )


def test_routes_pdf_to_pymupdf():
    decision = route_document(inspection(".pdf"))
    assert decision.parser == "pymupdf"
    assert decision.needs_recovery is False


def test_scanned_pdf_marks_recovery_needed():
    decision = route_document(inspection(".pdf", scanned=True))
    assert decision.parser == "pymupdf"
    assert decision.needs_recovery is True


def test_routes_spreadsheets_to_openpyxl():
    assert route_document(inspection(".xlsx")).parser == "openpyxl"
    assert route_document(inspection(".xlsm")).parser == "openpyxl"

def test_routes_structured_text_and_presentations():
    assert route_document(inspection(".md")).parser == "structured-text"
    assert route_document(inspection(".json")).parser == "structured-text"
    assert route_document(inspection(".pptx")).parser == "python-pptx"
