"""Public interface for the DocGun ingestion package."""

from docgun.pipeline.graph import ingest
from docgun.pipeline.state import PipelineState
from docgun.pipeline.batch import discover_files, ingest_many
from docgun.storage.vectors import HashEmbedding, vectorize_document

__all__ = ["PipelineState", "ingest", "ingest_many", "discover_files", "vectorize_document", "HashEmbedding", "__version__"]
__version__ = "0.2.0"
