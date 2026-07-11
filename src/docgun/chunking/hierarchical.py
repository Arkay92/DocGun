from __future__ import annotations

from dataclasses import dataclass

from docgun.domain.models import IngestedDocument


@dataclass(frozen=True, slots=True)
class Chunk:
    chunk_id: str
    text: str
    hierarchy: tuple[str, ...]
    element_ids: tuple[str, ...]


def chunk_by_hierarchy(document: IngestedDocument, max_chars: int = 2_000) -> list[Chunk]:
    chunks: list[Chunk] = []
    current_text: list[str] = []
    current_ids: list[str] = []
    current_hierarchy: tuple[str, ...] = ()

    for element in document.elements:
        text = element.text or _table_to_text(element.table)
        if not text:
            continue
        hierarchy = tuple(element.hierarchy)
        projected = "\n".join([*current_text, text])
        if current_text and (len(projected) > max_chars or hierarchy != current_hierarchy):
            chunks.append(_make_chunk(document.document_id, chunks, current_text, current_hierarchy, current_ids))
            current_text = []
            current_ids = []
        current_text.append(text)
        current_ids.append(element.element_id)
        current_hierarchy = hierarchy

    if current_text:
        chunks.append(_make_chunk(document.document_id, chunks, current_text, current_hierarchy, current_ids))
    return chunks


def _table_to_text(table: list[list[object]] | None) -> str:
    if not table:
        return ""
    return "\n".join("\t".join("" if cell is None else str(cell) for cell in row) for row in table)


def _make_chunk(
    document_id: str,
    existing: list[Chunk],
    text: list[str],
    hierarchy: tuple[str, ...],
    element_ids: list[str],
) -> Chunk:
    return Chunk(
        chunk_id=f"{document_id}:{len(existing) + 1}",
        text="\n".join(text),
        hierarchy=hierarchy,
        element_ids=tuple(element_ids),
    )
