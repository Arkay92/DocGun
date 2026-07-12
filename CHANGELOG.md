# Changelog

All notable changes to DocGun are documented here.

## [0.2.1] - 2026-07-12

### Added

- Configurable ingestion workers through `ingest_many(..., workers=...)` and `docgun --workers`.
- Directory ingestion controls for recursion and duplicate handling.
- Optional per-item completion callbacks for progress reporting and orchestration.

### Improved

- Worker counts now default from available CPU capacity with a safe upper bound.
- Deduplication now uses streaming full-file SHA-256 hashes instead of partial file reads.

## [0.2.0] - 2026-07-12

### Added

- Batched vectorization with pluggable embedding backends and deterministic local embeddings.
- TXT, Markdown, HTML, JSON, XML, and PPTX ingestion.
- Column-aware reading order, inferred headings, and hierarchy propagation.
- Bounded concurrent ingestion with discovery, deduplication, and failure isolation.
- Vector metadata retaining document, hierarchy, and element provenance.

### Improved

- Vision recovery retries empty pages at higher resolution and passes recovered elements through layout inference.
- Public API exports ingestion, batch discovery, and vectorization entry points.

## [0.1.0] - 2026-07-11

### Added

- Deterministic PDF, DOCX, Excel, and CSV ingestion.
- Unified typed document and provenance models.
- Quality scoring and structured recovery diagnostics.
- Page-level Docling and injectable vision/OCR recovery.
- FastAPI upload endpoint with bounded temporary-file handling.
- `docgun` command-line interface.

[0.1.0]: https://github.com/Arkay92/DocGun/releases/tag/v0.1.0
[0.2.0]: https://github.com/Arkay92/DocGun/releases/tag/v0.2.0
[0.2.1]: https://github.com/Arkay92/DocGun/releases/tag/v0.2.1
