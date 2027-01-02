"""Confirm that Airflow can import the project, read its inputs and write to storage."""

from datetime import UTC, date, datetime

from airflow.sdk import dag, task


@dag(schedule=None, start_date=datetime(2026, 1, 1, tzinfo=UTC), catchup=False, tags=["setup"])
def environment_check():
    @task
    def check_reference_data() -> int:
        from market_tracker.reference import load_trading_days, load_watchlist

        if not load_trading_days(date(2026, 1, 1), date(2026, 1, 31)):
            raise ValueError("The trading calendar has no days for January 2026")
        return len(load_watchlist())

    @task
    def check_storage(ticker_count: int) -> None:
        from market_tracker import settings

        settings.data_dir().mkdir(parents=True, exist_ok=True)
        probe = settings.data_dir() / ".write_check"
        probe.write_text(str(ticker_count))
        try:
            if probe.read_text() != str(ticker_count):
                raise OSError("Storage returned different content from what was written")
        finally:
            probe.unlink()
        print(f"Ready: {ticker_count} tickers, storage at {settings.data_dir()}")

    check_storage(check_reference_data())


environment_check()
