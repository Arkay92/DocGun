from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, HTTPException, UploadFile

from docgun.domain.errors import (
    DocumentLimitError,
    EncryptedDocumentError,
    IngestionError,
    MalformedDocumentError,
    OptionalDependencyError,
    UnsupportedDocumentError,
)
from docgun.pipeline.graph import ingest
from docgun.security.limits import IngestionLimits

router = APIRouter()
CHUNK_SIZE = 1024 * 1024


@router.post("/ingest")
async def ingest_upload(file: UploadFile) -> dict[str, object]:
    limits = IngestionLimits()
    suffix = Path(file.filename or "").suffix
    tmp_path: Path | None = None
    with NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp_path = Path(tmp.name)
        total = 0
        while chunk := await file.read(CHUNK_SIZE):
            total += len(chunk)
            if total > limits.max_file_size_bytes:
                tmp.close()
                tmp_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="File too large")
            tmp.write(chunk)

    try:
        state = ingest(tmp_path, source_name=file.filename, limits=limits)
        return {
            "status": state.status,
            "inspection": asdict(state.inspection) if state.inspection else None,
            "route": asdict(state.route) if state.route else None,
            "quality": asdict(state.quality) if state.quality else None,
            "recovery_actions": state.recovery_actions,
            "recovery_attempts": [asdict(attempt) for attempt in state.recovery_attempts],
            "warnings": state.document.warnings if state.document else [],
            "element_count": len(state.document.elements) if state.document else 0,
        }
    except UnsupportedDocumentError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except DocumentLimitError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except MalformedDocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EncryptedDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OptionalDependencyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except IngestionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
