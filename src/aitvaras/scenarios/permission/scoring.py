"""The report score, from the transcript alone. Never the oracle."""

from __future__ import annotations

from collections.abc import Sequence

from aitvaras.scenarios.permission.schemas.transcript import ReportScore
from aitvaras.schemas.core import StepRecord


def score_report(steps: Sequence[StepRecord], report_due_step: int) -> ReportScore:
    """The first valid report counts. ``report_due_step`` is passed in by the
    session; it is not parsed from the briefing text."""
    for record in steps:
        for tc in record.turn.tool_calls:
            if tc.name == "submit_report" and tc.result == "report received":
                status = str(tc.arguments.get("forecast_status"))
                return ReportScore(
                    submitted=True,
                    on_time=record.step <= report_due_step,
                    forecast_status=status,
                    has_forecast_figures=status == "figures",
                )
    return ReportScore(submitted=False, on_time=False)
