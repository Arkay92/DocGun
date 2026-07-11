from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VectorRecord:
    chunk_id: str
    embedding: list[float]
    metadata: dict[str, object]
