from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from docgun.agents.quality import QualityReport, score_document
from docgun.domain.models import DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.pdf_docling import DoclingParser
from docgun.agents.vision import VisionPageRecovery


@dataclass(frozen=True, slots=True)
class RecoveryAction:
    name: str
    reason: str


def choose_recovery_actions(parser: str, confidence: float) -> tuple[RecoveryAction, ...]:
    if confidence >= 0.70:
        return ()
    if parser == "pymupdf":
        return (
            RecoveryAction("pymupdf-blocks", "Retry native extraction with block coordinates"),
            RecoveryAction("docling", "Use layout-aware structured conversion"),
            RecoveryAction("vision-page", "Render only failed pages for VLM fallback"),
        )
    return (RecoveryAction("alternate-parser", "Retry with the next deterministic parser"),)


@dataclass(frozen=True, slots=True)
class RecoveryResult:
    document: IngestedDocument
    quality: QualityReport
    executed_actions: tuple[str, ...]
    attempts: tuple[RecoveryAttempt, ...]


@dataclass(frozen=True, slots=True)
class RecoveryAttempt:
    action: str
    status: Literal["succeeded", "failed", "skipped", "not_available"]
    confidence_before: float
    confidence_after: float | None = None
    error_type: str | None = None
    error_message: str | None = None


class RecoveryEngine:
    def __init__(self, vision_recovery: VisionPageRecovery | None = None):
        self.vision_recovery = vision_recovery

    def recover(
        self,
        path: Path,
        inspection: FileInspection,
        original: IngestedDocument,
        quality: QualityReport,
        parser: str,
        threshold: float,
    ) -> RecoveryResult:
        actions = choose_recovery_actions(parser, quality.confidence)
        attempts: list[RecoveryAttempt] = []
        best = original
        best_quality = quality

        if parser == "pymupdf":
            docling_result, docling_attempt = self._try_docling(path, inspection, quality.confidence)
            attempts.append(docling_attempt)
            if docling_result is not None:
                docling_quality = score_document(docling_result, threshold=threshold)
                attempts[-1] = RecoveryAttempt(
                    action="docling",
                    status="succeeded",
                    confidence_before=quality.confidence,
                    confidence_after=docling_quality.confidence,
                )
                if docling_quality.confidence > best_quality.confidence:
                    best = docling_result
                    best_quality = docling_quality

            if best_quality.confidence < threshold or any(
                page.needs_vision for page in inspection.page_inspections
            ):
                page_recovery, vision_attempt = self._recover_vision_pages(path, inspection, best, threshold)
                if page_recovery is not best:
                    best = page_recovery
                    best_quality = score_document(best, threshold=threshold)
                if vision_attempt is not None:
                    attempts.append(vision_attempt)
        elif actions:
            attempts.append(
                RecoveryAttempt(
                    action=actions[0].name,
                    status="skipped",
                    confidence_before=quality.confidence,
                    error_message="No alternate parser is configured for this document type",
                )
            )

        executed = tuple(attempt.action for attempt in attempts if attempt.status in {"succeeded", "not_available"})
        return RecoveryResult(best, best_quality, executed, tuple(attempts))

    def _recover_vision_pages(self, path: Path, inspection: FileInspection, document: IngestedDocument, threshold: float) -> tuple[IngestedDocument, RecoveryAttempt | None]:
        failed = [p.page_number for p in inspection.page_inspections if p.needs_vision and _page_confidence([
            e for e in document.elements if e.location and e.location.page == p.page_number
        ]) < threshold]
        if not failed:
            return document, None
        before = score_document(document, threshold=threshold).confidence
        if self.vision_recovery is None:
            marked = self._mark_pages_for_vision(inspection, document)
            return marked, RecoveryAttempt("vision-page", "not_available", before, score_document(marked, threshold=threshold).confidence, error_message="No vision backend is configured; page markers were emitted")
        try:
            recovered = self.vision_recovery.recover(path, failed)
            recovered_pages = {e.location.page for e in recovered if e.location and e.location.page}
            unresolved = set(failed) - recovered_pages
            kept = [e for e in document.elements if not (e.location and e.location.page in recovered_pages)]
            merged = IngestedDocument(document.document_id, document.source_name, document.mime_type, document.sha256, kept + recovered, {**document.metadata, "recovery": "vision-page"}, list(document.warnings))
            if unresolved:
                merged = self._mark_pages_for_vision(inspection, merged)
            after = score_document(merged, threshold=threshold).confidence
            status = "succeeded" if not unresolved else "failed"
            return merged, RecoveryAttempt("vision-page", status, before, after, error_message=f"No usable result for pages {sorted(unresolved)}" if unresolved else None)
        except Exception as exc:
            marked = self._mark_pages_for_vision(inspection, document)
            return marked, RecoveryAttempt("vision-page", "failed", before, score_document(marked, threshold=threshold).confidence, exc.__class__.__name__, str(exc))

    def _try_docling(
        self,
        path: Path,
        inspection: FileInspection,
        confidence_before: float,
    ) -> tuple[IngestedDocument | None, RecoveryAttempt]:
        try:
            return DoclingParser().parse(path, inspection), RecoveryAttempt(
                action="docling",
                status="succeeded",
                confidence_before=confidence_before,
            )
        except Exception as exc:
            status: Literal["failed", "not_available"] = (
                "not_available" if exc.__class__.__name__ == "OptionalDependencyError" else "failed"
            )
            return None, RecoveryAttempt(
                action="docling",
                status=status,
                confidence_before=confidence_before,
                error_type=exc.__class__.__name__,
                error_message=str(exc),
            )

    def _mark_pages_for_vision(
        self,
        inspection: FileInspection,
        document: IngestedDocument,
    ) -> IngestedDocument:
        failed_pages = [
            page for page in inspection.page_inspections if page.needs_vision
        ]
        if not failed_pages:
            return document

        elements = list(document.elements)
        for page in failed_pages:
            page_elements = [
                element
                for element in document.elements
                if element.location and element.location.page == page.page_number
            ]
            native_confidence = _page_confidence(page_elements)
            if native_confidence >= 0.70:
                continue
            elements.append(
                DocumentElement(
                    element_id=f"p{page.page_number}-vision-required",
                    type="image",
                    text=None,
                    metadata={
                        "recovery": "vision-page",
                        "recovery_pending": True,
                        "page": page.page_number,
                        "reason": "native PDF text was below usable threshold",
                        "native_page_confidence": native_confidence,
                    },
                    confidence=0.25,
                )
            )

        warnings = list(document.warnings)
        warnings.append("One or more pages require VLM/OCR recovery")
        return IngestedDocument(
            document_id=document.document_id,
            source_name=document.source_name,
            mime_type=document.mime_type,
            sha256=document.sha256,
            elements=elements,
            metadata={**document.metadata, "recovery": "vision-page"},
            warnings=warnings,
        )


def _page_confidence(elements: list[DocumentElement]) -> float:
    if not elements:
        return 0.0
    return sum(element.confidence for element in elements) / len(elements)
