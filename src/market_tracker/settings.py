"""Project locations. Environment variables let Docker use different paths."""

import os
from pathlib import Path


def home() -> Path:
    default = Path(__file__).resolve().parents[2]
    return Path(os.environ.get("MARKET_TRACKER_HOME", default))


def data_dir() -> Path:
    """Return where batches live. Any API other than the real one gets its own folder."""
    root = Path(os.environ.get("MARKET_TRACKER_DATA_DIR", home() / "data"))
    return root / "practice" if os.environ.get("TIINGO_BASE_URL") else root


def seeds_dir() -> Path:
    return home() / "dbt" / "seeds"


def git_commit() -> str:
    """Return the checked-out commit, read from files because the containers have no git."""
    git_dir = home() / ".git"
    try:
        head = (git_dir / "HEAD").read_text().strip()
        if not head.startswith("ref: "):
            return head[:7]
        ref = head.removeprefix("ref: ")
        loose = git_dir / ref
        if loose.exists():
            return loose.read_text().strip()[:7]
        for line in (git_dir / "packed-refs").read_text().splitlines():
            if line.endswith(f" {ref}"):
                return line[:7]
    except OSError:
        pass
    return "unknown"
