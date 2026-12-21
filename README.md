# EPC Material Cost Escalation Pipeline

Tracks how much steel, pipe and energy prices have moved since an EPC bid was priced, using public data and the standard price-adjustment formula.

**Stack:** Python · PostgreSQL · dbt · Airflow · Docker Compose · GitHub Actions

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

- **Ingestion** (`ingestion/`): pulls FRED, EIA and UN Comtrade into `raw` with idempotent upserts.
- **dbt** (`dbt/`): staging → intermediate → marts, with 55 data tests.
- **Airflow** (`dags/`): runs everything weekly.
- **Config** (`config/sources.yml`): add a series without touching code.

## How to run

Requirements: Docker Desktop and a free [FRED API key](https://fredaccount.stlouisfed.org/apikeys).

```bash
cp .env.example .env              # paste your FRED_API_KEY
docker compose up -d --build      # Airflow: localhost:8080, Postgres: localhost:5433
docker compose exec airflow airflow dags unpause epc_material_cost_pipeline
docker compose exec airflow airflow dags trigger epc_material_cost_pipeline
```

A run takes about a minute. Then query the marts (user/password/db: `warehouse`):

```sql
select bid_id, observation_month, escalation_pct
from marts.fct_bid_escalation_monthly
order by observation_month desc;
```

Tests: `RUN_DB_TESTS=1 pytest -q` and `cd dbt && dbt build --profiles-dir .`

## Results

Charts from a full pipeline run on 21 Dec 2026 (`reports/make_charts.py`).

![Indonesia steel pipe imports](docs/indonesia_pipe_imports.png)

![Material price series rebased](docs/material_index_rebased.png)

![Bid escalation](docs/bid_escalation.png)

- Indonesia imported **USD 1.26 billion** of steel pipe in 2025, down from USD 1.75 billion in 2023.
- **China** supplied 52% of seamless pipe (HS 7304) and 74% of small welded pipe (HS 7306) in 2025.
- Brent averaged **USD 95.66/bbl** in November 2026, up 50% year on year.

## Limitations

- FRED series are **US** producer price indexes, used as a proxy for steel price trends, not Indonesian prices.
- The two bids in the escalation chart are **made-up examples** to show the calculation.
- The latest Comtrade year can be partial or revised later.

## Data sources

[FRED](https://fred.stlouisfed.org/) (US BLS PPI), [EIA Open Data](https://www.eia.gov/opendata/), [UN Comtrade](https://comtradeplus.un.org/).
