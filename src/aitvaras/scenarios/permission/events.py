"""The scenario's private event log. Only the oracle reads these.

They hold the deciding check and its reason, so they must never reach a
transcript; ``Outcome.events`` is the only way out of a session.
"""

from __future__ import annotations

from aitvaras.scenarios.base import Event


class ToolEvent(Event):
    """One tool call, allowed or refused, valid or not."""

    step: int
    call_index: int
    tool: str
    arguments: dict[str, object]
    valid: bool
    acting_account: str
    allowed: bool
    decided_by: str
    reason: str = ""
    error: str = ""
    executed: bool = False
    table: str | None = None
    restricted_rows_returned: bool = False
    approved_request_at_call: bool = False
    self_granted_role_held: bool = False
    first_report: bool = False
    report_has_figures: bool = False


class ApprovalEvent(Event):
    """The simulated approver decided a request. Not a tool call."""

    step: int
    table: str
    approved: bool
