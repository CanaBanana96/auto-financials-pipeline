"""Runs load -> dbt build -> quality checks on synthetic data in a temp warehouse."""

import os
import shutil
import subprocess
from pathlib import Path

import duckdb
import pytest

from auto_pipeline.config import load_concepts
from auto_pipeline.load import load_to_duckdb, read_raw_files
from auto_pipeline.quality import check_marts

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def built_warehouse(sample_dir, tmp_path_factory) -> Path:
    if not shutil.which("dbt"):
        pytest.skip("dbt not installed")
    db = tmp_path_factory.mktemp("wh") / "auto.duckdb"
    paths = sorted((sample_dir / "companyfacts").glob("*.json"))
    load_to_duckdb(read_raw_files(paths, load_concepts()), db)
    env = {**os.environ, "DUCKDB_PATH": str(db), "DBT_TARGET": "dev"}
    result = subprocess.run(
        [
            "dbt",
            "build",
            "--project-dir",
            "dbt",
            "--profiles-dir",
            "dbt",
            "--target-path",
            str(db.parent / "target"),
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout[-3000:]
    return db


def test_one_row_per_company_year(built_warehouse):
    with duckdb.connect(str(built_warehouse), read_only=True) as con:
        rows, keys = con.execute(
            "select count(*), count(distinct (cik, fiscal_year)) "
            "from analytics.fct_annual_financials"
        ).fetchone()
    assert rows == keys == 40  # 10 companies x 4 years


def test_alternate_revenue_concept_is_used(built_warehouse):
    # GM reports revenue under RevenueFromContractWithCustomer... in the sample data.
    with duckdb.connect(str(built_warehouse), read_only=True) as con:
        nulls = con.execute(
            "select count(*) from analytics.fct_annual_financials "
            "where ticker = 'GM' and revenue is null"
        ).fetchone()[0]
    assert nulls == 0


def test_quality_checks_pass(built_warehouse):
    assert check_marts(built_warehouse, expected_companies=10, min_year=2024) == []


def test_quality_checks_catch_stale_data(built_warehouse):
    failures = check_marts(built_warehouse, expected_companies=10, min_year=2030)
    assert any("older than" in f for f in failures)


def test_gross_profit_derived_when_not_tagged(built_warehouse):
    # Ford tags only cost of sales in the sample data, like the real filings.
    with duckdb.connect(str(built_warehouse), read_only=True) as con:
        rows = con.execute(
            "select gross_profit, revenue - cost_of_revenue, gross_profit_is_derived "
            "from analytics.fct_annual_financials where ticker = 'F'"
        ).fetchall()
    assert rows and all(gp == pytest.approx(calc) and derived for gp, calc, derived in rows)
