"""Bring in your own rows, from CSV files in data/import.

    media.csv     date, kind, title, creator, rating
    expenses.csv  date, item, amount, category
    health.csv    date, then any columns of numbers, such as steps or sleep_hours

Dates look like 2026-03-14. Running it again on the same file adds nothing twice.
"""
import csv
import hashlib
import re
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import ledger
import seed
import settings

FOLDER = Path("/import")
MEDIA = ("date", "kind", "title", "creator", "rating")
EXPENSES = ("date", "item", "amount", "category")


def rows(file):
    with file.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if isinstance(v, str)}
            datetime.strptime(row.get("date", ""), "%Y-%m-%d")        # stop on a date it can't read
            yield row


def load_ledger(db, table, columns, file):
    seen, added = Counter(), 0
    for row in rows(file):
        values = [row.get(c) or None for c in columns]
        seen[tuple(values)] += 1                      # the same coffee twice in a day is two coffees
        key = hashlib.sha1(repr((table, values, seen[tuple(values)])).encode()).hexdigest()
        marks = ",".join("?" * (len(columns) + 2))
        added += db.execute(f"INSERT OR IGNORE INTO {table} (id, {', '.join(columns)}, source) VALUES ({marks})",
                            [key, *values, "import"]).rowcount
    return added


def load_health(file):
    lines = []
    for row in rows(file):
        noon = int(datetime.strptime(row.pop("date"), "%Y-%m-%d").replace(hour=12, tzinfo=timezone.utc).timestamp())
        fields = [f"{k}={float(v)}" for k, v in row.items() if v and re.fullmatch(r"[a-z][a-z0-9_]*", k)]
        if fields:
            lines.append(f"daily,source=import {','.join(fields)} {noon}")
    if lines:
        seed.influx("/api/v2/write?org=helios&bucket=health&precision=s", "\n".join(lines))
    return len(lines)


def main():
    found = False
    for name, columns in (("media", MEDIA), ("expenses", EXPENSES), ("health", None)):
        file = FOLDER / f"{name}.csv"
        if not file.exists():
            continue
        found = True
        try:
            if columns is None:
                count = load_health(file)
            else:
                with closing(sqlite3.connect(settings.LEDGER)) as db, db:
                    db.executescript(ledger.SCHEMA)
                    count = load_ledger(db, name, columns, file)
        except (ValueError, sqlite3.Error) as error:
            sys.exit(f"{name}.csv: {error}. Nothing from this file was added.")
        print(f"{name}.csv: {count} {'days' if columns is None else 'new rows'}")
    if not found:
        print("Put media.csv, expenses.csv or health.csv in data/import first.\n" + __doc__)


if __name__ == "__main__":
    main()
