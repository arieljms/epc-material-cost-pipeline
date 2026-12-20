"""Parallel tasks creating the raw schema on a fresh database must not collide.

Reproduces the Airflow case (three extract tasks start at once). Needs a
Postgres where it may drop the raw schema, so it is opt-in: RUN_DB_TESTS=1.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from ingestion import db

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="set RUN_DB_TESTS=1")


def _create():
    with db.connect() as conn:
        db.ensure_schema(conn)


@pytest.mark.skipif(os.getenv("ALLOW_DROP_RAW") != "1", reason="drops raw schema; set ALLOW_DROP_RAW=1")
def test_parallel_ensure_schema_on_empty_db():
    with db.connect() as conn:
        conn.execute("drop schema if exists raw cascade")
        conn.commit()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for f in [pool.submit(_create) for _ in range(6)]:
            f.result()  # raises if any worker hit UniqueViolation
