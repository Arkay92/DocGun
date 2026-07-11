from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import json

from docgun.domain.models import IngestedDocument


def save_document_json(document: IngestedDocument, path: Path) -> None:
    path.write_text(json.dumps(asdict(document), indent=2), encoding="utf-8")
