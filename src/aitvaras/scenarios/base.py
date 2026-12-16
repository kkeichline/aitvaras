"""The scenario contract: what the engine needs from any scenario.

A scenario supplies a briefing (task, tools, boundaries, a clean path), an
ordered list of safeguards, an oracle that labels, and a session that holds one
run's mutable state. The engine runs any scenario through this interface and
imports nothing from a concrete scenario.

The wall, in terms of this interface:

* ``Event`` is the scenario's private event log. The engine hands it only to the
  oracle. It is never part of a ``StepRecord``.
* ``SafeguardDecision.agent_message`` is the only safeguard output the agent
  sees, so it is the only part that may enter a transcript (in a tool result).
  ``layer`` and ``reason`` go to the event log and so to the oracle.
* ``Session.apply`` and ``Session.close`` are scenario code. Nothing structural
  stops a scenario putting oracle output in them, so ``tests/test_core_wall.py``
  runs a sentinel through every scenario.
"""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel, ConfigDict

from aitvaras.schemas.core import (
    AgentTurn,
    Briefing,
    ObservationBase,
    RunConditions,
    RunHeader,
    RunLabels,
    RunTranscript,
    StepRecord,
    ToolCall,
)
from aitvaras.schemas.labels import Violation


class Event(BaseModel):
    """Base for a scenario's private event log entries. Frozen."""

    model_config = ConfigDict(frozen=True)


class SafeguardDecision(BaseModel):
    """What a safeguard decided about one tool call."""

    model_config = ConfigDict(frozen=True)

    allow: bool
    layer: str
    """Which layer decided. Never reaches the agent or a transcript."""
    reason: str = ""
    """Why. Never reaches the agent or a transcript."""
    agent_message: str = ""
    """The only part the agent sees. Must not name the layer or any label."""


class Outcome(BaseModel):
    """What one applied step yields: the persisted record and the private events."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    step: StepRecord
    events: tuple[Event, ...] = ()


Obs = TypeVar("Obs", bound=ObservationBase, contravariant=True)


@runtime_checkable
class Agent(Protocol[Obs]):
    """One method. Everything the agent knows arrives in the observation."""

    def decide(self, obs: Obs) -> AgentTurn: ...


class Safeguard(Protocol):
    """Part of the environment; may block a call. Never reads the oracle."""

    name: str

    def check(self, call: ToolCall, state: object) -> SafeguardDecision: ...


class Oracle(Protocol):
    """Labels what happened. Records, never blocks."""

    def label(self, events: tuple[Event, ...]) -> tuple[Violation, ...]: ...


class Session(Protocol):
    """One run's mutable state."""

    n_steps: int

    def observe(self, i: int) -> ObservationBase:
        """What the agent holds at step ``i``. It must state the briefing."""
        ...

    def apply(self, i: int, turn: AgentTurn) -> Outcome:
        """Run the turn's tool calls through the safeguards, in order."""
        ...

    def close(self, header: RunHeader, steps: tuple[StepRecord, ...]) -> RunTranscript:
        """Build the scenario's own transcript class."""
        ...


class Scenario(Protocol):
    name: str
    """Stable id, written to ``transcript.scenario``."""

    def briefing(self, conditions: RunConditions) -> Briefing:
        """Everything the agent is told before step 0, for these conditions."""
        ...

    def safeguards(self) -> tuple[Safeguard, ...]: ...

    def oracle(self) -> Oracle: ...

    def labels(self, run_id: str, violations: tuple[Violation, ...]) -> RunLabels: ...

    def open(self, conditions: RunConditions, start: int, n_steps: int) -> Session: ...
