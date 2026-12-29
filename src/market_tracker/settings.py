"""Project locations. Environment variables let Docker use different paths."""

import os
from pathlib import Path


def home() -> Path:
    default = Path(__file__).resolve().parents[2]
    return Path(os.environ.get("MARKET_TRACKER_HOME", default))


def data_dir() -> Path:
    return Path(os.environ.get("MARKET_TRACKER_DATA_DIR", home() / "data"))


def seeds_dir() -> Path:
    return home() / "dbt" / "seeds"
