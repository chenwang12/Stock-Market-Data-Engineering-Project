"""Batches: one folder holding one snapshot per ticker.

request.json   written first: what this batch was asked to fetch
AAPL.json ...  one raw API response per ticker
manifest.json  written last, once every snapshot is in place; this seals the batch

A folder without a manifest is an open batch, however the previous run ended.
"""

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from market_tracker import settings
from market_tracker.reference import load_trading_days, load_watchlist
from market_tracker.storage import LocalStorage
from market_tracker.tiingo import AccessDenied, RequestsBlocked, TiingoClient, TiingoError

NEW_YORK = ZoneInfo("America/New_York")
PRICES_EXPECTED_BY = time(18, 0)
WINDOW_TRADING_DAYS = 10
BATCH_ID = re.compile(r"(?P<day>\d{4}-\d{2}-\d{2})-(?P<type>daily|reload|backfill)-(?P<seq>\d{2,})")


class BatchIncomplete(Exception):
    """Some snapshots are missing. The batch stays open so that a retry can finish it."""

    def __init__(self, batch_id: str, problems: dict[str, str], can_retry: bool = True):
        self.batch_id = batch_id
        self.problems = problems
        self.can_retry = can_retry
        details = "\n".join(f"  {ticker}: {problem}" for ticker, problem in problems.items())
        super().__init__(f"Batch {batch_id}, missing tickers: {len(problems)}\n{details}")


@dataclass(frozen=True)
class BatchRequest:
    batch_id: str
    batch_type: str
    trading_date: str
    window_start: str
    window_end: str
    tickers_expected: list[str]
    started_at: str
    git_commit: str


def default_storage() -> LocalStorage:
    return LocalStorage(settings.data_dir())


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def latest_trading_date(now: datetime) -> date:
    """Return the most recent trading day whose closing prices should be published."""
    local = now.astimezone(NEW_YORK)
    last = local.date() if local.time() >= PRICES_EXPECTED_BY else local.date() - timedelta(days=1)
    return load_trading_days(last - timedelta(days=14), last)[-1]


def _key(batch_id: str, name: str) -> str:
    if not BATCH_ID.fullmatch(batch_id):
        raise ValueError(f"Invalid batch ID: {batch_id!r}")
    return f"bronze/batch_id={batch_id}/{name}"


def _json_bytes(content: dict) -> bytes:
    return (json.dumps(content, indent=2) + "\n").encode()


def is_sealed(storage: LocalStorage, batch_id: str) -> bool:
    return storage.exists(_key(batch_id, "manifest.json"))


def find_batches(storage: LocalStorage, trading_date: date, batch_type: str) -> list[str]:
    """Return batch IDs for one date and type, oldest first."""
    found = []
    for folder in storage.folders("bronze"):
        match = BATCH_ID.fullmatch(folder.removeprefix("batch_id="))
        if match and match["day"] == trading_date.isoformat() and match["type"] == batch_type:
            found.append((int(match["seq"]), match[0]))
    return [batch_id for _, batch_id in sorted(found)]


def open_daily_batch(storage: LocalStorage, trading_date: date, rerun: bool = False) -> str | None:
    """Return the batch to work on: an open one if it exists, otherwise a new one.

    Returns None when the day already has a sealed batch, unless `rerun` asks for another.
    """
    existing = find_batches(storage, trading_date, "daily")
    if existing and not is_sealed(storage, existing[-1]):
        batch_id = existing[-1]
        # A crash can leave a folder without its request, in which case it is written again.
        if storage.exists(_key(batch_id, "request.json")):
            return batch_id
    elif existing and not rerun:
        return None
    else:
        batch_id = f"{trading_date}-daily-{len(existing) + 1:02d}"

    window = load_trading_days(trading_date - timedelta(days=30), trading_date)
    if not window or window[-1] != trading_date:
        raise ValueError(f"{trading_date} is not a trading day")
    request = BatchRequest(
        batch_id=batch_id,
        batch_type="daily",
        trading_date=trading_date.isoformat(),
        window_start=window[-WINDOW_TRADING_DAYS].isoformat(),
        window_end=trading_date.isoformat(),
        tickers_expected=[security.ticker for security in load_watchlist()],
        started_at=utc_now(),
        git_commit=settings.git_commit(),
    )
    storage.write_once(_key(batch_id, "request.json"), _json_bytes(asdict(request)))
    return batch_id


def read_request(storage: LocalStorage, batch_id: str) -> BatchRequest:
    return BatchRequest(**json.loads(storage.read(_key(batch_id, "request.json"))))


def missing_tickers(storage: LocalStorage, request: BatchRequest) -> list[str]:
    return [
        ticker
        for ticker in request.tickers_expected
        if not storage.exists(_key(request.batch_id, f"{ticker}.json"))
    ]


def fetch_snapshots(storage: LocalStorage, batch_id: str, client: TiingoClient) -> int:
    """Fetch the tickers this batch still needs and return how many were added."""
    request = read_request(storage, batch_id)
    missing = missing_tickers(storage, request)
    start = date.fromisoformat(request.window_start)
    end = date.fromisoformat(request.window_end)

    problems: dict[str, str] = {}
    blocked: RequestsBlocked | None = None
    for ticker in missing:
        if blocked:
            problems[ticker] = f"not tried: {blocked}"
            continue
        try:
            content = client.fetch_prices(ticker, start, end)
        except RequestsBlocked as error:
            blocked = error
            problems[ticker] = str(error)
        except TiingoError as error:
            problems[ticker] = str(error)
        else:
            storage.write_once(_key(batch_id, f"{ticker}.json"), content)

    if problems:
        raise BatchIncomplete(batch_id, problems, can_retry=not isinstance(blocked, AccessDenied))
    return len(missing)


def seal_batch(storage: LocalStorage, batch_id: str) -> None:
    """Write the manifest. Does nothing if the batch is already sealed."""
    if is_sealed(storage, batch_id):
        return
    request = read_request(storage, batch_id)
    missing = missing_tickers(storage, request)
    if missing:
        raise BatchIncomplete(batch_id, dict.fromkeys(missing, "no snapshot stored"))

    files = {}
    for ticker in request.tickers_expected:
        content = storage.read(_key(batch_id, f"{ticker}.json"))
        files[ticker] = {
            "name": f"{ticker}.json",
            "row_count": len(json.loads(content)),
            "sha256": hashlib.sha256(content).hexdigest(),
        }
    manifest = {**asdict(request), "files": files, "sealed_at": utc_now()}
    storage.write_once(_key(batch_id, "manifest.json"), _json_bytes(manifest))


def damaged_files(storage: LocalStorage, batch_id: str) -> list[str]:
    """Return tickers whose stored snapshot no longer matches the manifest."""
    manifest = json.loads(storage.read(_key(batch_id, "manifest.json")))
    damaged = []
    for ticker, file in manifest["files"].items():
        key = _key(batch_id, file["name"])
        if (
            not storage.exists(key)
            or hashlib.sha256(storage.read(key)).hexdigest() != file["sha256"]
        ):
            damaged.append(ticker)
    return damaged
