# Shortcuts. On Windows without make, run the commands after each target by hand.
COMPOSE = docker compose
RUN_DAG = $(COMPOSE) exec airflow airflow dags

.PHONY: up down reset trigger status local-install local-run test charts

up:            ## start Postgres + Airflow (UI on http://localhost:8080)
	test -f .env || cp .env.example .env
	$(COMPOSE) up -d --build

down:          ## stop containers, keep data
	$(COMPOSE) down

reset:         ## stop containers and delete the warehouse volume
	$(COMPOSE) down -v

trigger:       ## unpause and run the DAG once
	$(RUN_DAG) unpause epc_material_cost_pipeline
	$(RUN_DAG) trigger epc_material_cost_pipeline

status:        ## show recent DAG runs
	$(RUN_DAG) list-runs epc_material_cost_pipeline

local-install: ## venv for running without Airflow (Postgres from `make up` still needed)
	python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

local-run:     ## extract + load + dbt build, no Airflow
	.venv/bin/python -m ingestion all; cd dbt && ../.venv/bin/dbt build --profiles-dir .

test:
	RUN_DB_TESTS=1 .venv/bin/pytest -q

charts:
	.venv/bin/python reports/make_charts.py
