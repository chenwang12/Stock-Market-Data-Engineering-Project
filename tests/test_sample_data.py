import json

import pytest

from market_tracker import settings
from market_tracker.reference import load_trading_days, load_watchlist
from market_tracker.sample_data import (
    END,
    START,
    adjustment_factors,
    generate_bars,
    write_sample_data,
)


def test_split_does_not_look_like_a_loss():
    # The PRD example: $200, a 4-for-1 split, then $51.
    factors = adjustment_factors([200, 51], [1, 4], [0, 0])
    assert 51 / 200 - 1 == pytest.approx(-0.745)
    assert (51 * factors[1]) / (200 * factors[0]) - 1 == pytest.approx(0.02)


def test_dividend_does_not_look_like_a_loss():
    factors = adjustment_factors([100, 99], [1, 1], [0, 1])
    assert (99 * factors[1]) / (100 * factors[0]) - 1 == pytest.approx(0)


def test_events_compound_across_earlier_days():
    factors = adjustment_factors([100, 200, 50], [1, 1, 4], [0, 2, 0])
    assert factors == pytest.approx([0.98 / 4, 1 / 4, 1])


def test_generated_split_day():
    bars = generate_bars("NVDA", load_trading_days(START, END))
    split = next(i for i, bar in enumerate(bars) if bar["splitFactor"] != 1)
    before, after = bars[split - 1], bars[split]
    assert after["close"] / before["close"] < 0.3
    assert abs(after["adjClose"] / before["adjClose"] - 1) < 0.1
    assert before["adjVolume"] == before["volume"] * 4
    assert after["adjVolume"] == after["volume"]


def test_every_bar_is_well_formed():
    days = load_trading_days(START, END)
    for security in load_watchlist():
        bars = generate_bars(security.ticker, days)
        assert [bar["date"][:10] for bar in bars] == [day.isoformat() for day in days]
        for bar in bars:
            assert 0 < bar["low"] <= min(bar["open"], bar["close"])
            assert bar["high"] >= max(bar["open"], bar["close"])


def test_committed_files_match_the_generator(tmp_path):
    """Also proves that no real Tiingo data was copied into the public samples."""
    write_sample_data(tmp_path)
    committed = settings.home() / "sample_data" / "prices"
    generated = {path.name: path.read_text() for path in tmp_path.glob("*.json")}
    assert generated == {path.name: path.read_text() for path in committed.glob("*.json")}
    assert all(json.loads(text) for text in generated.values())
