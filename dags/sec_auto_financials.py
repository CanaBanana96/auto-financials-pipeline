"""Daily pipeline: SEC XBRL facts -> warehouse -> dbt -> quality checks.

extract (one mapped task per company) >> load >> dbt build >> quality checks

Paths and targets come from environment variables so the same DAG runs against
DuckDB on a laptop and BigQuery in the cloud (DBT_TARGET=bigquery).
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

PROJECT_DIR = os.environ.get(
    "PIPELINE_PROJECT_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

default_args = {
    "owner": "data-platform",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
}


@dag(
    dag_id="sec_auto_financials",
    schedule="0 6 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["sec", "dbt", "auto"],
    doc_md=__doc__,
)
def sec_auto_financials():
    @task
    def list_companies() -> list[dict]:
        from auto_pipeline.config import load_companies

        return [{"cik": c.cik, "ticker": c.ticker} for c in load_companies()]

    @task(max_active_tis_per_dag=4)
    def extract(company: dict) -> str:
        from auto_pipeline import config
        from auto_pipeline.extract import extract_company
        from auto_pipeline.sec_client import SecClient

        match = next(c for c in config.load_companies() if c.cik == company["cik"])
        client = SecClient(config.sec_user_agent())
        return str(extract_company(client, match, config.raw_dir()))

    @task
    def load(paths: list[str]) -> int:
        from auto_pipeline import config
        from auto_pipeline.load import load_to_bigquery, load_to_duckdb, read_raw_files

        rows = read_raw_files(paths, config.load_concepts())
        if os.environ.get("DBT_TARGET") == "bigquery":
            return load_to_bigquery(rows, os.environ["GCP_PROJECT_ID"])
        return load_to_duckdb(rows, config.duckdb_path())

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="dbt build --project-dir dbt --profiles-dir dbt",
        cwd=PROJECT_DIR,
        env={**os.environ},
    )

    @task
    def quality_checks() -> None:
        if os.environ.get("DBT_TARGET") == "bigquery":
            return  # dbt tests already ran in dbt_build; DuckDB-only extra checks
        from auto_pipeline import config
        from auto_pipeline.quality import check_marts

        failures = check_marts(
            config.duckdb_path(), len(config.load_companies()), date.today().year - 2
        )
        if failures:
            raise ValueError("; ".join(failures))

    paths = extract.expand(company=list_companies())
    load(paths) >> dbt_build >> quality_checks()


sec_auto_financials()
