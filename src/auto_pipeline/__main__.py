"""Command line entry point: python -m auto_pipeline {extract,load,quality,sample}."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date

from auto_pipeline import config
from auto_pipeline.extract import extract_company, landing_path
from auto_pipeline.load import load_to_bigquery, load_to_duckdb, read_raw_files
from auto_pipeline.quality import check_marts
from auto_pipeline.sec_client import SecClient


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="auto_pipeline")
    p.add_argument("step", choices=["extract", "load", "quality"])
    p.add_argument("--tickers", nargs="*", help="limit to these tickers")
    args = p.parse_args(argv)

    companies = config.load_companies()
    if args.tickers:
        wanted = {t.upper() for t in args.tickers}
        companies = [c for c in companies if c.ticker in wanted]

    if args.step == "extract":
        client = SecClient(config.sec_user_agent())
        for c in companies:
            print(f"extracted {c.ticker}: {extract_company(client, c, config.raw_dir())}")
    elif args.step == "load":
        paths = [landing_path(config.raw_dir(), c) for c in companies]
        paths = [x for x in paths if x.exists()]
        rows = read_raw_files(paths, config.load_concepts())
        if os.environ.get("DBT_TARGET") == "bigquery":
            n, dest = load_to_bigquery(rows, os.environ["GCP_PROJECT_ID"]), "BigQuery"
        else:
            n, dest = load_to_duckdb(rows, config.duckdb_path()), config.duckdb_path()
        print(f"loaded {n} rows from {len(paths)} files into {dest}")
    elif os.environ.get("DBT_TARGET") == "bigquery":
        print("quality: dbt tests cover BigQuery; DuckDB extra checks skipped")
    else:
        failures = check_marts(config.duckdb_path(), len(companies), date.today().year - 2)
        for f in failures:
            print(f"FAIL: {f}")
        if failures:
            return 1
        print("quality checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
