"""Settings and reference data shared by extract, load and quality steps.

The company list and the XBRL concept map live in dbt seeds so that Python and
dbt read the same source of truth.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEEDS_DIR = PROJECT_ROOT / "dbt" / "seeds"


@dataclass(frozen=True)
class Company:
    cik: int
    ticker: str
    name: str
    segment: str

    @property
    def cik10(self) -> str:
        """CIK zero-padded to 10 digits, as SEC URLs expect."""
        return f"{self.cik:010d}"


def load_companies(path: Path = SEEDS_DIR / "companies.csv") -> list[Company]:
    with path.open(newline="") as f:
        return [
            Company(int(r["cik"]), r["ticker"], r["company_name"], r["segment"])
            for r in csv.DictReader(f)
        ]


def load_concepts(path: Path = SEEDS_DIR / "concept_map.csv") -> set[str]:
    with path.open(newline="") as f:
        return {r["concept"] for r in csv.DictReader(f)}


def raw_dir() -> Path:
    return Path(os.environ.get("RAW_DATA_DIR", PROJECT_ROOT / "data" / "raw"))


def duckdb_path() -> Path:
    return Path(os.environ.get("DUCKDB_PATH", PROJECT_ROOT / "warehouse" / "auto.duckdb"))


def sec_user_agent() -> str:
    """SEC requires a descriptive User-Agent with contact details."""
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if not ua:
        raise RuntimeError(
            "Set SEC_USER_AGENT, e.g. 'Your Name your.email@example.com' "
            "(see https://www.sec.gov/os/accessing-edgar-data)."
        )
    return ua
