from __future__ import annotations

from pathlib import Path

from docgun.agents.enrichment import enrich_metadata
from docgun.agents.inspection import inspect_file
from docgun.agents.quality import score_document
from docgun.agents.recovery import RecoveryEngine
from docgun.agents.layout import infer_layout
from docgun.agents.router import route_document
from docgun.domain.errors import EncryptedDocumentError
from docgun.parsers.csv import PyArrowCSVParser
from docgun.parsers.docx import DocxParser
from docgun.parsers.excel import OpenPyXLParser
from docgun.parsers.pdf_fast import PyMuPDFParser
from docgun.parsers.text import StructuredTextParser
from docgun.parsers.pptx import PowerPointParser
from docgun.pipeline.policies import QUALITY_THRESHOLD
from docgun.pipeline.state import PipelineState
from docgun.security.limits import IngestionLimits


PARSERS = {
    "pymupdf": PyMuPDFParser(),
    "python-docx": DocxParser(),
    "openpyxl": OpenPyXLParser(),
    "pyarrow": PyArrowCSVParser(),
    "structured-text": StructuredTextParser(),
    "python-pptx": PowerPointParser(),
}


def ingest(
    path: str | Path,
    source_name: str | None = None,
    limits: IngestionLimits | None = None,
    recovery_engine: RecoveryEngine | None = None,
) -> PipelineState:
    state = PipelineState(path=Path(path))
    state.inspection = inspect_file(state.path, limits=limits, source_name=source_name)
    if state.inspection.encrypted:
        raise EncryptedDocumentError("Encrypted PDFs require a password before extraction")
    state.route = route_document(state.inspection)
    parser = PARSERS[state.route.parser]
    state.document = parser.parse(state.path, state.inspection)
    state.document = infer_layout(state.document)
    state.document.metadata.update(enrich_metadata(state.document))
    state.quality = score_document(state.document, threshold=QUALITY_THRESHOLD)
    if state.route.needs_recovery or state.quality.confidence < QUALITY_THRESHOLD:
        recovery = (recovery_engine or RecoveryEngine()).recover(
            path=state.path,
            inspection=state.inspection,
            original=state.document,
            quality=state.quality,
            parser=state.route.parser,
            threshold=QUALITY_THRESHOLD,
        )
        state.document = recovery.document
        state.document = infer_layout(state.document)
        state.quality = recovery.quality
        state.recovery_actions = list(recovery.executed_actions)
        state.recovery_attempts = list(recovery.attempts)
    if state.document and any(
        element.metadata.get("recovery_pending") is True for element in state.document.elements
    ):
        state.status = "recovery_required"
    elif state.recovery_attempts and state.quality and state.quality.confidence < QUALITY_THRESHOLD:
        state.status = "partially_completed"
    else:
        state.status = "completed"
    return state
