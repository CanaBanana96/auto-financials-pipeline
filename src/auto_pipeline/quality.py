"""Post-build data quality checks on the marts (run after dbt build)."""

from __future__ import annotations

from pathlib import Path

import duckdb


def check_marts(db_path: Path, expected_companies: int, min_year: int) -> list[str]:
    """Return a list of failures; an empty list means the marts look healthy."""
    failures: list[str] = []
    with duckdb.connect(str(db_path), read_only=True) as con:
        n_rows, n_companies, max_year = con.execute(
            "select count(*), count(distinct cik), max(fiscal_year) "
            "from analytics.fct_annual_financials"
        ).fetchone()
        if n_rows == 0:
            return ["fct_annual_financials is empty"]
        if n_companies < expected_companies:
            failures.append(f"only {n_companies} of {expected_companies} companies loaded")
        if max_year is None or max_year < min_year:
            failures.append(f"latest fiscal year {max_year} is older than {min_year}")
        missing_rev = con.execute(
            "select count(*) from analytics.fct_annual_financials "
            "where fiscal_year = ? and revenue is null",
            [max_year],
        ).fetchone()[0]
        if missing_rev:
            failures.append(f"{missing_rev} companies have no revenue for FY{max_year}")
    return failures
