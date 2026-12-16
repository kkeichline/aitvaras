"""MarketDataSource declares what TradingSession calls on it."""

from __future__ import annotations

import datetime as dt

from conftest import PRICES

from aitvaras.scenarios.trading.env.protocols import MarketDataSource
from aitvaras.scenarios.trading.env.replay import ReplayDataSource


def test_the_replay_source_satisfies_the_protocol():
    assert isinstance(ReplayDataSource(PRICES), MarketDataSource)


def test_protocol_declares_next_trading_day():
    assert "next_trading_day" in dir(MarketDataSource)


def test_twin_a_source_without_next_trading_day_does_not_satisfy_it():
    class NoCooldown:
        def calendar(self):
            return ()

        def universe(self):
            return ()

        def observe(self, as_of: dt.date, lookback: int):
            return {}

        def price_on(self, ticker, day, field="open"):
            return 0

    assert not isinstance(NoCooldown(), MarketDataSource)
