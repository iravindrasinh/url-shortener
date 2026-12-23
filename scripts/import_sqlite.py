"""Copy Day 1 links from a read-only SQLite backup to empty PostgreSQL."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy import insert, select, text

import database
from models import URL


def read_links(source: Path):
    uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id, original_url, short_code FROM urls ORDER BY id")
        return [dict(row) for row in rows]


def import_links(source: Path, engine) -> int:
    rows = read_links(source)
    with engine.begin() as conn:
        # Keep writers out between the empty-table check and identity reset.
        conn.execute(text("LOCK TABLE urls IN ACCESS EXCLUSIVE MODE"))
        if conn.scalar(select(URL.id).limit(1)) is not None:
            raise ValueError("Target already contains links. Import cancelled.")
        if not rows:
            return 0
        conn.execute(insert(URL), rows)
        saved = conn.execute(
            select(URL.id, URL.original_url, URL.short_code).order_by(URL.id)
        ).mappings().all()
        if saved != rows:
            raise ValueError("The imported links did not match the source. Rolling back.")

        # Explicit IDs do not advance PostgreSQL's identity counter.
        next_id = int(rows[-1]["id"]) + 1
        conn.execute(text(f"ALTER TABLE urls ALTER COLUMN id RESTART WITH {next_id}"))
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to the SQLite backup")
    args = parser.parse_args()
    try:
        count = import_links(args.source, database.engine)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.error(str(error))
    print(f"Imported and verified {count} link(s).")
