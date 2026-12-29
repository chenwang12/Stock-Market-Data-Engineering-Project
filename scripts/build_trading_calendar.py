"""Write NYSE trading days to the dbt seed. Rerun to extend the range."""

import csv
from pathlib import Path

import exchange_calendars

START, END = "2020-01-01", "2027-12-31"
TARGET = Path(__file__).resolve().parents[1] / "dbt" / "seeds" / "trading_calendar.csv"


def main() -> None:
    sessions = exchange_calendars.get_calendar("XNYS", start=START, end=END).sessions
    with TARGET.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["trading_date"])
        writer.writerows([day.date().isoformat()] for day in sessions)
    print(f"Wrote {len(sessions)} trading days to {TARGET.name}")


if __name__ == "__main__":
    main()
