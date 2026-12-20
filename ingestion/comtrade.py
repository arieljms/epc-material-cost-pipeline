"""UN Comtrade extractor (Indonesia imports of steel pipe, HS 7304/7305/7306).

Without COMTRADE_API_KEY it uses the public preview endpoint, which allows one
period per call and up to 500 records, so it loops year by year. With a key it
uses the full data endpoint (same response shape).

Comtrade publishes Indonesia's data with a lag. A year that returns zero rows is
skipped with a log line instead of failing the run.
"""
import logging
import os
import time
from datetime import date

from ingestion.db import now_utc
from ingestion.http import make_session

log = logging.getLogger(__name__)

PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/{freq}/HS"
DATA_URL = "https://comtradeapi.un.org/data/v1/get/C/{freq}/HS"
PARTNERS_URL = "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json"
PAUSE_SECONDS = 2.0  # public preview allows roughly one call per second


def parse_flows(payload: dict) -> list[dict]:
    if payload.get("error"):
        raise RuntimeError(f"Comtrade error: {payload['error']}")
    return [
        {
            "freq_code": d["freqCode"],
            "period": str(d["period"]),
            "reporter_code": d["reporterCode"],
            "flow_code": d["flowCode"],
            "partner_code": d["partnerCode"],
            "partner2_code": d["partner2Code"],
            "cmd_code": d["cmdCode"],
            "customs_code": d["customsCode"],
            "mot_code": d["motCode"],
            "primary_value": d.get("primaryValue"),
            "net_wgt": d.get("netWgt"),
            "payload": d,
        }
        for d in payload.get("data") or []
    ]


def parse_partners(payload: dict) -> list[dict]:
    return [
        {
            "partner_code": p["PartnerCode"],
            "partner_name": p["PartnerDesc"],
            "iso3": p.get("PartnerCodeIsoAlpha3"),
            "is_group": bool(p.get("isGroup")),
        }
        for p in payload["results"]
    ]


def extract_flows(cfg: dict, end_year: int | None = None) -> list[dict]:
    api_key = os.getenv("COMTRADE_API_KEY", "").strip()
    session = make_session()
    if api_key:
        session.headers["Ocp-Apim-Subscription-Key"] = api_key
    url = (DATA_URL if api_key else PREVIEW_URL).format(freq=cfg["frequency"])
    end_year = end_year or date.today().year - 1
    loaded_at = now_utc()
    rows: list[dict] = []
    for year in range(cfg["start_year"], end_year + 1):
        params = {
            "reporterCode": cfg["reporter_code"],
            "period": str(year),
            "cmdCode": ",".join(cfg["hs_codes"]),
            "flowCode": cfg["flow_code"],
        }
        resp = session.get(url, params=params, timeout=90)
        resp.raise_for_status()
        year_rows = parse_flows(resp.json())
        if not year_rows:
            log.warning("Comtrade %s: no data published yet, skipping", year)
        else:
            log.info("Comtrade %s: %d rows", year, len(year_rows))
        rows.extend(year_rows)
        time.sleep(PAUSE_SECONDS)
    for r in rows:
        r["_loaded_at"] = loaded_at
    return rows


def extract_partners() -> list[dict]:
    resp = make_session().get(PARTNERS_URL, timeout=60)
    resp.raise_for_status()
    rows = parse_partners(resp.json())
    loaded_at = now_utc()
    for r in rows:
        r["_loaded_at"] = loaded_at
    return rows


TABLE = "raw.comtrade_flows"
COLUMNS = [
    "freq_code", "period", "reporter_code", "flow_code", "partner_code", "partner2_code",
    "cmd_code", "customs_code", "mot_code", "primary_value", "net_wgt", "payload", "_loaded_at",
]
KEY = [
    "freq_code", "period", "reporter_code", "flow_code", "partner_code", "partner2_code",
    "cmd_code", "customs_code", "mot_code",
]
PARTNERS_TABLE = "raw.comtrade_partners"
PARTNERS_COLUMNS = ["partner_code", "partner_name", "iso3", "is_group", "_loaded_at"]
PARTNERS_KEY = ["partner_code"]
