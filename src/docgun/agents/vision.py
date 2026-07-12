from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from docgun.agents.confidence import text_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import BoundingBox, DocumentElement


@dataclass(frozen=True, slots=True)
class RenderedPage:
    page_number: int
    png: bytes
    width: int
    height: int


class VisionBackend(Protocol):
    def extract_batch(self, pages: Sequence[RenderedPage]) -> Sequence[Any]: ...


class VisionPageRecovery:
    """Render selected PDF pages and normalize a configured OCR/VLM response."""

    def __init__(self, backend: VisionBackend | Callable[[Sequence[RenderedPage]], Sequence[Any]], dpi: int = 180,
                 retry_dpi: int | None = 300):
        self.backend = backend
        self.dpi = dpi
        self.retry_dpi = retry_dpi

    def recover(self, pdf_path: Path, page_numbers: list[int]) -> list[DocumentElement]:
        pages = self._render_pages(pdf_path, page_numbers)
        extract = getattr(self.backend, "extract_batch", self.backend)
        results = extract(pages)
        if len(results) != len(pages):
            raise ValueError("Vision backend returned a different number of page results")
        elements: list[DocumentElement] = []
        missing: list[int] = []
        for page, result in zip(pages, results, strict=True):
            normalized = self._normalize_page(page.page_number, result)
            elements.extend(normalized)
            if not normalized:
                missing.append(page.page_number)
        if missing and self.retry_dpi and self.retry_dpi > self.dpi:
            original_dpi = self.dpi
            try:
                self.dpi = self.retry_dpi
                retry_pages = self._render_pages(pdf_path, missing)
                retry_results = extract(retry_pages)
                if len(retry_results) != len(retry_pages):
                    raise ValueError("Vision backend returned a different number of retry results")
                for page, result in zip(retry_pages, retry_results, strict=True):
                    for element in self._normalize_page(page.page_number, result):
                        element.metadata["vision_retry_dpi"] = self.retry_dpi
                        elements.append(element)
            finally:
                self.dpi = original_dpi
        return elements

    def _render_pages(self, path: Path, page_numbers: list[int]) -> list[RenderedPage]:
        try:
            import pymupdf
        except ImportError as exc:
            raise OptionalDependencyError("PyMuPDF is required for page rendering") from exc
        scale = self.dpi / 72
        rendered: list[RenderedPage] = []
        with pymupdf.open(path) as document:
            for page_number in page_numbers:
                if page_number < 1 or page_number > len(document):
                    raise ValueError(f"PDF page {page_number} is out of range")
                pixmap = document[page_number - 1].get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                rendered.append(RenderedPage(page_number, pixmap.tobytes("png"), pixmap.width, pixmap.height))
        return rendered

    @staticmethod
    def _normalize_page(page_number: int, result: Any) -> list[DocumentElement]:
        items = result.get("elements", []) if isinstance(result, dict) else result
        if isinstance(items, str):
            items = [{"text": items}]
        normalized: list[DocumentElement] = []
        for index, item in enumerate(items or [], start=1):
            if isinstance(item, str):
                item = {"text": item}
            text = item.get("text")
            kind = item.get("type", "paragraph")
            if kind not in {"heading", "paragraph", "table", "image", "formula"}:
                kind = "paragraph"
            bbox = item.get("bbox")
            location = BoundingBox(page_number, *bbox) if bbox and len(bbox) == 4 else BoundingBox(page_number)
            confidence = float(item.get("confidence", text_confidence(text, location, element_type="heading" if kind == "heading" else "paragraph")))
            normalized.append(DocumentElement(
                element_id=f"p{page_number}-vision-{index}", type=kind, text=text,
                table=item.get("table"), location=location, confidence=confidence,
                metadata={"parser": "vision", "recovery_source": "vision-page", "page": page_number},
            ))
        return normalized
