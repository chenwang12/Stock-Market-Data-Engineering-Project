import json
from datetime import UTC, date, datetime

import pytest

from market_tracker import batch
from market_tracker.tiingo import AccessDenied, TiingoClient

DAY = date(2026, 12, 29)
FIRST = "2026-12-29-daily-01"


def stored(storage, name, batch_id=FIRST):
    return storage.root / "bronze" / f"batch_id={batch_id}" / name


def complete_batch(storage, client):
    batch_id = batch.open_daily_batch(storage, DAY)
    batch.fetch_snapshots(storage, batch_id, client)
    batch.seal_batch(storage, batch_id)
    return batch_id


def test_complete_batch(storage, client, api):
    assert complete_batch(storage, client) == FIRST
    manifest = json.loads(stored(storage, "manifest.json").read_text())
    assert len(api.requested) == len(manifest["files"]) == 15
    assert (manifest["window_start"], manifest["window_end"]) == ("2026-12-15", "2026-12-29")
    assert all(file["row_count"] == 10 for file in manifest["files"].values())
    assert batch.damaged_files(storage, FIRST) == []


def test_rate_limit_resumes_with_only_the_missing_tickers(storage, client, api):
    api.limit = 9
    batch_id = batch.open_daily_batch(storage, DAY)
    with pytest.raises(batch.BatchIncomplete) as failure:
        batch.fetch_snapshots(storage, batch_id, client)
    assert len(failure.value.problems) == 6
    assert len(api.requested) == 10  # stops at the first refusal
    with pytest.raises(batch.BatchIncomplete):
        batch.seal_batch(storage, batch_id)
    assert not batch.is_sealed(storage, batch_id)

    api.limit = None
    api.requested.clear()
    assert batch.open_daily_batch(storage, DAY) == batch_id
    assert batch.fetch_snapshots(storage, batch_id, client) == 6
    assert sorted(api.requested) == sorted(failure.value.problems)
    batch.seal_batch(storage, batch_id)
    assert batch.is_sealed(storage, batch_id)


def test_one_broken_ticker_does_not_stop_the_others(storage, client, api):
    api.broken = {"MSFT"}
    batch_id = batch.open_daily_batch(storage, DAY)
    with pytest.raises(batch.BatchIncomplete) as failure:
        batch.fetch_snapshots(storage, batch_id, client)
    assert failure.value.problems == {"MSFT": "HTTP 500"}
    assert api.requested.count("MSFT") == 3


def test_unpublished_prices_keep_the_batch_open(storage, client, api):
    api.unpublished = True
    batch_id = batch.open_daily_batch(storage, DAY)
    with pytest.raises(batch.BatchIncomplete, match="no price for 2026-12-29 yet"):
        batch.fetch_snapshots(storage, batch_id, client)


def test_sealed_day_is_left_alone_unless_a_rerun_is_requested(storage, client):
    complete_batch(storage, client)
    before = stored(storage, "manifest.json").read_bytes()
    batch.seal_batch(storage, FIRST)
    assert stored(storage, "manifest.json").read_bytes() == before
    assert batch.open_daily_batch(storage, DAY) is None
    assert batch.open_daily_batch(storage, DAY, rerun=True) == "2026-12-29-daily-02"


def test_open_batch_keeps_its_original_tickers(storage, monkeypatch):
    batch_id = batch.open_daily_batch(storage, DAY)
    monkeypatch.setattr(batch, "load_watchlist", lambda: [])
    assert batch.open_daily_batch(storage, DAY) == batch_id
    assert len(batch.read_request(storage, batch_id).tickers_expected) == 15


def test_damage_is_detected(storage, client):
    complete_batch(storage, client)
    stored(storage, "AAPL.json").write_text("[]")
    stored(storage, "SPY.json").unlink()
    assert sorted(batch.damaged_files(storage, FIRST)) == ["AAPL", "SPY"]


def test_snapshots_cannot_be_overwritten(storage):
    storage.write_once("a/b.json", b"1")
    with pytest.raises(FileExistsError):
        storage.write_once("a/b.json", b"2")
    assert storage.read("a/b.json") == b"1"


def test_non_trading_day_is_refused(storage):
    with pytest.raises(ValueError, match="not a trading day"):
        batch.open_daily_batch(storage, date(2026, 12, 25))


@pytest.mark.parametrize("batch_id", ["../../etc", "2026-12-29-daily-1", "2026-12-29-other-01"])
def test_bad_batch_ids_are_refused(storage, batch_id):
    with pytest.raises(ValueError, match="Invalid batch ID"):
        batch.is_sealed(storage, batch_id)


@pytest.mark.parametrize(
    ("utc", "expected"),
    [
        (datetime(2026, 12, 30, 1, 0, tzinfo=UTC), date(2026, 12, 29)),  # Tue 8 PM New York
        (datetime(2026, 12, 29, 17, 0, tzinfo=UTC), date(2026, 12, 28)),  # Tue noon
        (datetime(2026, 12, 26, 1, 0, tzinfo=UTC), date(2026, 12, 24)),  # Christmas evening
        (datetime(2027, 1, 2, 13, 0, tzinfo=UTC), date(2026, 12, 31)),  # Sat after New Year
    ],
)
def test_latest_trading_date(utc, expected):
    assert batch.latest_trading_date(utc) == expected


def test_key_is_never_stored_or_shown(storage, client, api):
    complete_batch(storage, client)
    files = [path for path in storage.root.rglob("*") if path.is_file()]
    assert all(b"test-key" not in path.read_bytes() for path in files)
    api.limit = 0
    with pytest.raises(Exception) as failure:
        client.fetch_prices("AAPL", DAY, DAY)
    assert "test-key" not in str(failure.value)


def test_missing_key_is_reported(monkeypatch):
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    with pytest.raises(AccessDenied, match="not set"):
        TiingoClient()


def test_practice_runs_use_a_separate_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("MARKET_TRACKER_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("TIINGO_BASE_URL", "http://localhost:8900")
    assert batch.default_storage().root == tmp_path / "practice"
    monkeypatch.setenv("TIINGO_BASE_URL", "")
    assert batch.default_storage().root == tmp_path
