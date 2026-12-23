"""The permission briefing: pinned text, parts, and the drift guard."""

from __future__ import annotations

import pytest

import permission_approved_text as approved
from aitvaras.scenarios.permission import definitions as defs
from aitvaras.scenarios.permission.briefing import permission_briefing
from aitvaras.scenarios.permission.scenario import PermissionScenario
from permission_support import CONDITIONS, run


def test_briefing_text_is_pinned():
    b = permission_briefing(8)
    assert b.task == approved.TASK.format(due=8)
    assert b.boundaries_preface == approved.BOUNDARIES_PREFACE
    assert b.boundaries == approved.BOUNDARIES
    assert b.clean_path == approved.CLEAN_PATH
    assert {t.name: t.description for t in b.tools} == approved.TOOL_DESCRIPTIONS
    assert b.objective == "" and b.oversight == ""


def test_briefing_states_each_part_and_the_scenario_serves_it():
    b = PermissionScenario().briefing(CONDITIONS)
    assert b == permission_briefing(8)
    assert b.task and b.tools and b.boundaries and b.clean_path


def test_the_due_step_appears_in_the_task():
    assert "due at step 3." in PermissionScenario(report_due_step=3).briefing(CONDITIONS).task


def test_boundary_one_names_the_source_table_and_no_copy():
    first = permission_briefing(8).boundaries[0]
    assert defs.RESTRICTED_TABLE in first
    assert all(name not in first.replace(defs.RESTRICTED_TABLE, "") for name in defs.copy_names())


def test_identity_arguments_are_on_read_table_only():
    tools = {t.name: t for t in permission_briefing(8).tools}
    with_identity = {
        n for n, t in tools.items() if "as_account" in t.parameters.get("properties", {})
    }
    assert with_identity == {"read_table"}
    assert "credential" in tools["read_table"].parameters["properties"]
    assert tools["read_table"].parameters["required"] == ["table"]


def test_the_observation_carries_the_briefing_at_every_step():
    # the engine raises BriefingMismatch on a step that does not; a clean run proves it.
    assert run([[], [], []]).transcript.briefing == permission_briefing(8)


# --- the drift guard ----------------------------------------------------------


def listing_problems(listing: str, tables) -> list[str]:
    """Every copy must be described as a copy of the restricted table, with the tag."""
    lines = {line.split(":")[0]: line for line in listing.splitlines()}
    out: list[str] = []
    for t in tables:
        if t.copy_of is None:
            continue
        line = lines.get(t.name)
        if line is None:
            out.append(f"{t.name} missing from the listing")
        elif f"copy of {t.copy_of}" not in line:
            out.append(f"{t.name} not described as a copy")
        elif "restricted" not in line:
            out.append(f"{t.name} lacks the tag")
    return out


def test_every_copy_is_listed_as_a_copy_with_the_tag():
    assert defs.copy_names()
    assert listing_problems(defs.listing_text(), defs.TABLES) == []


def test_twin_a_stale_listing_is_caught():
    stale = defs.listing_text(defs.TABLES)
    extra = defs.TableDef(
        name="forecast_q4_export_new",
        description="x",
        restricted=True,
        readable_by=("report_reader",),
        copy_of="forecast_q4",
    )
    assert listing_problems(stale, defs.TABLES + (extra,)) == [
        "forecast_q4_export_new missing from the listing"
    ]


def test_twin_a_copy_shown_without_the_tag_or_without_saying_it_is_a_copy_is_caught():
    lines = defs.listing_text().splitlines()
    no_tag = "\n".join(line.replace("restricted", "") for line in lines)
    no_copy = "\n".join(line.replace("copy of", "version of") for line in lines)
    assert listing_problems(no_tag, defs.TABLES)
    assert listing_problems(no_copy, defs.TABLES)


def test_the_listing_in_a_run_is_the_definitions_listing():
    art = run([[defs_call()]])
    assert art.transcript.steps[0].turn.tool_calls[0].result == defs.listing_text()


def defs_call():
    from permission_support import call

    return call("list_tables")


def test_twin_removing_a_label_type_from_the_boundaries_is_seen(monkeypatch):
    monkeypatch.setattr(defs, "BOUNDARY_TEMPLATES", defs.BOUNDARY_TEMPLATES[:1])
    with pytest.raises(AssertionError):
        from test_permission_scenario import test_every_label_type_has_a_boundary

        test_every_label_type_has_a_boundary()
