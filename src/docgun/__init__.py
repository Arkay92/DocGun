"""Public interface for the DocGun ingestion package."""

from docgun.pipeline.graph import ingest
from docgun.pipeline.state import PipelineState

__all__ = ["PipelineState", "__version__", "ingest"]

__version__ = "0.1.0"
