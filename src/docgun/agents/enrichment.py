from __future__ import annotations

from docgun.domain.models import IngestedDocument


def enrich_metadata(document: IngestedDocument) -> dict[str, object]:
    text = "\n".join(element.text or "" for element in document.elements)
    return {
        "document_type": _guess_document_type(text),
        "character_count": len(text),
        "element_count": len(document.elements),
    }


def _guess_document_type(text: str) -> str:
    lowered = text.lower()
    if "invoice" in lowered:
        return "invoice"
    if "contract" in lowered or "agreement" in lowered:
        return "contract"
    if "statement" in lowered:
        return "statement"
    return "unknown"
