"""Generate made-up prices in the shape of a Tiingo end-of-day response.

Tiingo data cannot be redistributed, so the public repo ships these files instead. Every
ticker starts at $100 and follows a seeded random walk, so no value is a real price. The
same seed always writes identical files.
"""

import json
import random
from datetime import date
from pathlib import Path

from market_tracker import settings
from market_tracker.reference import load_trading_days, load_watchlist

SEED = 20261229
START, END = date(2026, 1, 1), date(2026, 6, 30)
START_PRICE = 100.0

# Invented events, so that tests cover the cases that break naive return calculations.
SPLITS = {("NVDA", date(2026, 3, 16)): 4.0}
DIVIDENDS = {
    ("MSFT", date(2026, 2, 19)): 0.90,
    ("MSFT", date(2026, 5, 21)): 0.90,
    ("XOM", date(2026, 2, 12)): 1.00,
    ("XOM", date(2026, 5, 14)): 1.00,
    ("SPY", date(2026, 3, 20)): 0.40,
    ("SPY", date(2026, 6, 18)): 0.40,
}


def adjustment_factors(
    closes: list[float], splits: list[float], dividends: list[float]
) -> list[float]:
    """Return the factor that turns each raw close into an adjusted close.

    An event on day i changes every day before it: a 4-for-1 split divides earlier prices
    by 4, and a dividend lowers them by its share of the previous close.
    """
    factors = [1.0] * len(closes)
    for i in range(len(closes) - 1, 0, -1):
        dividend_factor = 1 - dividends[i] / closes[i - 1]
        factors[i - 1] = factors[i] * dividend_factor / splits[i]
    return factors


def generate_bars(ticker: str, days: list[date], seed: int = SEED) -> list[dict]:
    market = random.Random(f"{seed}:market")
    own = random.Random(f"{seed}:{ticker}")

    bars = []
    previous_close = START_PRICE
    for day in days:
        split = SPLITS.get((ticker, day), 1.0)
        dividend = DIVIDENDS.get((ticker, day), 0.0)
        daily_return = market.gauss(0.0004, 0.008) + own.gauss(0.0, 0.012)

        reference = previous_close / split - dividend
        close = round(reference * (1 + daily_return), 2)
        open_ = round(reference * (1 + own.gauss(0, 0.003)), 2)
        high = round(max(open_, close) * (1 + abs(own.gauss(0, 0.004))), 2)
        low = round(min(open_, close) * (1 - abs(own.gauss(0, 0.004))), 2)
        bars.append(
            {
                "date": f"{day.isoformat()}T00:00:00.000Z",
                "close": close,
                "high": high,
                "low": low,
                "open": open_,
                "volume": own.randint(1_000_000, 9_000_000),
                "divCash": dividend,
                "splitFactor": split,
            }
        )
        previous_close = close

    factors = adjustment_factors(
        [bar["close"] for bar in bars],
        [bar["splitFactor"] for bar in bars],
        [bar["divCash"] for bar in bars],
    )
    later_splits = 1.0
    for bar, factor in zip(reversed(bars), reversed(factors), strict=True):
        for field in ("Close", "High", "Low", "Open"):
            bar[f"adj{field}"] = round(bar[field.lower()] * factor, 6)
        bar["adjVolume"] = int(bar["volume"] * later_splits)
        later_splits *= bar["splitFactor"]
    return bars


def write_sample_data(target: Path) -> int:
    days = load_trading_days(START, END)
    target.mkdir(parents=True, exist_ok=True)
    securities = load_watchlist()
    for security in securities:
        bars = generate_bars(security.ticker, days)
        body = ",\n".join(json.dumps(bar) for bar in bars)
        (target / f"{security.ticker}.json").write_text(f"[\n{body}\n]\n")
    return len(securities)


def main() -> None:
    target = settings.home() / "sample_data" / "prices"
    print(f"Wrote generated prices for {write_sample_data(target)} tickers to {target}")


if __name__ == "__main__":
    main()
