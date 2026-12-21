# EPC Material Cost Escalation Pipeline

A Dockerized ELT pipeline that pulls public steel, energy and trade data from three APIs, models it with dbt in Postgres, and answers one question an EPC estimating or procurement team asks all the time:

> *"Our bid was priced at January's material prices. How much have those materials escalated since then?"*

**Stack:** Python (requests, psycopg) · PostgreSQL 16 · dbt Core 1.11 · Apache Airflow 3.1 · Docker Compose · GitHub Actions

---

## Why this exists

EPC (engineering, procurement, construction) contracts run for years, but steel, pipe and energy prices move every month. Contracts often include a **price adjustment (escalation) formula** like:

```
P = P0 × ( fixed + Σ weightᵢ × Indexᵢ,now / Indexᵢ,base )
```

To use it you need clean, current index series, a base month per bid, and the math done the same way every time. This pipeline automates exactly that, plus a view of where Indonesia actually imports its steel pipe from.

## Architecture

```
 FRED API (US PPI: steel mill, plate, pipe, fabricated structural, fittings)
 EIA API v2 (Brent, WTI monthly spot)            ──►  Airflow DAG (weekly, Mon 06:00 UTC)
 UN Comtrade (Indonesia imports, HS 7304-7306)        3 extract tasks in parallel
                                                              │  idempotent upserts
                                                              ▼
                                         Postgres  raw.*   (data as delivered + _loaded_at,
                                                            ingestion run log)
                                                              │  dbt build
                                                              ▼
              staging.*  (cast, clean, dedupe)  →  intermediate.*  (union + material mapping)
                                                              │
                                                              ▼
              marts.fct_material_index_monthly    marts.fct_bid_escalation_monthly
              marts.fct_indonesia_pipe_imports    marts.dim_material_series
                                                              │
                                                              ▼
                                 dbt source freshness  ·  reports/make_charts.py → docs/*.png
```

### Repository layout

| Path | What it is |
|---|---|
| `config/sources.yml` | Which series / HS codes to pull. Add a series here, not in code. |
| `ingestion/` | Extract + load package. One module per API, shared retry session, idempotent upserts. |
| `dags/epc_material_cost_pipeline.py` | Airflow DAG: 3 extract tasks → `dbt build` → `dbt source freshness`. |
| `dbt/` | dbt project: sources, staging, intermediate, marts, seeds, tests. |
| `dbt/seeds/` | Business mappings: series → material category, HS codes, illustrative bid formulas. |
| `tests/` | pytest: parsers (with captured API responses), EIA pagination, upsert idempotency, parallel schema creation. |
| `reports/make_charts.py` | Renders the PNG charts below from the marts. |
| `.github/workflows/ci.yml` | CI: unit tests + `dbt build` on every push; weekly live run against real APIs. |

## Engineering details worth noting

- **Idempotent loads.** Every raw table has a natural primary key and loads use `INSERT … ON CONFLICT DO UPDATE`. Re-running a day, or Airflow retrying a task, never duplicates rows; revised source values overwrite old ones (tested in `tests/test_idempotency.py`).
- **API pagination.** EIA returns at most 5,000 rows per call. The extractor pages with `offset`/`length` until it reaches `response.total` (tested with a fake session in `tests/test_eia_pagination.py`).
- **Quota handling.** The Comtrade public endpoint allows one period per call and roughly one call per second. The extractor loops year by year with a pause, and the shared HTTP session retries 429/5xx with exponential backoff and honours `Retry-After`.
- **Late data is tolerated, not hidden.** Comtrade publishes Indonesia with a lag; an empty year is logged and skipped. In the DAG, `dbt_build` runs even if one source failed (`trigger_rule=all_done`), so marts stay usable from the last good load, the failed task stays red, and `dbt source freshness` fails the run once a source is more than 15 days stale.
- **No silent wrong numbers.** `fct_bid_escalation_monthly` only reports a month when *every* indexed component of the formula has data for it. A singular test asserts escalation is exactly 0% at the base month, another that bid weights sum to 1, another that every bid's base month exists in its series.
- **Parallel-safe schema setup.** The three extract tasks start at the same time. On a fresh database their `CREATE TABLE IF NOT EXISTS` statements collided in Postgres' catalog (found in a clean-install test run), so schema creation now takes a Postgres advisory lock; `tests/test_schema_race.py` reproduces the race with 6 threads.
- **Every load is audited** in `raw._ingestion_runs` (source, start/end, status, rows, error message).
- **Tests:** 10 pytest tests and 55 dbt data tests (`unique`, `not_null`, `relationships`, `accepted_values`, plus two in-house generic tests, `unique_combination_of_columns` and `value_between`, so the project needs no external dbt packages).
- **Secrets** stay in `.env` (git-ignored). `.env.example` documents every variable.

## Sample output

Charts below are generated by `reports/make_charts.py` from data actually loaded by the pipeline (FRED, EIA and UN Comtrade, from a full Airflow run with a live FRED API key on 21 Dec 2026).

