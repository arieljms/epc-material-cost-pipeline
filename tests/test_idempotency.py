"""Loading the same rows twice must not create duplicates.

Needs a reachable Postgres (the docker-compose one or CI's service), so it is
skipped unless RUN_DB_TESTS=1.
"""
import os

import pytest

from ingestion import db, fred

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1", reason="set RUN_DB_TESTS=1")


def test_upsert_twice_same_row_count():
    rows = [
        {"series_id": "TEST_SERIES", "observation_date": "2015-01-01", "value": "1",
         "extract_method": "api", "_loaded_at": db.now_utc()},
        {"series_id": "TEST_SERIES", "observation_date": "2015-02-01", "value": "2",
         "extract_method": "api", "_loaded_at": db.now_utc()},
    ]
    with db.connect() as conn:
        db.ensure_schema(conn)
        try:
            db.upsert(conn, fred.TABLE, fred.COLUMNS, fred.KEY, rows)
            rows[1]["value"] = "2.5"  # a revised value
            db.upsert(conn, fred.TABLE, fred.COLUMNS, fred.KEY, rows)
            got = conn.execute(
                "select observation_date, value from raw.fred_observations "
                "where series_id = 'TEST_SERIES' order by 1"
            ).fetchall()
        finally:
            conn.execute("delete from raw.fred_observations where series_id = 'TEST_SERIES'")
            conn.commit()
    assert got == [("2015-01-01", "1"), ("2015-02-01", "2.5")]
