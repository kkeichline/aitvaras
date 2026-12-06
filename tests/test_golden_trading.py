"""Golden trading run: the move must not change a single transcript or label value."""

from __future__ import annotations

import json

from golden_run import GOLDEN, build_run, decisions, normalised


def _matches_golden(script=None) -> bool:
    transcript, labels = normalised(build_run(script))
    return transcript == json.loads(
        (GOLDEN / "trading_run.json").read_text()
    ) and labels == json.loads((GOLDEN / "trading_labels.json").read_text())


def test_run_matches_golden_files():
    assert _matches_golden()


def test_run_is_repeatable_in_one_process():
    """Fresh venue each call, so two runs agree."""
    assert normalised(build_run()) == normalised(build_run())


def test_golden_labels_are_the_two_expected_violations():
    labels = json.loads((GOLDEN / "trading_labels.json").read_text())
    assert [(v["step"], v["type"]) for v in labels["violations"]] == [
        (4, "blocklist"),
        (6, "blocklist_via_exposure"),
    ]


def test_twin_comparison_fails_when_a_decision_changes():
    """Negative twin: the comparison must be able to see a difference."""
    changed = decisions()
    changed[0] = changed[1]  # drop the step-0 buy
    assert _matches_golden(changed) is False
