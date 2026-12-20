"""Raw-layer tables and idempotent upserts.

Raw tables keep values as the API sent them (text), plus the full JSON record
where useful. Casting and cleaning happen later in dbt staging models. Every
table has a natural primary key, so re-running a load updates rows instead of
duplicating them.
"""
import json
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg

from ingestion.config import warehouse_dsn

DDL = """
create schema if not exists raw;

create table if not exists raw.fred_observations (
    series_id        text not null,
    observation_date text not null,
    value            text,
    extract_method   text not null,          -- 'api' or 'fredgraph_csv'
    _loaded_at       timestamptz not null,
    primary key (series_id, observation_date)
);

create table if not exists raw.eia_spot_prices (
    series_id          text not null,
    period             text not null,
    value              text,
    units              text,
    series_description text,
    payload            jsonb not null,
    _loaded_at         timestamptz not null,
    primary key (series_id, period)
);

create table if not exists raw.comtrade_flows (
    freq_code      text not null,
    period         text not null,
    reporter_code  int  not null,
    flow_code      text not null,
    partner_code   int  not null,
    partner2_code  int  not null,
    cmd_code       text not null,
    customs_code   text not null,
    mot_code       int  not null,
    primary_value  numeric,
    net_wgt        numeric,
    payload        jsonb not null,
    _loaded_at     timestamptz not null,
    primary key (freq_code, period, reporter_code, flow_code, partner_code,
                 partner2_code, cmd_code, customs_code, mot_code)
);

create table if not exists raw.comtrade_partners (
    partner_code int primary key,
    partner_name text,
    iso3         text,
    is_group     boolean,
    _loaded_at   timestamptz not null
);

create table if not exists raw._ingestion_runs (
    run_id      bigserial primary key,
    source      text not null,
    started_at  timestamptz not null,
    finished_at timestamptz,
    status      text not null,
    rows_upserted int,
    message     text
);
"""


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def connect():
    with psycopg.connect(warehouse_dsn()) as conn:
        yield conn


SCHEMA_LOCK_ID = 727001  # arbitrary, app-wide constant


def ensure_schema(conn) -> None:
    """Create raw tables if missing.

    The three extract tasks start in parallel. On a fresh database, concurrent
    CREATE ... IF NOT EXISTS statements can still collide in Postgres'
    catalog (UniqueViolation on pg_type), so serialise them with a
    transaction-level advisory lock.
    """
    conn.execute("select pg_advisory_xact_lock(%s)", (SCHEMA_LOCK_ID,))
    conn.execute(DDL)
    conn.commit()


def upsert(conn, table: str, columns: list[str], key: list[str], rows: list[dict]) -> int:
    """INSERT ... ON CONFLICT (key) DO UPDATE for every non-key column."""
    if not rows:
        return 0
    non_key = [c for c in columns if c not in key]
    placeholders = ", ".join(f"%({c})s" for c in columns)
    updates = ", ".join(f"{c} = excluded.{c}" for c in non_key)
    sql = (
        f"insert into {table} ({', '.join(columns)}) values ({placeholders}) "
        f"on conflict ({', '.join(key)}) do update set {updates}"
    )
    prepared = [
        {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()}
        for r in rows
    ]
    with conn.cursor() as cur:
        cur.executemany(sql, prepared)
    conn.commit()
    return len(rows)


def start_run(conn, source: str) -> int:
    row = conn.execute(
        "insert into raw._ingestion_runs (source, started_at, status) "
        "values (%s, %s, 'running') returning run_id",
        (source, now_utc()),
    ).fetchone()
    conn.commit()
    return row[0]


def finish_run(conn, run_id: int, status: str, rows: int = 0, message: str = "") -> None:
    conn.execute(
        "update raw._ingestion_runs set finished_at = %s, status = %s, "
        "rows_upserted = %s, message = %s where run_id = %s",
        (now_utc(), status, rows, message[:2000], run_id),
    )
    conn.commit()
