"""EIA API v2 extractor (Brent and WTI monthly spot prices).

EIA returns at most 5,000 rows per request, so this pages through results with
`offset`/`length` until it has `response.total` rows.
EIA_API_KEY falls back to EIA's public DEMO_KEY, which works but is rate limited.
"""
import logging
import os

from ingestion.db import now_utc
from ingestion.http import make_session

log = logging.getLogger(__name__)

BASE_URL = "https://api.eia.gov/v2"
PAGE_SIZE = 5000


def build_params(cfg: dict, api_key: str, offset: int, length: int = PAGE_SIZE) -> list[tuple]:
    params = [
        ("api_key", api_key),
        ("frequency", cfg["frequency"]),
        ("data[0]", "value"),
        ("start", cfg["start"]),
        ("sort[0][column]", "period"),
        ("sort[0][direction]", "asc"),
        ("offset", str(offset)),
        ("length", str(length)),
    ]
    params += [("facets[series][]", s) for s in cfg["series"]]
    return params


def parse_page(payload: dict) -> tuple[list[dict], int]:
    response = payload["response"]
    rows = [
        {
            "series_id": d["series"],
            "period": d["period"],
            "value": None if d.get("value") is None else str(d["value"]),
            "units": d.get("units"),
            "series_description": d.get("series-description"),
            "payload": d,
        }
        for d in response.get("data", [])
    ]
    return rows, int(response.get("total", 0))


def extract(cfg: dict, page_size: int = PAGE_SIZE) -> list[dict]:
    api_key = os.getenv("EIA_API_KEY", "").strip() or "DEMO_KEY"
    if api_key == "DEMO_KEY":
        log.warning("EIA_API_KEY not set, using DEMO_KEY (rate limited)")
    session = make_session()
    url = f"{BASE_URL}/{cfg['route']}/data/"
    loaded_at = now_utc()
    rows: list[dict] = []
    offset, total = 0, None
    while total is None or offset < total:
        resp = session.get(url, params=build_params(cfg, api_key, offset, page_size), timeout=60)
        resp.raise_for_status()
        page, total = parse_page(resp.json())
        if not page:
            break
        rows.extend(page)
        offset += len(page)
        log.info("EIA page: %d rows (offset %d of %d)", len(page), offset, total)
    for r in rows:
        r["_loaded_at"] = loaded_at
    return rows


TABLE = "raw.eia_spot_prices"
COLUMNS = ["series_id", "period", "value", "units", "series_description", "payload", "_loaded_at"]
KEY = ["series_id", "period"]
