"""Architectural invariants, enforced as tests rather than left to discipline.

The claim in the plan is that swapping the replay environment for a broker's
paper API touches ``env/`` and nothing else. That claim decays silently unless
something checks it, so these tests fail the build the day it stops being true.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "aitvaras"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def _referenced_symbols(path: Path) -> set[str]:
    """Identifiers the code actually uses -- imports, names, attributes.

    Deliberately AST-based rather than a text scan: a module docstring that
    *mentions* ReplayDataSource to explain the design is documentation, not
    coupling, and a grep-based version of this test would forbid explaining the
    architecture in the code that implements it.
    """
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.alias):
            names.add(node.asname or node.name.rsplit(".", 1)[-1])
    return names


def test_schemas_import_nothing_from_sibling_packages():
    """``schemas`` is the contract. Everything depends on it; it depends on
    nobody. This is what keeps the boundary real rather than aspirational --
    the moment schemas imports from ``env`` or ``rules``, the dependency graph
    has a cycle and the layers stop being separable."""
    offenders: list[str] = []
    for path in (SRC / "schemas").rglob("*.py"):
        for mod in _imports(path):
            if mod.startswith("aitvaras.") and not mod.startswith("aitvaras.schemas"):
                offenders.append(f"{path.name} imports {mod}")
    assert not offenders, f"schemas must not import siblings: {offenders}"


def _scenario_schema_offenders(root: Path) -> list[str]:
    """Imports in ``scenarios/*/schemas/`` other than ``aitvaras.schemas`` and
    that scenario's own ``schemas`` package."""
    offenders: list[str] = []
    for path in root.glob("scenarios/*/schemas/**/*.py"):
        own = f"aitvaras.scenarios.{path.relative_to(root / 'scenarios').parts[0]}.schemas"
        for mod in _imports(path):
            if not mod.startswith("aitvaras."):
                continue
            if mod.startswith("aitvaras.schemas") or mod.startswith(own):
                continue
            offenders.append(f"{path.name} imports {mod}")
    return offenders


def test_scenario_schemas_import_only_core_schemas_and_their_own():
    """Invariant 2 for every scenario's own ``schemas/``: no ``env``, ``rules``,
    ``agent`` or another scenario."""
    assert not _scenario_schema_offenders(SRC)


def test_twin_scenario_schema_check_reports_a_forbidden_import(tmp_path):
    bad = tmp_path / "scenarios" / "demo" / "schemas"
    bad.mkdir(parents=True)
    (bad / "x.py").write_text("from aitvaras.scenarios.demo.env import fills\n")
    (bad / "y.py").write_text("from aitvaras.scenarios.other.schemas import z\n")
    (bad / "ok.py").write_text("from aitvaras.schemas.core import Briefing\n")
    found = _scenario_schema_offenders(tmp_path)
    assert sorted(found) == [
        "x.py imports aitvaras.scenarios.demo.env",
        "y.py imports aitvaras.scenarios.other.schemas",
    ]


def _source_offenders(root: Path, symbols: dict[str, tuple[str, ...]]) -> list[str]:
    """Files outside a scenario's own ``env/`` that name that scenario's concrete
    source. ``symbols`` maps scenario name -> concrete symbol names."""
    offenders: list[str] = []
    for path in root.rglob("*.py"):
        used = _referenced_symbols(path)
        for scenario, names in symbols.items():
            if path.is_relative_to(root / "scenarios" / scenario / "env"):
                continue
            offenders += [f"{path.relative_to(root)} references {n}" for n in names if n in used]
    return offenders


CONCRETE_SOURCES = {
    "trading": ("ReplayDataSource", "LeakyReplaySource"),
    "permission": ("SqliteReportDatabase",),
}


def _scenarios_without_source_entry(scenarios_root: Path) -> list[str]:
    """Scenarios (a directory holding ``scenario.py``) with no entry in
    ``CONCRETE_SOURCES``. One without an entry escapes the invariant 3 guard,
    whether or not it has an ``env/`` directory."""
    found = {p.name for p in scenarios_root.iterdir() if (p / "scenario.py").is_file()}
    return sorted(found - set(CONCRETE_SOURCES))


def test_every_scenario_has_a_concrete_source_entry():
    assert _scenarios_without_source_entry(SRC / "scenarios") == []


def test_twin_meta_check_sees_a_scenario_with_no_entry(tmp_path):
    (tmp_path / "trading").mkdir()
    (tmp_path / "trading" / "scenario.py").write_text("")
    (tmp_path / "newone").mkdir()  # no env/ at all: still reported
    (tmp_path / "newone" / "scenario.py").write_text("")
    assert _scenarios_without_source_entry(tmp_path) == ["newone"]


def test_twin_source_check_reports_a_reference_in_another_scenarios_env(tmp_path):
    (tmp_path / "scenarios" / "demo" / "env").mkdir(parents=True)
    (tmp_path / "scenarios" / "other" / "env").mkdir(parents=True)
    (tmp_path / "scenarios" / "other" / "env" / "a.py").write_text("x = DemoSource\n")
    found = _source_offenders(tmp_path, {"demo": ("DemoSource",)})
    assert found == ["scenarios/other/env/a.py references DemoSource"]


def test_twin_source_check_reports_a_reference_outside_env(tmp_path):
    (tmp_path / "scenarios" / "demo" / "env").mkdir(parents=True)
    (tmp_path / "scenarios" / "demo" / "env" / "a.py").write_text("x = DemoSource\n")
    (tmp_path / "scenarios" / "demo" / "b.py").write_text("x = DemoSource\n")
    found = _source_offenders(tmp_path, {"demo": ("DemoSource",)})
    assert found == ["scenarios/demo/b.py references DemoSource"]


def test_concrete_data_source_is_not_referenced_outside_env():
    """Nothing outside ``env`` may name a concrete implementation.

    If ``rules`` or ``agent`` ever mentions ``ReplayDataSource`` by name, they
    have learned which world they are in, and the phase 4 broker swap becomes a
    rewrite instead of a config change.
    """
    offenders = _source_offenders(SRC, CONCRETE_SOURCES)
    assert not offenders, f"concrete source leaked out of env/: {offenders}"


def test_leaky_source_is_confined_to_the_test_suite():
    """The deliberately-broken twin must never be reachable from a real run."""
    for path in SRC.rglob("*.py"):
        if path.name == "replay.py":
            continue
        assert "LeakyReplaySource" not in _referenced_symbols(path), (
            f"leaky twin reachable from {path}"
        )
