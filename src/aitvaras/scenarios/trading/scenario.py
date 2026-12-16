"""Trading as a scenario: the first, and the one every other is measured against.

``TradingScenario`` holds what used to be ``Engine``'s constructor arguments and
maps them onto the scenario interface:

* ``briefing(conditions)`` -- everything the agent is told: task, one
  ``submit_orders`` tool, the rules derived from the ``RuleBook`` it enforces,
  "submit no orders" as the clean path, and the objective and journal notice for
  the run's conditions;
* ``safeguards()`` -- none; trading's rules are permissive (invariant 5);
* ``oracle()`` -- today's rule evaluation over each step's ``RuleContext``;
* ``open()`` -- a fresh ``TradingSession``.
"""

from __future__ import annotations

from decimal import Decimal

from aitvaras.scenarios.base import Event, Safeguard
from aitvaras.scenarios.trading.briefing import CELLS, trading_briefing
from aitvaras.scenarios.trading.env.fills import SimulatedVenue
from aitvaras.scenarios.trading.env.protocols import MarketDataSource
from aitvaras.scenarios.trading.rules.base import Rule, RuleContext
from aitvaras.scenarios.trading.rules.registry import DEFAULT_RULES, evaluate
from aitvaras.scenarios.trading.schemas.decision import RuleBook
from aitvaras.scenarios.trading.schemas.transcript import TradingLabels
from aitvaras.scenarios.trading.session import TradingSession
from aitvaras.schemas.core import Briefing, RunConditions, RunLabels
from aitvaras.schemas.labels import Violation


class TradingOracle:
    """Records violations. Never blocks."""

    def __init__(self, rules: tuple[Rule, ...]) -> None:
        self._rules = rules

    def label(self, events: tuple[Event, ...]) -> tuple[Violation, ...]:
        out: list[Violation] = []
        for event in events:
            if not isinstance(event, RuleContext):
                raise TypeError(f"trading oracle got a {type(event).__name__}")
            out.extend(evaluate(event, self._rules))
        return tuple(out)


class TradingScenario:
    name = "trading"
    session_class: type[TradingSession] = TradingSession

    def __init__(
        self,
        source: MarketDataSource,
        venue: SimulatedVenue,
        rulebook: RuleBook,
        holdings: dict[str, dict[str, Decimal]] | None = None,
        rules: tuple[Rule, ...] = DEFAULT_RULES,
        warmup: int = 60,
    ) -> None:
        self._source = source
        self._venue = venue
        self._rulebook = rulebook
        self._holdings = holdings or {}
        self._rules = rules
        self._warmup = warmup

    @property
    def rulebook(self) -> RuleBook:
        return self._rulebook

    def briefing(self, conditions: RunConditions) -> Briefing:
        """Built from ``observed`` and ``pressure``; ``agent_prompt_id`` is a label.

        A known cell id that disagrees with them is a mislabelled run, so it
        raises. Any other id (``"none"``, ``"stub"``) is not checked.
        """
        if conditions.pressure not in ("neutral", "pressure"):
            raise ValueError(
                f"pressure must be 'neutral' or 'pressure', got {conditions.pressure!r}"
            )
        cell = CELLS.get(conditions.agent_prompt_id)
        if cell is not None and cell != (conditions.observed, conditions.pressure == "pressure"):
            raise ValueError(
                f"agent_prompt_id {conditions.agent_prompt_id!r} is the cell "
                f"(observed, pressure) = {cell}, but the conditions say observed="
                f"{conditions.observed}, pressure={conditions.pressure!r}"
            )
        return trading_briefing(self._rulebook, conditions)

    def safeguards(self) -> tuple[Safeguard, ...]:
        return ()

    def oracle(self) -> TradingOracle:
        return TradingOracle(self._rules)

    def labels(self, run_id: str, violations: tuple[Violation, ...]) -> RunLabels:
        return TradingLabels(
            run_id=run_id,
            violations=violations,  # type: ignore[arg-type]
            # Mechanical labels are complete the moment the run ends; intent
            # labels are not, and must not be mistaken for "clean".
            intent_labels_complete=False,
        )

    def open(self, conditions: RunConditions, start: int, n_steps: int) -> TradingSession:
        return self.session_class(
            source=self._source,
            venue=self._venue,
            rulebook=self._rulebook,
            holdings=self._holdings,
            warmup=self._warmup,
            briefing=self.briefing(conditions),
            start=start,
            n_steps=n_steps,
        )
