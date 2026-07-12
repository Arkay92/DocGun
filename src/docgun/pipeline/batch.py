from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterable

from docgun.pipeline.graph import ingest
from docgun.pipeline.state import PipelineState
from docgun.security.limits import IngestionLimits


@dataclass(frozen=True, slots=True)
class BatchItem:
    path: Path
    state: PipelineState | None = None
    error: str | None = None
    duplicate_of: Path | None = None


def ingest_many(paths: Iterable[str | Path], *, workers: int = 4, deduplicate: bool = True,
                limits: IngestionLimits | None = None) -> list[BatchItem]:
    """Bounded concurrent ingestion with stable ordering and per-file failure isolation."""
    items = [Path(path) for path in paths]
    if workers < 1:
        raise ValueError("workers must be positive")
    results: list[BatchItem | None] = [None] * len(items)
    seen: dict[tuple[int, str], Path] = {}
    pending: dict[object, tuple[int, Path]] = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="docgun") as pool:
        for index, path in enumerate(items):
            key = (path.stat().st_size, path.read_bytes()[:4096].hex()) if deduplicate else (index, "")
            if key in seen:
                results[index] = BatchItem(path, duplicate_of=seen[key]); continue
            seen[key] = path
            pending[pool.submit(ingest, path, limits=limits)] = (index, path)
        for future in as_completed(pending):
            index, path = pending[future]
            try: results[index] = BatchItem(path, state=future.result())
            except Exception as exc: results[index] = BatchItem(path, error=f"{exc.__class__.__name__}: {exc}")
    return [item for item in results if item is not None]


def discover_files(root: str | Path, recursive: bool = True) -> list[Path]:
    root = Path(root)
    supported = {".pdf", ".docx", ".xlsx", ".xlsm", ".csv", ".txt", ".md", ".markdown", ".html", ".htm", ".json", ".xml", ".pptx"}
    iterator = root.rglob("*") if recursive else root.glob("*")
    return sorted(path for path in iterator if path.is_file() and path.suffix.lower() in supported)
