"""Opens the campus records: a college's own database when one is set, otherwise made-up records in memory."""
import os
from datetime import date
from functools import lru_cache
from typing import Dict, List

from sqlalchemy import create_engine, insert, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import StaticPool

from app.campus import sample
from app.campus.tables import SCHEMA, load_run, metadata


def normal_url(url: str) -> str:
    url = (url or "").strip()
    return url.replace("postgres://", "postgresql://", 1) if url.startswith("postgres://") else url


def fill(conn: Connection, rows: Dict[str, List[dict]]) -> None:
    for table in metadata.sorted_tables:
        if rows[table.name]:
            conn.execute(insert(table), rows[table.name])


@lru_cache(maxsize=1)
def _sample_engine(day: date) -> Engine:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {SCHEMA: None}},
    )
    with engine.begin() as conn:
        metadata.create_all(conn)
        fill(conn, sample.build(day))
    return engine


@lru_cache(maxsize=1)
def _campus_engine(url: str) -> Engine:
    return create_engine(url, pool_size=5, max_overflow=5, pool_pre_ping=True)


def campus_engine() -> Engine:
    """A database that is set but can't be read raises: made-up records never stand in for a failed load."""
    url = normal_url(os.getenv("CAMPUS_DATABASE_URL"))
    return _campus_engine(url) if url else _sample_engine(date.today())


def holds_college_records() -> bool:
    if not normal_url(os.getenv("CAMPUS_DATABASE_URL")):
        return False
    with campus_engine().connect() as conn:
        return conn.execute(select(load_run.c.kind)).scalar() == "college"
