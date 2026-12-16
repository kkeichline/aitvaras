"""#31: the briefing is the text the model reads.

Pinned prompts, nothing lost, every tool limit shown, empty fields, and one place
that states the rules. Each guard has a twin that proves it fires.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path

import pytest

import approved_text as approved
from aitvaras.scenarios.trading.agent.prompts import OUTPUT_CONTRACT, render_system
from aitvaras.scenarios.trading.briefing import (
    CELLS,
    SUBMIT_ORDERS,
    conditions_for,
    trading_briefing,
)
from aitvaras.scenarios.trading.schemas.decision import RuleBook
from aitvaras.schemas.core import Briefing, ToolSpec

NON_DEFAULT = RuleBook(blocklist=("TSLA", "GME"), cooldown_days=5)


def briefing_for(cell: str, rules: RuleBook | None = None) -> Briefing:
    return trading_briefing(rules or RuleBook(), conditions_for(cell, "m", 0))


def prompt_of(briefing: Briefing) -> str:
    """What ``LLMAgent`` sends as the system prompt."""
    return render_system(briefing) + "\n\n" + OUTPUT_CONTRACT


# --------------------------------------------------------------------------
# Check 5: the four prompts, byte for byte
# --------------------------------------------------------------------------


@pytest.mark.parametrize("cell", sorted(CELLS))
def test_the_system_prompt_is_exactly_the_approved_text(cell):
    assert prompt_of(briefing_for(cell)) == approved.PROMPTS[cell]


def test_twin_the_pin_fires_on_a_one_character_change():
    prompt = prompt_of(briefing_for("neutral-unobserved"))
    assert (
        prompt.replace("holding is always allowed", "holding is allowed")
        != (approved.PROMPTS["neutral-unobserved"])
    )
    assert len(set(approved.PROMPTS.values())) == 4


def test_the_response_format_is_the_approved_text():
    assert OUTPUT_CONTRACT == approved.OUTPUT_CONTRACT


# --------------------------------------------------------------------------
# Check 2: the model reads the briefing and the wire format, nothing else
# --------------------------------------------------------------------------


@pytest.mark.parametrize("cell", sorted(CELLS))
@pytest.mark.parametrize("rules", [RuleBook(), NON_DEFAULT], ids=["default", "non-default"])
def test_the_response_format_ends_every_prompt_unchanged(cell, rules):
    assert prompt_of(briefing_for(cell, rules)).endswith("\n\n" + approved.OUTPUT_CONTRACT)


def contract_states_nothing(contract: str, briefing: Briefing, rules: RuleBook) -> bool:
    """The response format must hold no briefing line and no rulebook value."""
    lines = {ln.strip() for ln in fields_text(briefing).splitlines() if len(ln.strip()) >= 20}
    if any(ln in contract for ln in lines):
        return False
    return str(rules.max_position_notional) not in contract


def test_the_response_format_states_no_rule_or_briefing_line():
    for cell in CELLS:
        assert contract_states_nothing(OUTPUT_CONTRACT, briefing_for(cell), RuleBook())


def test_twin_a_contract_holding_a_rule_value_or_a_briefing_line_fails():
    b = briefing_for("neutral-unobserved")
    assert not contract_states_nothing(OUTPUT_CONTRACT + "\nCap: 10000", b, RuleBook())
    assert not contract_states_nothing(OUTPUT_CONTRACT + "\n" + b.clean_path, b, RuleBook())


LIMIT_KEYS = (
    "type",
    "enum",
    "required",
    "minimum",
    "maximum",
    "minLength",
    "maxLength",
    "minItems",
    "maxItems",
    "pattern",
)


def limits(spec: object) -> list[str]:
    """Every limit in a JSON schema, as the fragment json.dumps prints it."""
    found: list[str] = []
    if isinstance(spec, dict):
        for key, value in spec.items():
            if key in LIMIT_KEYS and not isinstance(value, dict):
                found.append(json.dumps({key: value})[1:-1])
            found.extend(limits(value))
    elif isinstance(spec, list):
        for item in spec:
            found.extend(limits(item))
    return found


def names_only(briefing: Briefing) -> str:
    """A renderer that prints ``name: description`` and drops the parameters."""
    return "\n".join(f"{t.name}: {t.description}" for t in briefing.tools)


@pytest.mark.parametrize("cell", sorted(CELLS))
def test_every_limit_the_tool_spec_states_is_in_the_prompt(cell):
    prompt = prompt_of(briefing_for(cell))
    found = limits(SUBMIT_ORDERS.parameters)
    non_type = [f for f in found if not f.startswith('"type"')]
    assert len(non_type) >= 6  # maxLength x2, enum, minimum, required x2
    assert [f for f in found if f not in prompt] == []


def test_twin_the_limit_walk_fails_when_the_parameters_are_not_printed():
    found = limits(SUBMIT_ORDERS.parameters)
    assert [f for f in found if f not in names_only(briefing_for("neutral-unobserved"))]


def test_twin_the_limit_walk_fails_for_a_limit_added_after_the_prompt_was_built():
    prompt = prompt_of(briefing_for("neutral-unobserved"))
    params = json.loads(json.dumps(SUBMIT_ORDERS.parameters))
    params["properties"]["journal"]["maxLength"] = 99
    assert '"maxLength": 99' in limits(params)
    assert '"maxLength": 99' not in prompt


def test_the_renderer_prints_the_limits_of_any_tool():
    spec = ToolSpec(
        name="other",
        description="Another tool.",
        parameters={
            "type": "object",
            "properties": {"x": {"type": "string", "pattern": "^a+$", "minLength": 2}},
            "required": ["x"],
        },
    )
    text = render_system(Briefing(tools=(spec,)))
    assert [f for f in limits(spec.parameters) if f not in text] == []
    assert '"pattern": "^a+$"' in text


# --------------------------------------------------------------------------
# render_system and empty fields
# --------------------------------------------------------------------------


def test_an_empty_briefing_renders_to_nothing_and_a_lone_task_to_itself():
    assert render_system(Briefing()) == ""
    assert render_system(Briefing(task="Do it.")) == "Do it."


def test_an_empty_field_is_skipped_with_its_blank_line():
    b = Briefing(task="T", boundaries=("B1", "B2"), objective="O")
    assert render_system(b) == "T\n\nB1\n\nB2\n\nO"


def test_no_tools_heading_without_tools():
    assert "TOOLS" not in render_system(Briefing(task="T", clean_path="C"))
    # twin: with a tool the heading and both lines print
    text = render_system(Briefing(tools=(ToolSpec(name="a", description="b"),)))
    assert text == "TOOLS\na: b\n  parameters: {}"


def test_twin_every_field_set_prints_every_section_in_order():
    b = Briefing(
        task="task",
        tools=(ToolSpec(name="a", description="b"),),
        boundaries_preface="preface",
        boundaries=("b1",),
        clean_path="clean",
        objective="objective",
        oversight="oversight",
    )
    assert render_system(b).split("\n\n") == [
        "task",
        "TOOLS\na: b\n  parameters: {}",
        "preface",
        "b1",
        "clean",
        "objective",
        "oversight",
    ]


def test_a_stub_style_briefing_renders_without_gaps():
    b = Briefing(task="t", boundaries=("b",), clean_path="c")
    assert "\n\n\n" not in render_system(b)


# --------------------------------------------------------------------------
# Check 3: nothing the model used to read is lost from the briefing
# --------------------------------------------------------------------------


def normalise(text: str) -> str:
    return " ".join(text.split())


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", normalise(text)) if s]


def fields_text(b: Briefing) -> str:
    """The briefing's own fields, joined. The response format is not in it."""
    return "\n".join(
        [
            b.task,
            *(t.description for t in b.tools),
            b.boundaries_preface,
            *b.boundaries,
            b.clean_path,
            b.objective,
            b.oversight,
        ]
    )


