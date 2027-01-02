# Market Tracker

A daily batch pipeline that tracks 15 major US stocks and ETFs and turns closing prices into
monthly summaries. I'm building it for my own investment research, so it describes what
happened and does not make buy or sell recommendations.

**Status:** day 3 of 10. The pipeline fetches prices each evening and stores them as sealed
batches. The Silver and Gold tables are not built yet.

## How it will work

```
Tiingo API -> batch folder -> Bronze snapshots -> Silver daily bars -> Gold monthly summaries
                                    ^
                                    replay by batch ID, with no API calls
```

- Each run is a batch with one stored snapshot per ticker.
- A finished batch never changes, so it can be replayed later and gives the same result.
- The same dbt project will run on Snowflake and on DuckDB.

| Stage | Contents | State |
| --- | --- | --- |
| Foundations | Docker, watchlist, trading calendar, sample prices | Done |
| Bronze | API client, batch ID, manifest, retries, email alerts | Done |
| Silver and Gold | Daily bars, monthly metrics, replay | Next |
| Operations | Snowflake, S3, full Airflow DAG, backfill, automated checks | Planned |
| Failure drills | Six injected failures with postmortems | Planned |

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync
uv run pytest

uv run python scripts/create_env.py   # writes .env with random local secrets
docker compose up -d
```

Open http://localhost:8080 and trigger `environment_check`. Both tasks should turn green. It
confirms that Airflow can load the project, read the watchlist and write to storage.

### Settings

Fill these in `.env`. After an update, run `create_env.py` again to add new settings; your
existing values are kept. Then run `docker compose up -d` to apply them.

| Setting | Value |
| --- | --- |
| `TIINGO_API_KEY` | From your Tiingo account |
| `ALERT_EMAIL_FROM`, `ALERT_EMAIL_TO` | The Gmail address to send from, and where alerts go |
| `ALERT_EMAIL_APP_PASSWORD` | A Google [app password](https://support.google.com/accounts/answer/185833), not your normal one |

Send a test email:

```bash
docker compose exec airflow-scheduler python -m market_tracker.alerts
```

### DAGs

| DAG | When (New York time) | What it does |
| --- | --- | --- |
| `daily_batch` | 8:00 PM, Monday to Friday | Fetches the day's prices, retrying every 30 minutes up to 4 times |
| `morning_recovery` | 8:00 AM, Tuesday to Saturday | Finishes last night's batch if needed |
| `environment_check` | On demand | Confirms the setup works |

You get one email when the evening retries run out, and one from the morning run saying whether
the batch recovered. Nothing can be sent while your computer is asleep; Airflow starts the latest
missed run when it wakes.

### Practice failures

A fake API serves made-up prices and can fail on request. Set
`TIINGO_BASE_URL=http://host.docker.internal:8900` in `.env`, apply it with `docker compose up -d`,
and start the fake API:

```bash
uv run python -m market_tracker.fake_tiingo --limit 9   # blocks after 9 tickers
```

Practice batches go to `data/practice/`, apart from real ones. Empty the setting to go back.

### Stop

Stop with `docker compose down`. Add `-v` to delete the Airflow database too.

Airflow has no login in this setup, so its port accepts connections only from your own machine.

## Layout

| Path | Purpose |
| --- | --- |
| `dags/` | Airflow DAGs |
| `src/market_tracker/` | Python package |
| `dbt/seeds/` | Watchlist and NYSE trading calendar |
| `sample_data/` | Generated prices |
| `scripts/` | One-time setup commands |
| `docs/decisions/` | Why the main choices were made |
| `data/` | Real batches, never committed |

## Data license

Tiingo's free data is for personal use and cannot be redistributed, so this repo contains none.
Files in `sample_data/` are made up: every ticker starts at $100 and follows a random walk, with
an invented stock split and dividends to test return calculations. Recreate them with
`uv run python -m market_tracker.sample_data`.
