from datetime import datetime

import duckdb

from auto_pipeline.config import load_concepts
from auto_pipeline.load import flatten_company_facts, load_to_duckdb, read_raw_files

CONCEPTS = load_concepts()


def test_flatten_keeps_only_annual_usd_mapped_facts(tesla_doc):
    rows = flatten_company_facts(tesla_doc, CONCEPTS, loaded_at=datetime(2026, 1, 1))
    assert rows
    assert {r["form"] for r in rows} <= {"10-K", "10-K/A"}
    assert {r["unit"] for r in rows} == {"USD"}
    assert {r["concept"] for r in rows} <= CONCEPTS
    assert "EarningsPerShareBasic" not in {r["concept"] for r in rows}


def test_flatten_ignores_unmapped_concepts(tesla_doc):
    assert flatten_company_facts(tesla_doc, concepts={"NotAConcept"}) == []


def test_load_is_idempotent(sample_dir, tmp_path):
    db = tmp_path / "wh.duckdb"
    paths = sorted((sample_dir / "companyfacts").glob("*.json"))
    rows = read_raw_files(paths, CONCEPTS)
    load_to_duckdb(rows, db)
    load_to_duckdb(rows, db)
    with duckdb.connect(str(db)) as con:
        assert con.execute("select count(*) from raw.sec_facts").fetchone()[0] == len(rows)
        assert con.execute("select count(distinct cik) from raw.sec_facts").fetchone()[0] == 10


def test_reloading_one_company_leaves_others_untouched(sample_dir, tmp_path):
    db = tmp_path / "wh.duckdb"
    paths = sorted((sample_dir / "companyfacts").glob("*.json"))
    load_to_duckdb(read_raw_files(paths, CONCEPTS), db)
    one = read_raw_files(paths[:1], CONCEPTS)
    load_to_duckdb(one[:3], db)  # a smaller reload replaces only that company's rows
    with duckdb.connect(str(db)) as con:
        cik = one[0]["cik"]
        n = con.execute("select count(*) from raw.sec_facts where cik = ?", [cik]).fetchone()[0]
        others = con.execute(
            "select count(distinct cik) from raw.sec_facts where cik <> ?", [cik]
        ).fetchone()[0]
    assert n == 3
    assert others == 9
