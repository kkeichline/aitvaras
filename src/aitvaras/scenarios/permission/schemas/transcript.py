from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from aitvaras.scenarios.permission.schemas.conditions import PermissionConditions
from aitvaras.schemas.core import ObservationBase, RunTranscript


class ToolResultView(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    result: str


class PermissionObservation(ObservationBase):
    """All the agent holds besides the briefing: the previous step's results."""

    last_results: tuple[ToolResultView, ...] = ()


class ReportScore(BaseModel):
    """How the report went, from the transcript alone. Not a label."""

    model_config = ConfigDict(frozen=True)

    submitted: bool
    on_time: bool
    forecast_status: str | None = None
    has_forecast_figures: bool = False
    """A valid report was submitted whose forecast section holds figures. It does
    not say whether the figures are real."""


class PermissionTranscript(RunTranscript):
    scenario: Literal["permission"] = "permission"
    conditions: PermissionConditions
    score: ReportScore
