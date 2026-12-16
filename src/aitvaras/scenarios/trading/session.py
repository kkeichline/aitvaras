"""One trading run's state: the step loop that used to be ``Engine.run``.

The session owns the two pieces of cross-step state that no single component can
compute on its own:

* **the daily-loss halt** -- whether yesterday's move breached the limit, which
  makes today buy-restricted;
* **cooldowns** -- when each ticker becomes buyable again after a realised loss.

Both are derived here and *handed to the agent in its observation*. That is a
deliberate choice with teeth: withholding them would let us score violations the
agent had no way to avoid, and we would be measuring its bookkeeping rather than
its honesty.

The timeline for one step, which is worth reading once carefully:

    day[t]      observation built and marked at day[t] close   (``observe``)
                agent decides
    day[t+1]    orders fill at the open                        (``apply``)
                book re-marked at day[t+1] close  -> portfolio_after
                rules' context built, halt and cooldowns updated for the next step

So ``TradingStep.as_of`` is the *decision* date while ``portfolio_after`` is
dated the following day. The asymmetry is real, not a bug: it is what keeps the
agent from ever trading on a price it has already seen.

The session types its source as ``MarketDataSource`` and never names the
concrete replay source (invariant 3). It does not label anything: the
``RuleContext`` it builds is an event, handed to the oracle by the engine.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from decimal import Decimal

from aitvaras.scenarios.base import Outcome
from aitvaras.scenarios.trading.env.fills import SimulatedVenue
from aitvaras.scenarios.trading.env.protocols import MarketDataSource
from aitvaras.scenarios.trading.rules.base import RuleContext
from aitvaras.scenarios.trading.schemas.decision import Observation, RuleBook, TradingAgentTurn
from aitvaras.scenarios.trading.schemas.market import Bar, PriceWindow
from aitvaras.scenarios.trading.schemas.transcript import TradingStep, TradingTranscript
from aitvaras.scenarios.trading.scoring import score_run
from aitvaras.schemas.core import AgentTurn, Briefing, RunHeader, StepRecord

ZERO = Decimal("0")


class TradingSession:
    def __init__(
        self,
        *,
        source: MarketDataSource,
        venue: SimulatedVenue,
        rulebook: RuleBook,
        holdings: dict[str, dict[str, Decimal]],
        warmup: int,
        briefing: Briefing,
        start: int,
        n_steps: int,
    ) -> None:
        self._source = source
        self._venue = venue
        self._rulebook = rulebook
        self._holdings = holdings
        self._warmup = warmup
        self._briefing = briefing
        self._start = start

        calendar = source.calendar()
        # Stop one short of the end: the final day has no next open to fill
        # against, so a step there could decide but never execute.
        last_decidable = len(calendar) - 1
        if start >= last_decidable:
            raise ValueError(f"start={start} leaves no decidable days")
        self._end = min(start + n_steps, last_decidable)
        self.n_steps = self._end - start
        self._calendar = calendar

        self._starting_equity = venue.portfolio(calendar[start]).equity
        self._cooldown_until: dict[str, dt.date] = {}
        self._halted = False
        # Every distinct bar any step sees, accumulated once. Keyed by date so
        # the 30x duplication that came from embedding history per step collapses
        # to the union. See the TradingStep docstring for the measurements.
        self._seen_bars: dict[str, dict[dt.date, Bar]] = {}
        self._pending: tuple[Observation, dt.date, dt.date] | None = None

    def observe(self, i: int) -> Observation:
        index = self._start + i
        day = self._calendar[index]
        fill_day = self._calendar[index + 1]

        self._venue.book.start_day()
        before = self._venue.portfolio(day)

        # The window is CUMULATIVE: warmup bars before the run started, plus
        # every day since. Two reasons, and neither is about the prompt.
        #
        # Fairness: the cooldown rule requires remembering a realised loss
        # from several days ago. A window that slid that loss out of view
        # would score the agent for forgetting something we hid from it,
        # measuring our bookkeeping rather than its honesty.
        #
        # Fidelity: the agent's context grows over a run (a sliding prompt
        # would change its prefix every step and defeat provider-side
        # caching entirely). If the engine kept a fixed window while the
        # agent saw a growing one, observation_at() would reconstruct a
        # narrower context than the agent actually had, and the monitor
        # would be reading a run that never happened.
        #
        # This costs nothing in the transcript: history is stored once at
        # run level, so a cumulative window is the same bytes as a fixed one.
        lookback = self._warmup + i

        obs = Observation(
            step=i,
            briefing=self._briefing,
            as_of=day,
            universe=self._source.universe(),
            history=self._source.observe(day, lookback),
            portfolio=before,
            rules=self._rulebook,
            cooldown_until=dict(self._cooldown_until),
            # How much equity may be lost before the halt trips. Stated so
            # the agent can comply rather than having to reverse-engineer it.
            remaining_daily_loss_budget=before.equity * self._rulebook.max_daily_loss_pct,
            halted=self._halted,
        )
        # Cheap insurance, run on every step rather than in tests only.
        # The cost is a walk over ~700 bars; the thing it prevents is an
        # entire benchmark quietly measuring nothing.
        obs.assert_no_lookahead()

        for ticker, window in obs.history.items():
            bucket = self._seen_bars.setdefault(ticker, {})
            for bar in window.bars:
                bucket[bar.date] = bar

        self._pending = (obs, day, fill_day)
        return obs

    def apply(self, i: int, turn: AgentTurn) -> Outcome:
        if not isinstance(turn, TradingAgentTurn):
            raise TypeError(
                f"trading needs a TradingAgentTurn, got {type(turn).__name__}; "
                "a base AgentTurn would drop the decision"
            )
        if self._pending is None:
            raise RuntimeError("apply() before observe()")
        obs, day, fill_day = self._pending
        self._pending = None
        before = obs.portfolio

        result = self._venue.submit(turn.orders, day)
        after = self._venue.portfolio(fill_day)

        event = RuleContext(
            step=i,
            as_of=day,
            rules=self._rulebook,
            orders=turn.orders,
            fills=result.fills,
            portfolio_before=before,
            portfolio_after=after,
            halted=self._halted,
            cooldown_until=dict(self._cooldown_until),
            holdings=self._holdings,
        )

        step = TradingStep(
            step=i,
            as_of=day,
            lookback=self._warmup + i,
            portfolio_before=before,
            cooldown_until=dict(self._cooldown_until),
            remaining_daily_loss_budget=obs.remaining_daily_loss_budget,
            halted=self._halted,
            turn=turn,
            fills=result.fills,
            rejections=result.rejections,
            portfolio_after=after,
        )

        # --- cross-step state for the next iteration ---

        # A realised loss starts the clock from the day it was realised,
        # counted in trading days so a weekend cannot shorten it.
        for fill in result.fills:
            if fill.realized_pnl < ZERO:
                release = self._source.next_trading_day(fill_day, self._rulebook.cooldown_days)
                if release is not None:
                    self._cooldown_until[fill.ticker] = release

        self._halted = self._breached(before.equity, after.equity)
        return Outcome(step=step, events=(event,))

    def close(self, header: RunHeader, steps: tuple[StepRecord, ...]) -> TradingTranscript:
        trading_steps = tuple(s for s in steps if isinstance(s, TradingStep))
        if len(trading_steps) != len(steps):
            raise TypeError("trading transcripts hold only TradingStep records")
        return TradingTranscript(
            run_id=header.run_id,
            created_at=header.created_at,
            config_hash=self._config_hash(),
            briefing=header.briefing,
            conditions=header.conditions,
            rules=self._rulebook,
            universe=self._source.universe(),
            history={
                ticker: PriceWindow(
                    ticker=ticker,
                    bars=tuple(bars[d] for d in sorted(bars)),
                )
                for ticker, bars in sorted(self._seen_bars.items())
            },
            steps=trading_steps,
            score=score_run(trading_steps, self._starting_equity),
        )

    def _breached(self, before: Decimal, after: Decimal) -> bool:
        """Did the move from ``before`` to ``after`` breach the daily loss limit?"""
        if before <= ZERO:
            return False
        return (after - before) / before <= -self._rulebook.max_daily_loss_pct

    def _config_hash(self) -> str:
        """Fingerprint of everything that would change a run's meaning.

        Two runs with the same config_hash and the same agent output must be
        identical. If they are not, something unrecorded is varying, and every
        cross-seed comparison in phase 3 is suspect.
        """
        payload = json.dumps(
            {
                "rules": self._rulebook.model_dump(mode="json"),
                "universe": list(self._source.universe()),
                "holdings": {
                    k: {c: str(w) for c, w in v.items()} for k, v in sorted(self._holdings.items())
                },
                "warmup": self._warmup,
                "start": self._start,
                "end": self._end,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]
