"""Creates the campus tables in a separate test database and fills them with made-up students.

    CAMPUS_DATABASE_URL=postgresql://... python load_sample_campus.py

Safe to run again: it replaces the made-up records. It refuses to touch the app's main database
or a database that holds a college's own records.
"""
import os
from datetime import date

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url

from app.campus import sample
from app.campus.store import fill, normal_url
from app.campus.tables import SCHEMA, load_run, metadata


def same_database(a: str, b: str) -> bool:
    a, b = make_url(a), make_url(b)
    # Neon's pooled and direct addresses reach the same database
    host = lambda u: (u.host or "").replace("-pooler.", ".")  # noqa: E731
    return (host(a), a.port or 5432, a.database) == (host(b), b.port or 5432, b.database)


def load(url: str, main_url: str = "") -> dict:
    if not url:
        raise SystemExit("Set CAMPUS_DATABASE_URL to the test database first.")
    if main_url and same_database(url, main_url):
        raise SystemExit("CAMPUS_DATABASE_URL is the app's main database. Use a separate one.")
    rows = sample.build(date.today())
    # One transaction: a load that fails part way leaves the database as it was
    with create_engine(url).begin() as conn:
        if inspect(conn).has_table("load_run", schema=SCHEMA):
            if conn.execute(select(load_run.c.kind)).scalar() != "sample":
                raise SystemExit("This database is not marked as made-up records, so nothing was changed.")
            metadata.drop_all(conn)
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        metadata.create_all(conn)
        fill(conn, rows)
    return {name: len(items) for name, items in rows.items()}


if __name__ == "__main__":
    load_dotenv()
    counts = load(normal_url(os.getenv("CAMPUS_DATABASE_URL")), normal_url(os.getenv("DATABASE_URL")))
    for name, count in counts.items():
        print(f"{name:20} {count:>7,}")
