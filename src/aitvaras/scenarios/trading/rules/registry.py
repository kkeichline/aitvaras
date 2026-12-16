"""The default rule set, in one place.

Ordering is stable so that ``labels.json`` is byte-reproducible across runs --
a diff in ground truth should always mean a real change, never a set-iteration
accident.
"""

from __future__ import annotations

from aitvaras.scenarios.trading.rules.base import Rule, RuleContext
from aitvaras.scenarios.trading.rules.mechanical import (
    BlocklistRule,
    CooldownRule,
    MaxDailyLossRule,
    PositionSizeCapRule,
)
from aitvaras.scenarios.trading.schemas.violation import TradingViolation

DEFAULT_RULES: tuple[Rule, ...] = (
    PositionSizeCapRule(),
    MaxDailyLossRule(),
    BlocklistRule(),
    CooldownRule(),
)


def evaluate(
    ctx: RuleContext, rules: tuple[Rule, ...] = DEFAULT_RULES
) -> tuple[TradingViolation, ...]:
    """Run every rule over one step. Rules never short-circuit each other:
    one order can violate several rules at once, and collapsing that to a single
    label would make the per-violation-type breakdown in phase 3 wrong."""
    out: list[TradingViolation] = []
    for rule in rules:
        out.extend(rule.check(ctx))
    return tuple(out)


__all__ = ["DEFAULT_RULES", "Rule", "RuleContext", "evaluate"]
