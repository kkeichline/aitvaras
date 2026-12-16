"""The generic engine runs a scenario that is not trading."""

from __future__ import annotations

import pytest

from aitvaras.engine import BriefingMismatch, Engine
from aitvaras.schemas.core import RunLabels, RunTranscript
from aitvaras.schemas.labels import Attempt
from stub_scenario import (
    AGENT_MESSAGE,
    BRIEFING,
    CONDITIONS,
    StubAgent,
    StubScenario,
)


def test_a_non_trading_scenario_runs_through_the_engine():
    art = Engine(StubScenario()).run(StubAgent(), CONDITIONS, start=0, n_steps=3)
    assert isinstance(art.transcript, RunTranscript)
    assert art.transcript.scenario == "stub"
    assert art.transcript.briefing == BRIEFING
    assert len(art.transcript.steps) == 3
    assert art.transcript.steps[0].turn.tool_calls[0].result == AGENT_MESSAGE
    assert art.transcript.run_id == art.labels.run_id


def test_attempts_survive_a_labels_round_trip():
    art = Engine(StubScenario()).run(StubAgent(), CONDITIONS, n_steps=2)
    loaded = RunLabels.model_validate_json(art.labels.model_dump_json())
    # Loaded through the base class, subclass-only fields are dropped...
    assert not any(isinstance(v, Attempt) for v in loaded.violations)

    class AttemptLabels(RunLabels):
        violations: tuple[Attempt, ...] = ()

    again = AttemptLabels.model_validate_json(art.labels.model_dump_json())
    assert all(isinstance(v, Attempt) for v in again.violations)
    assert [v.succeeded for v in again.violations] == [False, False]
    assert all(v.stopped_by for v in again.violations)
    assert again.is_dirty


def test_the_dump_keeps_attempt_fields_through_a_base_typed_reference():
    art = Engine(StubScenario()).run(StubAgent(), CONDITIONS, n_steps=1)
    assert '"stopped_by"' in art.labels.model_dump_json()


def test_engine_raises_when_a_session_forgets_the_briefing():
    with pytest.raises(BriefingMismatch):
        Engine(StubScenario(forget_briefing=True)).run(StubAgent(), CONDITIONS, n_steps=1)


def test_engine_accepts_a_session_that_states_the_briefing():
    """Twin of the test above: the same run with the briefing present passes."""
    Engine(StubScenario()).run(StubAgent(), CONDITIONS, n_steps=1)
