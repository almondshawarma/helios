"""The ledger: rows about what you watched, read, played and bought, in one SQLite file."""
import sqlite3
from contextlib import closing

import settings
from tiers import Record

SCHEMA = """
CREATE TABLE IF NOT EXISTS media (
  id TEXT PRIMARY KEY, date TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL,
  creator TEXT, rating REAL, source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expenses (
  id TEXT PRIMARY KEY, date TEXT NOT NULL, item TEXT NOT NULL,
  amount REAL NOT NULL, category TEXT NOT NULL, source TEXT NOT NULL);
"""


def _rows(sql, values=()):
    with closing(sqlite3.connect(f"file:{settings.LEDGER}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, values)]


def recent_media(kind: str = ""):
    """Films, books, games and music, newest first. `kind` narrows it: film, book, game or music."""
    for row in _rows("SELECT date, kind, title, creator, rating FROM media "
                     "WHERE ? IN ('', kind) ORDER BY date DESC", (kind.strip().lower(),)):
        yield Record(settings.MEDIA_TIER, row)


def spending_by_category(month: str = ""):
    """Money spent in each category. `month` narrows it, like 2026-03."""
    for row in _rows("SELECT category, round(sum(amount), 2) AS total, count(*) AS purchases FROM expenses "
                     "WHERE ? IN ('', substr(date, 1, 7)) GROUP BY category ORDER BY total DESC", (month.strip(),)):
        yield Record(settings.EXPENSES_TIER, row)
