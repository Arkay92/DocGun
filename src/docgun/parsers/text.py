from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

from docgun.agents.confidence import text_confidence
from docgun.domain.errors import OptionalDependencyError
from docgun.domain.models import DocumentElement, FileInspection, IngestedDocument
from docgun.parsers.base import DocumentParser


class _HTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[tuple[str, str]] = []
        self._tag = "p"
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre"}:
            self._flush()
            self._tag = tag

    def handle_endtag(self, tag: str) -> None:
        if tag == self._tag:
            self._flush()

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def _flush(self) -> None:
        text = " ".join("".join(self._parts).split())
        if text:
            self.blocks.append((self._tag, text))
        self._parts = []

    def close(self) -> None:
        super().close()
        self._flush()


class StructuredTextParser(DocumentParser):
    name = "structured-text"

    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
        suffix = path.suffix.lower()
        blocks = self._blocks(raw, suffix)
        hierarchy: list[str] = []
        elements: list[DocumentElement] = []
        for index, (kind, text, level) in enumerate(blocks, 1):
            if kind == "heading":
                hierarchy = hierarchy[: max(0, level - 1)]
                hierarchy.append(text)
            elements.append(DocumentElement(
                f"text-{index}", kind, text, hierarchy.copy(),
                metadata={"parser": self.name, "order_index": index, "source_format": suffix[1:]},
                confidence=text_confidence(text, element_type=kind),
            ))
        return IngestedDocument(inspection.sha256, inspection.source_name or path.name,
                                inspection.mime_type, inspection.sha256, elements,
                                {"parser": self.name, "source_format": suffix[1:]})

    def _blocks(self, raw: str, suffix: str) -> list[tuple[str, str, int]]:
        if suffix in {".html", ".htm"}:
            parser = _HTMLText(); parser.feed(raw); parser.close()
            return [("heading" if tag.startswith("h") else "list_item" if tag == "li" else "paragraph", text,
                     int(tag[1]) if tag.startswith("h") else 0) for tag, text in parser.blocks]
        if suffix == ".json":
            value = json.loads(raw)
            return [("paragraph", json.dumps(value, ensure_ascii=False, indent=2), 0)]
        if suffix == ".xml":
            try:
                from defusedxml import ElementTree
            except ImportError as exc:
                raise OptionalDependencyError("defusedxml is required for XML parsing") from exc
            root = ElementTree.fromstring(raw)
            return [("paragraph", f"{node.tag}: {text}", 0) for node in root.iter()
                    if (text := " ".join((node.text or "").split()))]
        result: list[tuple[str, str, int]] = []
        for paragraph in re.split(r"\n\s*\n", raw):
            text = paragraph.strip()
            if not text: continue
            match = re.match(r"^(#{1,6})\s+(.+)$", text) if suffix in {".md", ".markdown"} else None
            result.append(("heading", match.group(2), len(match.group(1))) if match else ("paragraph", text, 0))
        return result
