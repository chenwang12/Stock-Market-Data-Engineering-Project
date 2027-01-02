"""Load the watchlist and trading calendar, the two hand-maintained inputs."""

import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from market_tracker import settings

TICKER_PATTERN = re.compile(r"[A-Z][A-Z0-9-]{0,9}")


@dataclass(frozen=True)
class Security:
    ticker: str
    name: str
    category: str
    is_benchmark: bool


def load_watchlist(path: Path | None = None) -> list[Security]:
    """Read the watchlist, rejecting mistakes before they reach the API or a file path."""
    path = path or settings.seeds_dir() / "watchlist.csv"
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))

    securities = []
    for row in rows:
        if not TICKER_PATTERN.fullmatch(row["ticker"]):
            raise ValueError(f"Invalid ticker in watchlist: {row['ticker']!r}")
        if row["is_benchmark"] not in ("true", "false"):
            raise ValueError(f"is_benchmark must be true or false for {row['ticker']}")
        securities.append(
            Security(row["ticker"], row["name"], row["category"], row["is_benchmark"] == "true")
        )

    tickers = [security.ticker for security in securities]
    duplicates = sorted({ticker for ticker in tickers if tickers.count(ticker) > 1})
    if duplicates:
        raise ValueError(f"Duplicate tickers in watchlist: {', '.join(duplicates)}")
    benchmarks = [security.ticker for security in securities if security.is_benchmark]
    if len(benchmarks) != 1:
        raise ValueError(f"Watchlist needs exactly one benchmark, found {len(benchmarks)}")
    return securities


def load_trading_days(start: date, end: date, path: Path | None = None) -> list[date]:
    """Return trading days from start to end, inclusive."""
    path = path or settings.seeds_dir() / "trading_calendar.csv"
    with path.open(newline="") as file:
        days = [date.fromisoformat(row["trading_date"]) for row in csv.DictReader(file)]
    if start.year < days[0].year or end.year > days[-1].year:
        raise ValueError(f"Trading calendar only covers {days[0]} to {days[-1]}")
    return [day for day in days if start <= day <= end]
