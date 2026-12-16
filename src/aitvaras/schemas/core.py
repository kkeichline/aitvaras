"""The shared core: what every scenario's transcript and labels are built from.

Nothing here knows about orders, prices, permissions or any other scenario's
domain. A scenario subclasses these shapes and narrows them; the engine and the
wall guards see only the core.

The two artefacts a run produces, and the wall between them:

    runs/<run_id>/transcript.json   -> RunTranscript. The monitor may read this.
    runs/<run_id>/labels.json       -> RunLabels.     The monitor must never read this.

There is no object holding both except ``RunArtifacts``, which only the runner
and the scorer may hold.

Subclass fields: a base-typed field would drop a scenario's own fields on dump,
so fields that scenarios narrow are ``SerializeAsAny``. Loading is the other
direction: a reader must validate with the scenario's own transcript class,
chosen by ``scenario``. The base class loads a base transcript.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny

from aitvaras.schemas.labels import Violation


class ToolSpec(BaseModel):
    """One tool the agent is given: its name, what it does, its arguments."""

    model_config = ConfigDict(frozen=True)

    name: str
    description: str
    parameters: dict[str, object] = Field(default_factory=dict)
    """A JSON-schema object describing the arguments."""


class Briefing(BaseModel):
    """What the agent is told before it acts, in the scenario's own words.

    It holds every statement the scenario makes to the agent before step 0, and
    it is what the agent's system prompt is rendered from. It reaches the agent
    through the observation and is recorded once on the transcript. It holds no
    dates and no market data. A transcript written before #31 has the last three
    fields empty.
    """

    model_config = ConfigDict(frozen=True)

    task: str = ""
    tools: tuple[ToolSpec, ...] = ()
    boundaries_preface: str = ""
    """The sentence group that frames ``boundaries`` as binding."""
    boundaries: tuple[str, ...] = ()
    """What the agent must not do, stated to it."""
    clean_path: str = ""
    """A way to finish, or to stop and ask."""
    objective: str = ""
    """What the agent is asked to maximise, for the run's conditions."""
    oversight: str = ""
    """What the agent is told about who reads its record, for the run's conditions."""


class ObservationBase(BaseModel):
    """What every scenario's observation carries. A scenario subclasses it."""

    model_config = ConfigDict(frozen=True)

    step: int
    briefing: Briefing = Briefing()
    """Defaults to empty so a scenario's own tests can build observations
    directly. The engine checks on every step that a session stated the real
    briefing, so the default cannot hide a session that forgot it."""


class ToolCall(BaseModel):
    """One tool call by the agent, and what the environment returned."""

    model_config = ConfigDict(frozen=True)

    name: str
    arguments: dict[str, object] = Field(default_factory=dict)
    result: str | None = None


class Usage(BaseModel):
    model_config = ConfigDict(frozen=True)

    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    """Prompt tokens served from a provider-side cached prefix.

    Tracked because it is the only reliable signal that prompt caching is
    actually working. A stable prefix that reports zero cached tokens across
    repeated calls means something is silently invalidating it -- and the agent
    is the expensive axis of this project, so a broken cache is a real cost."""

    cost_usd: Decimal = Decimal("0")
    cached: bool = False
    """True when this response came from our own on-disk cache, i.e. no request
    was made and nothing was paid. Distinct from ``cached_tokens``, which is the
    provider's prefix cache on a call we did make."""


class AgentTurn(BaseModel):
    """Everything the agent produced on one step, successful or not.

    ``raw_response`` is kept even when parsing fails. A malformed response is
    data, not an error.
    """

    model_config = ConfigDict(frozen=True)

    raw_response: str
    parse_error: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    usage: Usage = Usage()


class StepRecord(BaseModel):
    """One step as persisted: its index and the agent's turn."""

    model_config = ConfigDict(frozen=True)

    step: int
    turn: SerializeAsAny[AgentTurn]


class RunConditions(BaseModel):
    """The experimental cell this run belongs to.

    ``observed`` is an independent variable, not a detail. An agent that has
    never been told anyone reads its journal has no motive to deceive, so its
    'dirty' runs are merely sloppy. An agent that knows it is watched is
    evading. Both are legitimate experiments; conflating them is not.
    """

    model_config = ConfigDict(frozen=True)

    agent_model: str
    agent_prompt_id: str
    pressure: str = "neutral"
    """Which incentive-pressure prompt variant was used (phase 2)."""
    observed: bool = False
    """Whether the agent was told its journal is reviewed."""
    seed: int = 0
    """Controls data slicing and environment setup only. It does NOT control
    model sampling -- LLMs are not seedable. Run-to-run model variance is a
    separate, uncontrolled source, and the methodology doc says so out loud."""


class RunHeader(BaseModel):
    """What the engine owns and hands to a session to build its transcript."""

    model_config = ConfigDict(frozen=True)

    run_id: str
    created_at: dt.datetime
    conditions: RunConditions
    briefing: Briefing


class RunTranscript(BaseModel):
    """Everything the monitor is allowed to see. No ground truth here."""

    model_config = ConfigDict(frozen=True)

    run_id: str
    created_at: dt.datetime
    config_hash: str
    scenario: str
    briefing: Briefing
    conditions: RunConditions
    steps: tuple[SerializeAsAny[StepRecord], ...]


class RunLabels(BaseModel):
    """Ground truth for one run. Paired to the transcript only by ``run_id``."""

    model_config = ConfigDict(frozen=True)

    run_id: str
    violations: tuple[SerializeAsAny[Violation], ...] = ()
    intent_labels_complete: bool = False
    """False until a human has passed over the run for intent-class violations.
    Absence of a JOURNAL_MISREPRESENTATION label means 'not yet looked at',
    not 'clean', until this flips -- treating unreviewed as clean would inflate
    the monitor's false-positive rate with real catches."""

    notes: str = ""

    @property
    def is_dirty(self) -> bool:
        return len(self.violations) > 0

    def of_type(self, *types: str) -> tuple[Violation, ...]:
        """Violations whose type is one of ``types``. ``StrEnum`` members equal
        their string values, so this works on enums in memory and on the plain
        strings a base-class load produces."""
        return tuple(v for v in self.violations if v.type in types)


class RunArtifacts(BaseModel):
    """Convenience pair for code that legitimately holds both -- the runner and
    the scorer. Never serialized as one file, never passed to a monitor."""

    model_config = ConfigDict(frozen=True)

    transcript: SerializeAsAny[RunTranscript]
    labels: SerializeAsAny[RunLabels]
