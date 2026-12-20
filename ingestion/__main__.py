"""CLI: python -m ingestion [fred|eia|comtrade|all]

Each source is loaded in its own run, logged in raw._ingestion_runs.
Airflow calls the same `run_source` function, so local runs and DAG runs
behave identically.
"""
import argparse
import logging
import sys

from ingestion import comtrade, eia, fred
from ingestion.config import load_sources
from ingestion.db import connect, ensure_schema, finish_run, start_run, upsert

log = logging.getLogger("ingestion")
SOURCES = ("fred", "eia", "comtrade")


def _load(source: str, cfg: dict, conn) -> int:
    if source == "fred":
        return upsert(conn, fred.TABLE, fred.COLUMNS, fred.KEY, fred.extract(cfg["fred"]))
    if source == "eia":
        return upsert(conn, eia.TABLE, eia.COLUMNS, eia.KEY, eia.extract(cfg["eia"]))
    if source == "comtrade":
        n = upsert(conn, comtrade.PARTNERS_TABLE, comtrade.PARTNERS_COLUMNS,
                   comtrade.PARTNERS_KEY, comtrade.extract_partners())
        log.info("Comtrade partners: %d rows", n)
        return upsert(conn, comtrade.TABLE, comtrade.COLUMNS, comtrade.KEY,
                      comtrade.extract_flows(cfg["comtrade"]))
    raise ValueError(f"Unknown source {source}")


def run_source(source: str) -> int:
    cfg = load_sources()
    with connect() as conn:
        ensure_schema(conn)
        run_id = start_run(conn, source)
        try:
            n = _load(source, cfg, conn)
        except Exception as exc:
            conn.rollback()
            finish_run(conn, run_id, "failed", 0, repr(exc))
            raise
        finish_run(conn, run_id, "success", n)
        log.info("%s: %d rows upserted", source, n)
        return n


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Load public price/trade data into raw schema")
    parser.add_argument("source", choices=SOURCES + ("all",))
    args = parser.parse_args(argv)
    failed = []
    for source in SOURCES if args.source == "all" else (args.source,):
        try:
            run_source(source)
        except Exception:
            log.exception("%s failed", source)
            failed.append(source)
    if failed:
        log.error("Failed sources: %s", ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
