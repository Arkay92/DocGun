from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from docgun.pipeline.graph import ingest


def _json_default(value: Any) -> str:
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="docgun", description="Inspect and ingest documents")
    parser.add_argument("path", type=Path, help="PDF, DOCX, XLSX, XLSM, or CSV file")
    parser.add_argument("--summary", action="store_true", help="Print a compact pipeline summary")
    args = parser.parse_args()

    state = ingest(args.path)
    if args.summary:
        result = {
            "status": state.status,
            "parser": state.route.parser if state.route else None,
            "confidence": state.quality.confidence if state.quality else None,
            "elements": len(state.document.elements) if state.document else 0,
            "recovery_actions": state.recovery_actions,
        }
    else:
        result = asdict(state)
    print(json.dumps(result, indent=2, default=_json_default))


if __name__ == "__main__":
    main()
