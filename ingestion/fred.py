"""FRED extractor (US Producer Price Index series for steel products).

Two ways in:
- With FRED_API_KEY set: the official API, series/observations endpoint (JSON).
- Without a key: the public `fredgraph.csv` download used by the FRED website.
  Handy for a first run, but FRED may block it from cloud/datacenter IPs,
  so the API key is the reliable path.
"""
import csv
import io
import logging
import os

from ingestion.db import now_utc
from ingestion.http import make_session

log = logging.getLogger(__name__)

API_URL = "https://api.stlouisfed.org/fred/series/observations"
CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def parse_api_json(series_id: str, payload: dict) -> list[dict]:
    return [
        {"series_id": series_id, "observation_date": o["date"], "value": o["value"]}
        for o in payload.get("observations", [])
    ]


def parse_fredgraph_csv(series_id: str, text: str) -> list[dict]:
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    # Older exports call the date column DATE, newer ones observation_date.
    if header[0].lower() not in ("date", "observation_date") or header[1] != series_id:
        raise ValueError(f"Unexpected fredgraph header for {series_id}: {header}")
    return [
        {"series_id": series_id, "observation_date": row[0], "value": row[1]}
        for row in reader
        if row
    ]


def extract(cfg: dict) -> list[dict]:
    api_key = os.getenv("FRED_API_KEY", "").strip()
    session = make_session()
    start = cfg["observation_start"]
    loaded_at = now_utc()
    rows: list[dict] = []
    for series_id in cfg["series"]:
        if api_key:
            resp = session.get(
                API_URL,
                params={
                    "series_id": series_id,
                    "api_key": api_key,
                    "file_type": "json",
                    "observation_start": start,
                },
                timeout=60,
            )
            resp.raise_for_status()
            series_rows = parse_api_json(series_id, resp.json())
            method = "api"
        else:
            resp = session.get(CSV_URL, params={"id": series_id, "cosd": start}, timeout=60)
            resp.raise_for_status()
            series_rows = parse_fredgraph_csv(series_id, resp.text)
            method = "fredgraph_csv"
        for r in series_rows:
            r["extract_method"] = method
            r["_loaded_at"] = loaded_at
        log.info("FRED %s: %d observations via %s", series_id, len(series_rows), method)
        rows.extend(series_rows)
    return rows


TABLE = "raw.fred_observations"
COLUMNS = ["series_id", "observation_date", "value", "extract_method", "_loaded_at"]
KEY = ["series_id", "observation_date"]
