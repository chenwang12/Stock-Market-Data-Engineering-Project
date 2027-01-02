from datetime import date

import pytest

from market_tracker.reference import load_trading_days, load_watchlist

HEADER = "ticker,name,category,is_benchmark\n"


def write(tmp_path, rows):
    path = tmp_path / "watchlist.csv"
    path.write_text(HEADER + rows)
    return path


def test_project_watchlist_is_valid():
    watchlist = load_watchlist()
    assert len(watchlist) == 15
    assert [s.ticker for s in watchlist if s.is_benchmark] == ["SPY"]


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ("SPY,a,b,true\nSPY,a,b,false\n", "Duplicate tickers"),
        ("AAPL,a,b,false\n", "exactly one benchmark"),
        ("../x,a,b,true\n", "Invalid ticker"),
        ("SPY,a,b,yes\n", "must be true or false"),
    ],
)
def test_bad_watchlists_are_rejected(tmp_path, rows, message):
    with pytest.raises(ValueError, match=message):
        load_watchlist(write(tmp_path, rows))


def test_calendar_skips_weekends_and_holidays():
    # Friday 3 July 2026 is the observed Independence Day holiday.
    days = load_trading_days(date(2026, 7, 1), date(2026, 7, 6))
    assert days == [date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 6)]


def test_calendar_refuses_dates_it_does_not_cover():
    with pytest.raises(ValueError, match="only covers"):
        load_trading_days(date(2035, 1, 1), date(2035, 1, 31))
