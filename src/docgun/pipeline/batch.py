from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterable
from collections.abc import Callable
import hashlib
import os

from docgun.pipeline.graph import ingest
from docgun.pipeline.state import PipelineState
from docgun.security.limits import IngestionLimits


@dataclass(frozen=True, slots=True)
class BatchItem:
    path: Path
    state: PipelineState | None = None
    error: str | None = None
    duplicate_of: Path | None = None


def ingest_many(paths: Iterable[str | Path], *, workers: int | None = None, deduplicate: bool = True,
                limits: IngestionLimits | None = None,
                on_complete: Callable[[BatchItem], None] | None = None) -> list[BatchItem]:
    """Bounded concurrent ingestion with stable ordering and per-file failure isolation."""
    items = [Path(path) for path in paths]
    workers = workers if workers is not None else min(32, (os.cpu_count() or 1) + 4)
    if workers < 1:
        raise ValueError("workers must be positive")
    results: list[BatchItem | None] = [None] * len(items)
    seen: dict[str, Path] = {}
    pending: dict[object, tuple[int, Path]] = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="docgun") as pool:
        for index, path in enumerate(items):
            key = _file_digest(path) if deduplicate else str(index)
            if key in seen:
                results[index] = BatchItem(path, duplicate_of=seen[key])
                if on_complete: on_complete(results[index])
                continue
            seen[key] = path
            pending[pool.submit(ingest, path, limits=limits)] = (index, path)
        for future in as_completed(pending):
            index, path = pending[future]
            try: results[index] = BatchItem(path, state=future.result())
            except Exception as exc: results[index] = BatchItem(path, error=f"{exc.__class__.__name__}: {exc}")
            if on_complete: on_complete(results[index])
    return [item for item in results if item is not None]


def _file_digest(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_files(root: str | Path, recursive: bool = True) -> list[Path]:
    root = Path(root)
    supported = {".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".txt", ".md", ".markdown", ".html", ".htm", ".json", ".xml", ".pptx"}
    iterator = root.rglob("*") if recursive else root.glob("*")
    return sorted(path for path in iterator if path.is_file() and path.suffix.lower() in supported)
