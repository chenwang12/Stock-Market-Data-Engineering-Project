"""Fetch the day's closing prices each weekday evening and seal them as one batch."""

from datetime import timedelta

import pendulum
from airflow.exceptions import AirflowFailException, AirflowSkipException
from airflow.sdk import Param, dag, task

from market_tracker.alerts import alert_task_failed


@dag(
    schedule="0 20 * * 1-5",
    start_date=pendulum.datetime(2027, 1, 1, tz="America/New_York"),
    catchup=False,
    max_active_runs=1,
    # Missed evening and morning runs can start together, so batch tasks take turns.
    default_args={"on_failure_callback": alert_task_failed, "pool": "bronze"},
    params={"rerun": Param(False, type="boolean", description="Add a batch to a finished day")},
    tags=["bronze"],
)
def daily_batch():
    @task
    def open_batch(dag_run=None, params=None) -> str:
        from market_tracker import batch

        trading_date = batch.latest_trading_date(dag_run.run_after)
        batch_id = batch.open_daily_batch(
            batch.default_storage(), trading_date, rerun=params["rerun"]
        )
        if batch_id is None:
            raise AirflowSkipException(f"{trading_date} already has a sealed batch")
        print(f"Working on batch {batch_id}")
        return batch_id

    # Tiingo's limit resets every hour, so the retries reach across two resets.
    @task(retries=4, retry_delay=timedelta(minutes=30))
    def fetch_snapshots(batch_id: str) -> str:
        from market_tracker import batch
        from market_tracker.tiingo import AccessDenied, TiingoClient

        try:
            added = batch.fetch_snapshots(batch.default_storage(), batch_id, TiingoClient())
        except AccessDenied as error:
            raise AirflowFailException(f"Batch {batch_id}: {error}") from error
        except batch.BatchIncomplete as error:
            if error.can_retry:
                raise
            raise AirflowFailException(str(error)) from error
        print(f"Added {added} snapshots to {batch_id}")
        return batch_id

    @task(retries=2, retry_delay=timedelta(minutes=1))
    def seal_batch(batch_id: str) -> None:
        from market_tracker import batch

        batch.seal_batch(batch.default_storage(), batch_id)
        print(f"Sealed {batch_id}")

    seal_batch(fetch_snapshots(open_batch()))


daily_batch()
