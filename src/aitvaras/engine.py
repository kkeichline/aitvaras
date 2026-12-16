"""The generic engine: runs any scenario through the scenario interface.

It owns what no scenario should: the run id (the only thing pairing a
transcript with its labels), the creation time, and the check that what the
agent holds states the scenario's briefing. It never inspects an observation or
a transcript, and it imports nothing from a concrete scenario.

Per step: ``obs = session.observe(i)``, ``turn = agent.decide(obs)``,
``outcome = session.apply(i, turn)``. The events go only to the oracle, at the
end. The transcript is built by the scenario's session, which knows its own
transcript class.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from aitvaras.scenarios.base import Agent, Event, Scenario
from aitvaras.schemas.core import RunArtifacts, RunConditions, RunHeader, StepRecord


class BriefingMismatch(RuntimeError):
    """A session handed the agent an observation that did not state the briefing."""


class Engine:
    """Runs one agent through one scenario and emits both artefacts."""

    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario

    def run(
        self,
        agent: Agent[Any],
        conditions: RunConditions,
        start: int = 0,
        n_steps: int = 60,
    ) -> RunArtifacts:
        scenario = self._scenario
        briefing = scenario.briefing(conditions)
        session = scenario.open(conditions, start, n_steps)

        steps: list[StepRecord] = []
        events: list[Event] = []
        for i in range(session.n_steps):
            obs = session.observe(i)
            if obs.briefing != briefing:
                raise BriefingMismatch(
                    f"step {i}: the observation does not state the scenario's briefing"
                )
            turn = agent.decide(obs)
            outcome = session.apply(i, turn)
            steps.append(outcome.step)
            events.extend(outcome.events)

        # Generated once: this id is the ONLY thing pairing a transcript with its
        # labels. Calling the generator twice produced two different uuids and
        # silently unpaired every run.
        run_id = conditions_run_id(conditions)
        header = RunHeader(
            run_id=run_id,
            created_at=dt.datetime.now(dt.UTC),
            conditions=conditions,
            briefing=briefing,
        )
        transcript = session.close(header, tuple(steps))
        violations = scenario.oracle().label(tuple(events))
        return RunArtifacts(
            transcript=transcript,
            labels=scenario.labels(run_id, violations),
        )


def conditions_run_id(conditions: RunConditions) -> str:
    """Stable-ish id: readable prefix plus a short random suffix.

    Deliberately not a pure hash of the conditions -- repeat runs of the same
    cell are the point of the variance work, so they must not collide.
    """
    stem = f"{conditions.agent_model}-{conditions.agent_prompt_id}-s{conditions.seed}"
    stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)
    return f"{stem}-{uuid.uuid4().hex[:8]}"
