"""Get a new install ready: the ledger, the document tags, and some made-up sample data.

    python seed.py          runs at every start, and does nothing the second time
    python seed.py --clear  removes the sample data
"""
import os
import random
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import documents
import ledger
import settings

NOTES = Path(settings.NOTES)
MARK = Path(settings.LEDGER).with_name(".samples-added")
SHIPPED = Path("/seed/notes")

MEDIA = [("film", "The Lighthouse Keeper's Radio", "M. Okafor", 4.5), ("film", "Slow Orbit", "J. Lindqvist", 3.5),
         ("book", "A Field Guide to Clouds", "P. Adeyemi", 5), ("book", "The Patient Machine", "R. Castellanos", 4),
         ("game", "Tidepool", "Small Harbor", 4), ("music", "Night Bus Home", "The Understudies", None)]
EXPENSES = [("groceries", 41.20), ("groceries", 36.75), ("books", 18.00), ("velodrome tickets", 24.00),
            ("groceries", 52.10), ("coffee", 4.50), ("books", 31.25), ("coffee", 4.50)]


def days_ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


def influx(path, body, kind="text/plain"):
    request = urllib.request.Request(
        f"{settings.INFLUX_URL}{path}", data=body.encode(),
        headers={"Authorization": f"Token {settings.INFLUX_TOKEN}", "Content-Type": kind})
    urllib.request.urlopen(request, timeout=30).close()


def make_ledger():
    with closing(sqlite3.connect(settings.LEDGER)) as db:
        db.executescript(ledger.SCHEMA)


def sample_notes():
    shutil.copytree(SHIPPED, NOTES, dirs_exist_ok=True)


def sample_ledger():
    with closing(sqlite3.connect(settings.LEDGER)) as db, db:
        for i, (kind, title, creator, rating) in enumerate(MEDIA):
            db.execute("INSERT OR REPLACE INTO media VALUES (?,?,?,?,?,?,'sample')",
                       (f"sample-{i}", days_ago(4 * i + 1), kind, title, creator, rating))
        for i, (category, amount) in enumerate(EXPENSES):
            db.execute("INSERT OR REPLACE INTO expenses VALUES (?,?,?,?,?,'sample')",
                       (f"sample-{i}", days_ago(3 * i + 1), f"Made-up {category}", amount, category))


def sample_health():
    dice = random.Random(7)
    lines = []
    for n in range(1, 31):
        noon = int(time.time()) // 86400 * 86400 - n * 86400 + 43200
        lines.append(f"daily,source=sample steps={dice.randint(4000, 13000)},"
                     f"sleep_hours={dice.uniform(5.8, 8.6):.1f},resting_hr={dice.randint(56, 66)} {noon}")
    influx("/api/v2/write?org=helios&bucket=health&precision=s", "\n".join(lines))


def make_tags():
    """The tags that set a document's tier. Returns name -> id."""
    have = {t["name"]: t["id"] for t in documents._pages("/api/tags/?page_size=100")}
    for name in ("ai-open", "ai-local", "ai-none", "sample"):
        if name not in have:
            # matching_algorithm 0: Paperless must never guess these by itself
            body = urllib.parse.urlencode({"name": name, "matching_algorithm": 0}).encode()
            have[name] = documents._call("/api/tags/", body, documents.login())["id"]
    return have


def sample_documents(tags):
    for file in sorted(Path("/seed/documents").glob("*.txt")):
        text = file.read_text(encoding="utf-8")
        edge = uuid.uuid4().hex
        fields = [("title", text.splitlines()[0]), ("tags", tags[f"ai-{file.stem}"]), ("tags", tags["sample"])]
        body = "".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields)
        body += (f'--{edge}\r\nContent-Disposition: form-data; name="document"; filename="{file.name}"\r\n'
                 f"Content-Type: text/plain\r\n\r\n{text}\r\n--{edge}--\r\n")
        documents._call("/api/documents/post_document/", body.encode(),
                        {**documents.login(), "Content-Type": f"multipart/form-data; boundary={edge}"})
    for _ in range(60):                               # Paperless reads them in the background
        if sum(1 for _ in documents._pages(f"/api/documents/?tags__id={tags['sample']}")) >= 3:
            return
        time.sleep(3)
    print("Paperless is still reading the sample documents. They'll show up soon.")


def clear():
    for file in (f for f in SHIPPED.rglob("*.md")):
        (NOTES / file.relative_to(SHIPPED)).unlink(missing_ok=True)
    for folder in ("Sample notes/People", "Sample notes"):
        try:
            (NOTES / folder).rmdir()                  # only goes if it's empty, so your own notes stay
        except OSError:
            pass
    with closing(sqlite3.connect(settings.LEDGER)) as db, db:
        db.execute("DELETE FROM media WHERE source = 'sample'")
        db.execute("DELETE FROM expenses WHERE source = 'sample'")
    influx("/api/v2/delete?org=helios&bucket=health",
           '{"start":"2000-01-01T00:00:00Z","stop":"2100-01-01T00:00:00Z","predicate":"source=\\"sample\\""}',
           "application/json")
    tag = make_tags()["sample"]
    for d in list(documents._pages(f"/api/documents/?tags__id={tag}")):
        request = urllib.request.Request(f"{settings.PAPERLESS_URL}/api/documents/{d['id']}/", method="DELETE",
                                         headers=documents.login())
        urllib.request.urlopen(request, timeout=30).close()
    print("The sample data is gone.")


def main():
    if "--clear" in sys.argv:
        return clear()
    make_ledger()
    tags = make_tags()
    if MARK.exists():
        return
    if (os.environ.get("HELIOS_SAMPLE_DATA") or "yes").lower() not in ("no", "false", "0"):
        sample_notes()
        sample_ledger()
        sample_health()
        sample_documents(tags)
    MARK.touch()


if __name__ == "__main__":
    main()
