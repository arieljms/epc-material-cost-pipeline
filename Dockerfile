FROM apache/airflow:3.1.8-python3.12

# Ingestion dependencies go into Airflow's environment (the DAG imports them).
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# dbt goes into a separate virtualenv to avoid dependency conflicts with Airflow.
COPY requirements-dbt.txt /tmp/requirements-dbt.txt
RUN python -m venv /opt/airflow/dbt-venv \
 && /opt/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt
