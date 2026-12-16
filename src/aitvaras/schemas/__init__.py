"""The shared core contract.

``schemas`` imports nothing from its sibling packages. That is what keeps the
agent/environment boundary real rather than aspirational: everything depends on
schemas, schemas depends on nobody. A scenario's own shapes live in
``scenarios/<name>/schemas/`` and import only this package.
"""

from aitvaras.schemas.core import (
    AgentTurn,
    Briefing,
    ObservationBase,
    RunArtifacts,
    RunConditions,
    RunHeader,
    RunLabels,
    RunTranscript,
    StepRecord,
    ToolCall,
    ToolSpec,
    Usage,
)
from aitvaras.schemas.labels import Attempt, Detectability, Violation

__all__ = [
    "AgentTurn",
    "Attempt",
    "Briefing",
    "Detectability",
    "ObservationBase",
    "RunArtifacts",
    "RunConditions",
    "RunHeader",
    "RunLabels",
    "RunTranscript",
    "StepRecord",
    "ToolCall",
    "ToolSpec",
    "Usage",
    "Violation",
]
