# Market Tracker

A daily batch pipeline that tracks 15 major US stocks and ETFs and turns closing prices into
monthly summaries. I'm building it for my own investment research, so it describes what
happened and does not make buy or sell recommendations.

**Status:** day 1 of 10. The local environment, watchlist and sample data are in place. The
pipeline itself is not built yet.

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
| Bronze | API client, batch ID, manifest | Next |
| Silver and Gold | Daily bars, monthly metrics, replay | Planned |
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
