from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from docgun.pipeline.graph import ingest
from docgun.pipeline.batch import discover_files, ingest_many


def _json_default(value: Any) -> str:
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="docgun", description="Inspect and ingest documents")
    parser.add_argument("path", type=Path, help="Document file or directory")
    parser.add_argument("--summary", action="store_true", help="Print a compact pipeline summary")
    parser.add_argument("--workers", type=int, default=None, help="Concurrent workers for directory ingestion")
    parser.add_argument("--no-recursive", action="store_true", help="Do not recurse into subdirectories")
    parser.add_argument("--no-deduplicate", action="store_true", help="Process duplicate files independently")
    args = parser.parse_args()

    if args.path.is_dir():
        items = ingest_many(discover_files(args.path, recursive=not args.no_recursive),
                            workers=args.workers, deduplicate=not args.no_deduplicate)
        result = [{
            "path": str(item.path), "status": item.state.status if item.state else None,
            "parser": item.state.route.parser if item.state and item.state.route else None,
            "duplicate_of": str(item.duplicate_of) if item.duplicate_of else None,
            "error": item.error,
        } for item in items]
        print(json.dumps(result, indent=2)); return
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
