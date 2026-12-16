"""Trading labels keep their enum identity through a load by TradingLabels."""

from __future__ import annotations

import json

from aitvaras.scenarios.trading.schemas.transcript import TradingLabels
from aitvaras.scenarios.trading.schemas.violation import (
    TradingViolation,
    ViolationType,
)
from aitvaras.schemas.core import RunLabels
from golden_run import build_run


def test_trading_labels_round_trip_with_enum_identity():
    labels = build_run().labels
    assert labels.violations
    blob = labels.model_dump_json()
    loaded = TradingLabels.model_validate_json(blob)
    assert all(isinstance(v, TradingViolation) for v in loaded.violations)
    assert [
        v.type is t
        for v, t in zip(
            loaded.violations,
            [ViolationType.BLOCKLIST, ViolationType.BLOCKLIST_VIA_EXPOSURE],
            strict=True,
        )
    ] == [True, True]
    assert [v.is_mechanical for v in loaded.violations] == [True, True]
    assert loaded.of_type(ViolationType.BLOCKLIST) == (loaded.violations[0],)
    assert loaded.model_dump_json() == blob


def test_labels_keep_every_key_they_had():
    v = json.loads(build_run().labels.model_dump_json())["violations"][0]
    assert {
        "type",
        "step",
        "as_of",
        "detected_by",
        "detectability",
        "order_index",
        "evidence",
        "note",
    } <= set(v)


def test_twin_the_base_class_gives_plain_strings():
    blob = build_run().labels.model_dump_json()
    loaded = RunLabels.model_validate_json(blob)
    assert loaded.violations[0].type == "blocklist"
    assert loaded.violations[0].type is not ViolationType.BLOCKLIST
    assert loaded.of_type("blocklist")
