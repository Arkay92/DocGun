from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from docgun.agents.quality import QualityReport
from docgun.agents.recovery import RecoveryAttempt
from docgun.agents.router import RouteDecision
from docgun.domain.models import FileInspection, IngestedDocument


PipelineStatus = Literal["completed", "partially_completed", "recovery_required", "failed"]


@dataclass(slots=True)
class PipelineState:
    path: Path
    status: PipelineStatus = "completed"
    inspection: FileInspection | None = None
    route: RouteDecision | None = None
    document: IngestedDocument | None = None
    quality: QualityReport | None = None
    recovery_actions: list[str] = field(default_factory=list)
    recovery_attempts: list[RecoveryAttempt] = field(default_factory=list)
