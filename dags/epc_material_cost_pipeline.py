"""Weekly ELT: FRED + EIA + UN Comtrade -> Postgres raw -> dbt build.

dbt_build uses ALL_DONE so one failed source keeps its last load and the marts
still build; source freshness fails the run once a source goes stale.
"""
import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task
from airflow.task.trigger_rule import TriggerRule

DBT = "/opt/airflow/dbt-venv/bin/dbt"
DBT_ARGS = "--project-dir /opt/airflow/project/dbt --profiles-dir /opt/airflow/project/dbt"


@dag(
    dag_id="epc_material_cost_pipeline",
    schedule="0 6 * * 1",  # weekly to pick up revisions
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": int(os.getenv("PIPELINE_TASK_RETRIES", "2")), "retry_delay": timedelta(minutes=5)},
    tags=["epc", "elt", "dbt"],
)
def epc_material_cost_pipeline():
    @task
    def extract_load_fred() -> int:
        from ingestion.__main__ import run_source
        return run_source("fred")

    @task
    def extract_load_eia() -> int:
        from ingestion.__main__ import run_source
        return run_source("eia")

    @task
    def extract_load_comtrade() -> int:
        from ingestion.__main__ import run_source
        return run_source("comtrade")

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} build {DBT_ARGS}",
        trigger_rule=TriggerRule.ALL_DONE,
    )

    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness {DBT_ARGS}",
    )

    [extract_load_fred(), extract_load_eia(), extract_load_comtrade()] >> dbt_build >> dbt_source_freshness


epc_material_cost_pipeline()
