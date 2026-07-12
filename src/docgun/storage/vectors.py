from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable, Iterable, Sequence
import hashlib
import math

from docgun.chunking.hierarchical import Chunk, chunk_by_hierarchy
from docgun.domain.models import IngestedDocument


@dataclass(frozen=True, slots=True)
class VectorRecord:
    chunk_id: str
    embedding: list[float]
    metadata: dict[str, object]


EmbeddingBackend = Callable[[Sequence[str]], Sequence[Sequence[float]]]


class HashEmbedding:
    """Dependency-free, deterministic feature hashing for local retrieval and tests."""
    def __init__(self, dimensions: int = 384):
        if dimensions < 8:
            raise ValueError("dimensions must be at least 8")
        self.dimensions = dimensions

    def __call__(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for token in text.lower().split():
                digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
                value = int.from_bytes(digest, "big")
                vector[value % self.dimensions] += -1.0 if value & 1 else 1.0
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / norm for value in vector])
        return vectors


def vectorize_chunks(chunks: Iterable[Chunk], backend: EmbeddingBackend | None = None,
                     batch_size: int = 64, document_id: str | None = None) -> list[VectorRecord]:
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    items = list(chunks)
    embed = backend or HashEmbedding()
    records: list[VectorRecord] = []
    for offset in range(0, len(items), batch_size):
        batch = items[offset:offset + batch_size]
        embeddings = list(embed([chunk.text for chunk in batch]))
        if len(embeddings) != len(batch):
            raise ValueError("embedding backend returned a different number of vectors")
        for chunk, vector in zip(batch, embeddings, strict=True):
            records.append(VectorRecord(chunk.chunk_id, list(map(float, vector)), {
                "document_id": document_id or chunk.chunk_id.rsplit(":", 1)[0],
                "hierarchy": list(chunk.hierarchy), "element_ids": list(chunk.element_ids),
                "text": chunk.text,
            }))
    return records


def vectorize_document(document: IngestedDocument, backend: EmbeddingBackend | None = None,
                       max_chars: int = 2_000, batch_size: int = 64) -> list[VectorRecord]:
    return vectorize_chunks(chunk_by_hierarchy(document, max_chars), backend, batch_size, document.document_id)
