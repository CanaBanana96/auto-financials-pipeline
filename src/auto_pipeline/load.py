"""Load step: flatten raw company facts and load them into the warehouse.

Loads are idempotent: each run replaces the rows for the companies it loads,
so re-running a day never creates duplicates.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb

ANNUAL_FORMS = {"10-K", "10-K/A"}

COLUMNS = [
    "cik",
    "entity_name",
    "taxonomy",
    "concept",
    "unit",
    "value",
    "period_start",
    "period_end",
    "fiscal_year",
    "fiscal_period",
    "form",
    "filed",
    "frame",
    "accession",
    "loaded_at",
]

DDL = """
create schema if not exists raw;
create table if not exists raw.sec_facts (
    cik bigint, entity_name varchar, taxonomy varchar, concept varchar, unit varchar,
    value double, period_start date, period_end date, fiscal_year integer,
    fiscal_period varchar, form varchar, filed date, frame varchar,
    accession varchar, loaded_at timestamp
);
"""


def flatten_company_facts(
    doc: dict[str, Any], concepts: set[str], loaded_at: datetime | None = None
) -> list[dict[str, Any]]:
    """Turn one company facts document into rows, keeping annual US-GAAP facts only."""
    loaded_at = loaded_at or datetime.now(UTC).replace(tzinfo=None)
    cik = int(doc["cik"])
    name = doc.get("entityName")
    rows: list[dict[str, Any]] = []
    for concept, body in doc.get("facts", {}).get("us-gaap", {}).items():
        if concept not in concepts:
            continue
        for unit, facts in body.get("units", {}).items():
            if unit != "USD":
                continue
            for f in facts:
                if f.get("form") not in ANNUAL_FORMS:
                    continue
                rows.append(
                    {
                        "cik": cik,
                        "entity_name": name,
                        "taxonomy": "us-gaap",
                        "concept": concept,
                        "unit": unit,
                        "value": float(f["val"]),
                        "period_start": f.get("start"),
                        "period_end": f["end"],
                        "fiscal_year": f.get("fy"),
                        "fiscal_period": f.get("fp"),
                        "form": f["form"],
                        "filed": f.get("filed"),
                        "frame": f.get("frame"),
                        "accession": f.get("accn"),
                        "loaded_at": loaded_at,
                    }
                )
    return rows


def read_raw_files(paths: Iterable[Path], concepts: set[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for p in paths:
        rows.extend(flatten_company_facts(json.loads(Path(p).read_text()), concepts))
    return rows


def load_to_duckdb(rows: list[dict[str, Any]], db_path: Path) -> int:
    """Replace each loaded company's rows in raw.sec_facts. Returns rows inserted."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    ciks = sorted({r["cik"] for r in rows})
    with duckdb.connect(str(db_path)) as con:
        con.execute(DDL)
        con.execute("begin")
        if ciks:
            con.execute("delete from raw.sec_facts where cik in (select unnest(?))", [ciks])
        if rows:
            placeholders = ", ".join("?" for _ in COLUMNS)
            con.executemany(
                f"insert into raw.sec_facts ({', '.join(COLUMNS)}) values ({placeholders})",
                [[r[c] for c in COLUMNS] for r in rows],
            )
        con.execute("commit")
    return len(rows)


def load_to_bigquery(rows: list[dict[str, Any]], project: str, dataset: str = "raw") -> int:
    """Same contract as load_to_duckdb, for the BigQuery target."""
    from google.cloud import bigquery  # optional dependency

    client = bigquery.Client(project=project)
    table = f"{project}.{dataset}.sec_facts"
    ciks = sorted({r["cik"] for r in rows})
    if ciks:
        client.query(
            f"delete from `{table}` where cik in unnest(@ciks)",
            job_config=bigquery.QueryJobConfig(
                query_parameters=[bigquery.ArrayQueryParameter("ciks", "INT64", ciks)]
            ),
        ).result()
    payload = [
        {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in r.items()} for r in rows
    ]
    job = client.load_table_from_json(
        payload,
        table,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_APPEND"),
    )
    job.result()
    return len(rows)
