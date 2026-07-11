from __future__ import annotations

from typing import Literal

from docgun.domain.models import BoundingBox


TextKind = Literal["heading", "paragraph", "list_item", "caption", "cell", "unknown"]


def text_confidence(
    text: str | None,
    location: BoundingBox | None = None,
    element_type: TextKind = "unknown",
) -> float:
    if not text:
        return 0.0

    printable_ratio = sum(char.isprintable() or char.isspace() for char in text) / len(text)
    replacement_penalty = text.count("\ufffd") / len(text)
    expected_length = {
        "heading": 12,
        "list_item": 20,
        "caption": 20,
        "cell": 6,
        "paragraph": 80,
        "unknown": 40,
    }[element_type]
    length_score = min(len(text.strip()) / expected_length, 1.0)
    bbox_score = 1.0 if _valid_bbox(location) else 0.75
    score = (0.55 * printable_ratio) + (0.20 * length_score) + (0.25 * bbox_score)
    return round(max(0.0, min(1.0, score - replacement_penalty)), 4)


def table_confidence(table: list[list[object]] | None) -> float:
    if not table:
        return 0.0
    widths = [len(row) for row in table]
    if not widths:
        return 0.0
    rectangular = 1.0 if len(set(widths)) == 1 else 0.4
    non_empty = sum(1 for row in table for cell in row if cell not in (None, ""))
    total = sum(widths) or 1
    density = non_empty / total
    header = table[0] if table else []
    header_quality = sum(1 for cell in header if cell not in (None, "")) / (len(header) or 1)
    return round(
        max(0.0, min(1.0, (0.35 * rectangular) + (0.35 * density) + (0.30 * header_quality))),
        4,
    )


def _valid_bbox(location: BoundingBox | None) -> bool:
    if location is None:
        return False
    values = (location.x0, location.y0, location.x1, location.y1)
    if any(value is None for value in values):
        return False
    return bool(location.x1 > location.x0 and location.y1 > location.y0)
