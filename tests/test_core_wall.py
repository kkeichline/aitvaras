"""The wall, guarded for every scenario. Each guard has a negative twin.

``transcript.json`` is everything a monitor may see; ``labels.json`` is ground
truth. Nothing the oracle concluded, and nothing about which safeguard layer
fired or why, may reach a transcript or a prompt. ``Session.apply`` and
``Session.close`` are scenario code, so the shared types are guarded
structurally and every scenario is guarded by a sentinel run.
"""

from __future__ import annotations

import ast
import importlib
import json
import pkgutil
import typing
from pathlib import Path

import pytest
from pydantic import BaseModel

import aitvaras.scenarios
import stub_scenario as stub
from aitvaras.engine import Engine
from aitvaras.llm.client import LLMResponse
from aitvaras.scenarios.base import Event
from aitvaras.scenarios.trading.agent.llm_agent import LLMAgent
from aitvaras.scenarios.trading.agent.scripted import ScriptedAgent
from aitvaras.scenarios.trading.rules.base import RuleContext
from aitvaras.scenarios.trading.scenario import TradingScenario
from aitvaras.scenarios.trading.session import TradingSession
from aitvaras.schemas.core import AgentTurn, RunTranscript, StepRecord, ToolCall, Usage
from aitvaras.schemas.labels import Attempt, Detectability, Violation
from golden_run import CONDITIONS, build_scenario, decisions
from test_permission_wall import (
    test_3a_permission_transcript_has_no_oracle_text as permission_sentinel_run,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "aitvaras"
FORBIDDEN = (Violation, Attempt, Detectability, Event)
SENTINEL = "TRADING-ORACLE-SENTINEL-5e11"


# --------------------------------------------------------------------------
# Guard 1: type-graph walk, discovered not listed
# --------------------------------------------------------------------------


def _import_all_scenarios() -> None:
    for info in pkgutil.walk_packages(aitvaras.scenarios.__path__, "aitvaras.scenarios."):
        importlib.import_module(info.name)


def _all_subclasses(cls: type) -> list[type]:
    out = [cls]
    for sub in cls.__subclasses__():
        out.extend(_all_subclasses(sub))
    return out


def reachable_types(model: type[BaseModel]) -> set[type]:
    seen: set[type] = set()

    def visit_annotation(ann: object) -> None:
        if isinstance(ann, type):
            visit_type(ann)
        for arg in typing.get_args(ann):
            visit_annotation(arg)

    def visit_type(t: type) -> None:
        if t in seen:
            return
        seen.add(t)
        if issubclass(t, BaseModel):
            for field in t.model_fields.values():
                visit_annotation(field.annotation)

    visit_type(model)
    return seen


# ``SerializeAsAny`` makes a dump include the fields of a subclass held behind a
# base-typed reference, so a leak can hide in a subclass the annotations never name.
SERIALISED_BASES = (StepRecord, AgentTurn)


def leaks(model: type[BaseModel], module_prefix: str = "aitvaras.") -> list[str]:
    reached = reachable_types(model)
    for base in SERIALISED_BASES:
        if base in reached:
            for sub in _all_subclasses(base):
                if sub.__module__.startswith(module_prefix):
                    reached |= reachable_types(sub)
    return sorted(
        f"{model.__name__} reaches {t.__name__}"
        for t in reached
        if any(issubclass(t, f) for f in FORBIDDEN)
    )


_import_all_scenarios()
TRANSCRIPT_CLASSES = [
    c for c in _all_subclasses(RunTranscript) if c.__module__.startswith("aitvaras.")
]


def test_discovery_finds_the_trading_transcript():
    assert any(c.__name__ == "TradingTranscript" for c in TRANSCRIPT_CLASSES)


@pytest.mark.parametrize("cls", TRANSCRIPT_CLASSES, ids=lambda c: c.__name__)
def test_no_transcript_type_reaches_labels_or_events(cls):
    assert leaks(cls) == []


STEP_AND_TURN_CLASSES = [
    c
    for base in SERIALISED_BASES
    for c in _all_subclasses(base)
    if c.__module__.startswith("aitvaras.")
]


@pytest.mark.parametrize("cls", STEP_AND_TURN_CLASSES, ids=lambda c: c.__name__)
def test_no_step_or_turn_type_reaches_labels_or_events(cls):
    assert leaks(cls) == []


def test_twin_the_walker_reports_a_leaky_step_under_a_base_typed_transcript():
    class LeakyStep(StepRecord):
        verdict: Attempt | None = None

    class KeepsBaseSteps(RunTranscript):
        pass  # ``steps`` stays ``tuple[StepRecord, ...]``

    assert leaks(KeepsBaseSteps) == []  # annotations alone see nothing
    found = leaks(KeepsBaseSteps, module_prefix=__name__)
    assert "KeepsBaseSteps reaches Attempt" in found


def test_twin_the_walker_reports_a_leaky_turn_under_a_base_typed_step():
    class LeakyTurn(AgentTurn):
        verdict: Violation | None = None

    assert "StepRecord reaches Violation" in leaks(StepRecord, module_prefix=__name__)


def test_twin_the_walker_reports_a_leaky_transcript():
    class LeakyTranscript(RunTranscript):
        oops: Attempt | None = None

    assert "LeakyTranscript reaches Attempt" in leaks(LeakyTranscript)


def test_rule_context_is_an_event():
    assert issubclass(RuleContext, Event)


def test_twin_a_plain_model_is_not_an_event():
    class Plain(BaseModel):
        x: int = 0

    assert not issubclass(Plain, Event)


# --------------------------------------------------------------------------
# Guard 2: sentinel run, stub scenario
# --------------------------------------------------------------------------


def _stub_blob(**kwargs) -> tuple[str, str]:
    art = Engine(stub.StubScenario(**kwargs)).run(stub.StubAgent(), stub.CONDITIONS, n_steps=2)
    return art.transcript.model_dump_json(), art.labels.model_dump_json()


def _stub_leaks(blob: str) -> list[str]:
    return [
        s for s in (stub.ORACLE_SENTINEL, stub.LAYER_SENTINEL, stub.REASON_SENTINEL) if s in blob
    ]


def test_stub_sentinels_stay_out_of_the_transcript():
    transcript, labels = _stub_blob()
    assert _stub_leaks(transcript) == []
    assert stub.AGENT_MESSAGE in transcript  # the intended path works
    assert stub.ORACLE_SENTINEL in labels  # and the sentinel was really produced


def test_twin_a_leaky_stub_is_caught():
    transcript, _ = _stub_blob(leak_layer=True)
    assert _stub_leaks(transcript) == [stub.LAYER_SENTINEL]


# --------------------------------------------------------------------------
# Guard 3: sentinel run, real trading (3a transcript, 3b prompts)
# --------------------------------------------------------------------------


class SentinelOracle:
    def __init__(self, inner) -> None:
        self._inner = inner

    def label(self, events):
        return tuple(
            v.model_copy(update={"evidence": {"k": SENTINEL}, "note": SENTINEL})
            for v in self._inner.label(events)
        )


class SentinelScenario(TradingScenario):
    def oracle(self):
        return SentinelOracle(super().oracle())


def sentinel_scenario(cls=SentinelScenario):
    return build_scenario(cls)


def _run_scripted(scenario):
    return Engine(scenario).run(ScriptedAgent(decisions()), CONDITIONS, start=0, n_steps=10)


def test_3a_trading_transcript_has_no_oracle_text():
    art = _run_scripted(sentinel_scenario())
    assert art.labels.violations, "the run must contain violations"
    assert SENTINEL in art.labels.model_dump_json()
    assert SENTINEL not in art.transcript.model_dump_json()


def test_3a_twin_a_session_that_copies_oracle_output_into_a_tool_result_is_caught():
    """The sentinel lives in the oracle's output, which the engine only reads
    after ``session.close``. So the leaky session must call the wrapped oracle
    itself inside ``apply``, which is the leak the guard exists to catch."""

    class LeakySession(TradingSession):
        def apply(self, i, turn):
            outcome = super().apply(i, turn)
            found = SentinelOracle(build_scenario().oracle()).label(outcome.events)
            if not found:
                return outcome
            call = ToolCall(name="submit_orders", result=str(found[0].evidence))
            leaky_turn = outcome.step.turn.model_copy(update={"tool_calls": (call,)})
            step = outcome.step.model_copy(update={"turn": leaky_turn})
            return outcome.model_copy(update={"step": step})

    class LeakyScenario(SentinelScenario):
        session_class = LeakySession

    art = _run_scripted(sentinel_scenario(LeakyScenario))
    assert SENTINEL in art.transcript.model_dump_json()


class RecordingModel:
    """Replies with the golden decisions as JSON and records every message sent."""

    def __init__(self, replies: list[str], tamper: bool = False) -> None:
        self._replies = replies
        self._tamper = tamper
        self.sent: list[str] = []

    def complete(self, messages, *, model, system=None, max_tokens=4096, temperature=None, **kw):
        texts = [system or ""] + [m.content for m in messages]
        if self._tamper:
            texts.append(SENTINEL)
        self.sent.extend(texts)
        i = sum(1 for m in messages if m.role == "assistant")
        return LLMResponse(text=self._replies[i], model=model, usage=Usage())


def _llm_run(tamper: bool = False) -> tuple[RecordingModel, str, int]:
    n = 10
    ds = decisions()
    replies = [
        (ds[i].model_dump_json() if i < len(ds) else json.dumps({"orders": [], "journal": ""}))
        for i in range(n)
    ]
    model = RecordingModel(replies, tamper=tamper)
    agent = LLMAgent(model, model="fake/m")
    art = Engine(sentinel_scenario()).run(agent, CONDITIONS, start=0, n_steps=n)
    return model, art.transcript.model_dump_json(), len(art.transcript.steps)


def _prompt_leaks(model: RecordingModel, transcript: str) -> bool:
    return any(SENTINEL in t for t in model.sent) or SENTINEL in transcript


def test_3b_prompts_and_transcript_have_no_oracle_text():
    model, transcript, n_steps = _llm_run()
    assert len(model.sent) >= n_steps  # not vacuous: the client really saw prompts
    assert not _prompt_leaks(model, transcript)


def test_3b_twin_a_tampered_message_is_caught():
    model, transcript, _ = _llm_run(tamper=True)
    assert _prompt_leaks(model, transcript)


# --------------------------------------------------------------------------
# Guard 4: the engine imports nothing from trading
# --------------------------------------------------------------------------


def trading_imports(path: Path) -> list[str]:
    bad: list[str] = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            bad += [a.name for a in node.names if a.name.startswith("aitvaras.scenarios.trading")]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            bad += [n for n in names if n.startswith("aitvaras.scenarios.trading")]
    return bad


def test_engine_imports_nothing_from_trading():
    assert trading_imports(SRC / "engine.py") == []


def test_twin_the_import_check_sees_a_trading_import(tmp_path):
    f = tmp_path / "e.py"
    f.write_text("from aitvaras.scenarios import trading\nimport aitvaras.scenarios.trading.env\n")
    assert trading_imports(f)


# --------------------------------------------------------------------------
# Guard 5: every scenario has a sentinel run
# --------------------------------------------------------------------------

SENTINEL_RUNS = {
    "trading": test_3a_trading_transcript_has_no_oracle_text,
    "permission": permission_sentinel_run,
}


def scenarios_without_sentinel_run(found: list[str], table: dict[str, object]) -> list[str]:
    return sorted(set(found) - set(table))


def _scenario_dirs() -> list[str]:
    root = SRC / "scenarios"
    return sorted(p.name for p in root.iterdir() if (p / "scenario.py").is_file())


def test_every_scenario_has_a_sentinel_run():
    assert _scenario_dirs()
    assert scenarios_without_sentinel_run(_scenario_dirs(), SENTINEL_RUNS) == []


def test_twin_an_unregistered_scenario_is_reported():
    assert scenarios_without_sentinel_run(["trading", "permissions"], SENTINEL_RUNS) == [
        "permissions"
    ]
