-- Runs once when the Postgres volume is first created.
-- The warehouse DB is created by POSTGRES_DB; Airflow gets its own DB.
create database airflow;
