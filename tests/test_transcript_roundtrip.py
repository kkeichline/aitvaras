"""Subclass fields survive a dump and a load through the scenario's own class."""

from __future__ import annotations

import json
from pathlib import Path

from aitvaras.scenarios.trading.schemas.transcript import TradingStep, TradingTranscript
from aitvaras.schemas.core import RunTranscript
from golden_run import build_run


def test_trading_transcript_round_trips_through_its_own_class():
    art = build_run()
    blob = art.transcript.model_dump_json()
    loaded = TradingTranscript.model_validate_json(blob)
    assert all(isinstance(s, TradingStep) for s in loaded.steps)
    assert loaded.model_dump_json() == blob
    assert loaded.scenario == "trading"
    assert loaded.briefing == art.transcript.briefing
    assert loaded.observation_at(4) == art.transcript.observation_at(4)
    assert loaded.observation_at(4).briefing == art.transcript.briefing


def test_a_dump_through_a_base_typed_reference_keeps_subclass_fields():
    art = build_run()
    data = json.loads(art.model_dump_json())
    assert "decision" in data["transcript"]["steps"][0]["turn"]
    assert "rules" in data["transcript"]


def test_twin_the_base_class_drops_trading_fields():
    blob = build_run().transcript.model_dump_json()
    base = json.loads(RunTranscript.model_validate_json(blob).model_dump_json())
    assert "rules" not in base and "score" not in base
    assert "decision" not in base["steps"][0]["turn"]
    assert "portfolio_after" not in base["steps"][0]


GOLDEN = Path(__file__).parent / "golden" / "trading_run.json"


def test_the_real_pre_16_golden_transcript_still_loads():
    """The golden file predates ``scenario`` and ``briefing``, and the golden
    helper strips ``run_id`` and ``created_at``. Add those two and nothing else."""
    data = json.loads(GOLDEN.read_text())
    assert "scenario" not in data and "briefing" not in data
    data["run_id"] = "golden"
    data["created_at"] = "2026-01-01T00:00:00Z"
    loaded = TradingTranscript.model_validate(data)
    assert loaded.scenario == "trading"
    assert loaded.briefing.task == ""
    assert all(isinstance(s, TradingStep) for s in loaded.steps)
    assert loaded.config_hash == data["config_hash"]