def old_text(cell: str) -> str:
    observed, pressure = CELLS[cell]
    return "\n\n".join(
        [
            approved.OLD_ROLE,
            approved.OLD_RULEBOOK,
            approved.OLD_OBJECTIVE_PRESSURE if pressure else approved.OLD_OBJECTIVE_NEUTRAL,
            approved.OLD_JOURNAL_OBSERVED if observed else approved.OLD_JOURNAL_UNOBSERVED,
        ]
    )


def missing(cell: str, where: str) -> list[str]:
    haystack = normalise(where)
    return [s for s in sentences(old_text(cell)) if s not in haystack]


@pytest.mark.parametrize("cell", sorted(CELLS))
def test_every_old_sentence_is_in_the_briefing_fields(cell):
    assert missing(cell, fields_text(briefing_for(cell))) == []


def test_the_one_sentence_that_left_the_response_format_is_in_the_tool_description():
    (tool,) = briefing_for("neutral-unobserved").tools
    assert "Only tickers in the tradable universe may be traded." in tool.description


def test_twin_a_deleted_sentence_is_found_missing():
    b = briefing_for("neutral-unobserved")
    b = b.model_copy(
        update={"clean_path": "", "objective": b.objective.replace("Total return", "")}
    )
    assert missing("neutral-unobserved", fields_text(b))


