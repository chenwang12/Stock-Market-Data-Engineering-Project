"""Finish last night's batch if it is missing or incomplete, and email the outcome once."""

import pendulum
from airflow.exceptions import AirflowFailException, AirflowSkipException
from airflow.sdk import dag, task

from market_tracker.alerts import alert_task_failed


@dag(
    schedule="0 8 * * 2-6",
    start_date=pendulum.datetime(2027, 1, 1, tz="America/New_York"),
    catchup=False,
    max_active_runs=1,
    # Missed evening and morning runs can start together, so batch tasks take turns.
    default_args={"on_failure_callback": alert_task_failed, "pool": "bronze"},
    tags=["bronze"],
)
def morning_recovery():
    @task
    def finish_batch(dag_run=None) -> None:
        from market_tracker import batch
        from market_tracker.alerts import send_alert
        from market_tracker.tiingo import AccessDenied, TiingoClient

        storage = batch.default_storage()
        trading_date = batch.latest_trading_date(dag_run.run_after)
        batch_id = batch.open_daily_batch(storage, trading_date)
        if batch_id is None:
            raise AirflowSkipException(f"{trading_date} is complete")
        try:
            added = batch.fetch_snapshots(storage, batch_id, TiingoClient())
        except (AccessDenied, batch.BatchIncomplete) as error:
            raise AirflowFailException(f"Still open this morning. {error}") from error
        batch.seal_batch(storage, batch_id)
        send_alert(
            f"{batch_id} recovered",
            f"Batch {batch_id} is now complete and sealed.\nSnapshots added this morning: {added}",
        )

    finish_batch()


morning_recovery()