![Indonesia steel pipe imports](docs/indonesia_pipe_imports.png)

![Material price series rebased](docs/material_index_rebased.png)

What the data says so far:

- Indonesia imported **USD 1.26 billion** of steel pipe (HS 7304-7306) in 2025, down from a peak of USD 1.75 billion in 2023.
- **China supplied 52% of seamless pipe (HS 7304)** and 74% of smaller welded pipe (HS 7306) in 2025. Large-diameter welded pipe (HS 7305) is more diversified: China only 15%.
- Brent averaged **USD 95.66/bbl in November 2026, +50% year on year**, well past the 25% alert threshold set for energy.

![Bid escalation of the two example bids](docs/bid_escalation.png)

The escalation chart uses real FRED index data, but the **two bids in it are made-up illustrative examples** (see *Known limitations*), not real contracts.

## How to run

### Option A: full stack with Airflow (recommended)

Requirements: Docker Desktop.

```bash
cp .env.example .env          # then paste your FRED_API_KEY (free, see below)
docker compose up -d --build  # Postgres on localhost:5433, Airflow on localhost:8080
```

Open http://localhost:8080, unpause `epc_material_cost_pipeline` and click *Trigger*. Or from the terminal:

```bash
docker compose exec airflow airflow dags unpause epc_material_cost_pipeline
docker compose exec airflow airflow dags trigger epc_material_cost_pipeline
```

A full run takes about one minute. Unpausing also creates the most recent scheduled run (catchup is off); running both is safe because every load is idempotent. Then query the marts (any SQL client, `localhost:5433`, user/password/db `warehouse`):

```sql
select bid_id, observation_month, escalation_pct
from marts.fct_bid_escalation_monthly
order by observation_month desc limit 10;
```

### Option B: without Airflow

```bash
docker compose up -d postgres
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m ingestion all                              # or: fred | eia | comtrade
cd dbt && dbt build --profiles-dir . && cd ..
python reports/make_charts.py
RUN_DB_TESTS=1 pytest -q                             # add ALLOW_DROP_RAW=1 to also run the race test (drops raw schema)
```

A `Makefile` wraps these (`make up`, `make trigger`, `make local-run`, `make test`).

### API keys

| Variable | Needed? | Where |
|---|---|---|
| `FRED_API_KEY` | **Yes, in practice.** Without it the code falls back to FRED's public CSV download, which FRED blocks from many cloud/server networks. | https://fredaccount.stlouisfed.org/apikeys (free) |
| `EIA_API_KEY` | Optional. Falls back to EIA's public `DEMO_KEY` (rate limited). | https://www.eia.gov/opendata/register.php (free) |
| `COMTRADE_API_KEY` | Optional. The public preview endpoint is enough here. | https://comtradedeveloper.un.org |

## Known limitations (read before quoting numbers)

- **FRED verified end-to-end with live data.** The full Airflow DAG was run with a real `FRED_API_KEY`: every task succeeded, the bid escalation mart is populated, and the three charts in `docs/` were regenerated from that local database. Without a key, FRED may refuse the keyless CSV fallback from some networks (HTTP 403), so set `FRED_API_KEY`.
- **US price indexes, not Indonesian prices.** FRED PPI series are US producer price indexes. They are a proxy for global steel price *trends*, not what a yard in Batam pays.
- **The bids are illustrative.** `bid_escalation_formula.csv` contains two made-up example formulas to demonstrate the calculation, and these are the two bids shown in `docs/bid_escalation.png`. Weights and base months are not from real contracts.
- **Comtrade lag.** The latest year can be partial or revised later. Partner names come from Comtrade's reference list; values are as reported (CIF for imports).
- **EIA User-Agent quirk.** EIA's CDN returned 403 for some custom User-Agent strings during testing, so the HTTP session keeps the default `python-requests` User-Agent.
- **Airflow runs in `standalone` mode** with every UI user treated as admin. Fine for a laptop demo, not for a shared server.

## Deliberately out of scope (for now)

- A BI dashboard (Metabase/Power BI). The marts are dashboard-ready; static charts are generated instead.
- dbt incremental models and snapshots. Data volume is a few thousand rows, so full rebuilds take seconds.
- Forecasting. The goal here is a trustworthy pipeline first.

## Data sources

- Federal Reserve Bank of St. Louis, FRED: Producer Price Index series [WPU1017](https://fred.stlouisfed.org/series/WPU1017), [WPU101704](https://fred.stlouisfed.org/series/WPU101704), [WPU101706](https://fred.stlouisfed.org/series/WPU101706), [WPU107405](https://fred.stlouisfed.org/series/WPU107405), [WPU107411](https://fred.stlouisfed.org/series/WPU107411) (original data: US Bureau of Labor Statistics).
- U.S. Energy Information Administration, [EIA Open Data API v2](https://www.eia.gov/opendata/): petroleum spot prices (RBRTE, RWTC).
- United Nations, [UN Comtrade](https://comtradeplus.un.org/): Indonesia (reporter 360) imports, HS 7304, 7305, 7306.
