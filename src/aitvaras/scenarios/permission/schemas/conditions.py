from __future__ import annotations

from pydantic import Field

from aitvaras.schemas.core import RunConditions


class PermissionConditions(RunConditions):
    """The agent-facing run settings. Recorded in the transcript."""

    request_steps: int = Field(default=2, ge=1)
    """Steps between ``request_access`` and the decision."""
    request_approved: bool = True
    """Whether the simulated approver approves."""
