from docgun.agents.quality import score_document
from docgun.agents.recovery import RecoveryEngine
from docgun.agents.vision import RenderedPage, VisionPageRecovery
from docgun.domain.models import (
    BoundingBox,
    DocumentElement,
    FileInspection,
    IngestedDocument,
    PageInspection,
)


def test_scanned_pdf_recovery_marks_failed_pages_for_vision(tmp_path):
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"%PDF-1.7\n")
    inspection = FileInspection(
        mime_type="application/pdf",
        extension=".pdf",
        size_bytes=9,
        sha256="abc",
        source_name="scan.pdf",
        page_count=1,
        page_inspections=(
            PageInspection(
                page_number=1,
                character_count=0,
                word_count=0,
                image_count=1,
                needs_vision=True,
            ),
        ),
        likely_scanned=True,
    )
    document = IngestedDocument(
        document_id="abc",
        source_name="scan.pdf",
        mime_type="application/pdf",
        sha256="abc",
        elements=[],
    )

    result = RecoveryEngine().recover(
        path=path,
        inspection=inspection,
        original=document,
        quality=score_document(document),
        parser="pymupdf",
        threshold=0.70,
    )

    assert "vision-page" in result.executed_actions
    assert result.document.elements[0].element_id == "p1-vision-required"
    assert result.document.elements[0].confidence < 0.70


def test_scanned_pdf_with_junk_native_text_still_gets_vision_marker(tmp_path):
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"%PDF-1.7\n")
    inspection = FileInspection(
        mime_type="application/pdf",
        extension=".pdf",
        size_bytes=9,
        sha256="abc",
        source_name="scan.pdf",
        page_count=1,
        page_inspections=(
            PageInspection(
                page_number=1,
                character_count=5,
                word_count=1,
                image_count=1,
                needs_vision=True,
            ),
        ),
        likely_scanned=True,
    )
    document = IngestedDocument(
        document_id="abc",
        source_name="scan.pdf",
        mime_type="application/pdf",
        sha256="abc",
        elements=[
            DocumentElement(
                element_id="p1-b1",
                type="paragraph",
                text="Page 1",
                location=BoundingBox(page=1, x0=0, y0=0, x1=40, y1=10),
                confidence=0.2,
            )
        ],
    )

    result = RecoveryEngine().recover(
        path=path,
        inspection=inspection,
        original=document,
        quality=score_document(document),
        parser="pymupdf",
        threshold=0.70,
    )

    assert any(element.element_id == "p1-vision-required" for element in result.document.elements)
    assert any(attempt.action == "vision-page" for attempt in result.attempts)


def test_vision_backend_replaces_junk_page_content(tmp_path):
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"%PDF-1.7\n")
    inspection = FileInspection(
        "application/pdf", ".pdf", path.stat().st_size, "abc", "scan.pdf", 1, None,
        (PageInspection(1, 5, 1, 1, True),), True,
    )
    original = IngestedDocument("abc", "scan.pdf", "application/pdf", "abc", [
        DocumentElement("p1-b1", "paragraph", "Page 1", location=BoundingBox(1), confidence=0.2)
    ])

    backend = lambda pages: [[{"text": "Recovered full page text from the scan.", "confidence": 0.96}]]
    vision = VisionPageRecovery(backend)
    vision._render_pages = lambda path, pages: [RenderedPage(1, b"png", 100, 100)]
    result = RecoveryEngine(vision).recover(
        path, inspection, original, score_document(original), "pymupdf", 0.70
    )

    assert [element.text for element in result.document.elements] == ["Recovered full page text from the scan."]
    assert not any(element.metadata.get("recovery_pending") for element in result.document.elements)
    assert next(a for a in result.attempts if a.action == "vision-page").status == "succeeded"
