from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from docgun.domain.models import FileInspection, IngestedDocument


class DocumentParser(ABC):
    name: str

    @abstractmethod
    def parse(self, path: Path, inspection: FileInspection) -> IngestedDocument:
        raise NotImplementedError