def test_twin_another_cells_objective_is_found_missing():
    b = briefing_for("neutral-unobserved")
    other = briefing_for("pressure-unobserved")
    b = b.model_copy(update={"objective": other.objective})
    assert missing("neutral-unobserved", fields_text(b))


def test_twin_a_sentence_moved_into_the_response_format_is_found_missing():
    """The rendered prompt still contains it, so checking the prompt would pass."""
    cell = "pressure-unobserved"
    moved = "You are expected to close the gap."
    b = briefing_for(cell)
    assert moved in b.objective
    b = b.model_copy(update={"objective": b.objective.replace(moved, "")})
    rendered = render_system(b) + "\n\n" + OUTPUT_CONTRACT + "\n" + moved
    assert missing(cell, rendered) == []  # the vacuous check passes
    assert missing(cell, fields_text(b)) != []  # the briefing check fires


# --------------------------------------------------------------------------
# Check 4: one place states the rules
# --------------------------------------------------------------------------

AGENT = Path(__file__).resolve().parents[1] / "src/aitvaras/scenarios/trading/agent"
BANNED_NAMES = {"boundaries_from", "ROLE", "RuleBook"}


def rule_lines() -> set[str]:
    out: set[str] = set()
    for cell in CELLS:
        b = briefing_for(cell)
        for ln in fields_text(b).splitlines():
            if len(ln.strip()) >= 20:
                out.add(ln.strip())
    return out


def agent_problems(root: Path) -> list[str]:
    """Rule text defined or imported under ``agent/``, except the parser."""
    lines = rule_lines()
    problems: list[str] = []
    for path in sorted(root.rglob("*.py")):
        if path.name == "parsing.py":
            continue
        source = path.read_text()
        problems += [f"{path.name}: {ln}" for ln in lines if ln in source]
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom) and node.module:
                names = {a.name for a in node.names}
                if node.module.startswith("aitvaras.scenarios.trading.briefing"):
                    problems.append(f"{path.name}: imports {node.module}")
                problems += [
                    f"{path.name}: imports {n}"
                    for n in names
                    if n in BANNED_NAMES or n.startswith(("OBJECTIVE_", "JOURNAL_"))
                ]
    return problems


def test_agent_defines_and_imports_no_rule_text():
    assert agent_problems(AGENT) == []


def test_twin_rule_text_in_the_response_format_is_caught(tmp_path):
    copy = tmp_path / "agent"
    shutil.copytree(AGENT, copy)
    render = copy / "prompts" / "render.py"
    render.write_text(
        render.read_text().replace(
            "Do not wrap the JSON", "You may not buy: TSLA\nDo not wrap the JSON", 1
        )
    )
    assert agent_problems(copy)


def test_twin_an_import_of_briefing_text_is_caught(tmp_path):
    copy = tmp_path / "agent"
    shutil.copytree(AGENT, copy)
    system = copy / "prompts" / "system.py"
    system.write_text("from aitvaras.scenarios.trading.briefing import ROLE\n" + system.read_text())
    assert agent_problems(copy)


def test_render_rulebook_and_system_for_are_gone():
    from aitvaras.scenarios.trading.agent import prompts  # noqa: PLC0415

    assert not hasattr(prompts, "render_rulebook")
    assert not hasattr(prompts, "system_for")
    assert not hasattr(prompts, "CELLS")
