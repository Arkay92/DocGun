from __future__ import annotations

from dataclasses import dataclass

from docgun.domain.models import DocumentElement, IngestedDocument


@dataclass(frozen=True, slots=True)
class QualityReport:
    confidence: float
    text_coverage: float
    printable_ratio: float
    structure_score: float
    table_score: float
    metadata_score: float
    low_confidence_element_ids: tuple[str, ...]


def score_document(document: IngestedDocument, threshold: float = 0.70) -> QualityReport:
    if not document.elements:
        return QualityReport(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, ())

    text_coverage = _text_coverage(document.elements)
    printable_ratio = _printable_ratio(document.elements)
    structure_score = _structure_score(document.elements)
    table_score = _table_score(document.elements)
    metadata_score = 1.0 if document.metadata else 0.5
    element_confidence = sum(element.confidence for element in document.elements) / len(
        document.elements
    )
    confidence = (
        0.30 * text_coverage
        + 0.15 * printable_ratio
        + 0.15 * structure_score
        + 0.15 * table_score
        + 0.15 * element_confidence
        + 0.10 * metadata_score
    )
    low_confidence = tuple(
        element.element_id for element in document.elements if element.confidence < threshold
    )

    return QualityReport(
        confidence=round(confidence, 4),
        text_coverage=text_coverage,
        printable_ratio=printable_ratio,
        structure_score=structure_score,
        table_score=table_score,
        metadata_score=metadata_score,
        low_confidence_element_ids=low_confidence,
    )


def _text_coverage(elements: list[DocumentElement]) -> float:
    with_text = sum(1 for element in elements if element.text or element.table)
    return with_text / len(elements)


def _printable_ratio(elements: list[DocumentElement]) -> float:
    text = "\n".join(element.text or "" for element in elements)
    if not text:
        return 0.0
    return sum(char.isprintable() or char.isspace() for char in text) / len(text)


def _structure_score(elements: list[DocumentElement]) -> float:
    structured = sum(1 for element in elements if element.hierarchy or element.location)
    return max(0.5, structured / len(elements))


def _table_score(elements: list[DocumentElement]) -> float:
    tables = [element.table for element in elements if element.table]
    if not tables:
        return 1.0

    rectangular = 0
    for table in tables:
        widths = {len(row) for row in table}
        if len(widths) == 1:
            rectangular += 1
    return rectangular / len(tables)
