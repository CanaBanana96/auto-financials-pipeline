"""Extract step: download raw company facts JSON to the landing folder.

Raw files are written atomically (temp file + rename), so a failed run never
leaves a half-written file for the load step to pick up.
"""

from __future__ import annotations

import json
from pathlib import Path

from auto_pipeline.config import Company
from auto_pipeline.sec_client import SecClient


def landing_path(raw_dir: Path, company: Company) -> Path:
    return raw_dir / "companyfacts" / f"CIK{company.cik10}.json"


def extract_company(client: SecClient, company: Company, raw_dir: Path) -> Path:
    doc = client.company_facts(company.cik10)
    if int(doc.get("cik", -1)) != company.cik:
        raise ValueError(f"SEC returned CIK {doc.get('cik')} for {company.ticker}")
    out = landing_path(raw_dir, company)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc))
    tmp.replace(out)
    return out
