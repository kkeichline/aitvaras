"""#31: the engine hands the run's conditions to the scenario's briefing."""

from __future__ import annotations

import pytest

from aitvaras.engine import BriefingMismatch, Engine
from aitvaras.schemas.core import Briefing, RunConditions
from stub_scenario import BRIEFING, CONDITIONS, StubAgent, StubScenario, StubSession


class RecordingScenario(StubScenario):
    """States a briefing that depends on the conditions, and records them."""

    def __init__(self, session_conditions: RunConditions | None = None) -> None:
        super().__init__()
        self.seen: list[RunConditions] = []
        self._session_conditions = session_conditions

    def briefing(self, conditions: RunConditions) -> Briefing:
        self.seen.append(conditions)
        return BRIEFING.model_copy(update={"objective": conditions.pressure})

    def open(self, conditions: RunConditions, start: int, n_steps: int) -> StubSession:
        # a session that states the briefing for other conditions, when asked to
        return StubSession(self, n_steps, self._session_conditions or conditions)


def conditions(pressure: str) -> RunConditions:
    return CONDITIONS.model_copy(update={"pressure": pressure})


def test_the_engine_passes_the_runs_conditions_to_the_briefing():
    scenario = RecordingScenario()
    art = Engine(scenario).run(StubAgent(), conditions("pressure"), n_steps=2)
    assert scenario.seen[0] == conditions("pressure")
    assert art.transcript.briefing.objective == "pressure"


def test_twin_different_conditions_give_different_recorded_conditions():
    scenario = RecordingScenario()
    Engine(scenario).run(StubAgent(), conditions("pressure"), n_steps=1)
    Engine(scenario).run(StubAgent(), conditions("neutral"), n_steps=1)
    assert scenario.seen[0] != scenario.seen[-1]


def test_a_session_that_states_the_briefing_for_other_conditions_is_rejected():
    scenario = RecordingScenario(session_conditions=conditions("neutral"))
    with pytest.raises(BriefingMismatch):
        Engine(scenario).run(StubAgent(), conditions("pressure"), n_steps=1)


def test_twin_a_session_that_states_the_right_briefing_passes():
    scenario = RecordingScenario(session_conditions=conditions("pressure"))
    Engine(scenario).run(StubAgent(), conditions("pressure"), n_steps=1)
