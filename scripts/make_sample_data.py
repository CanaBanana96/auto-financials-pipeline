"""Write SYNTHETIC company facts files shaped like the SEC XBRL API.

The numbers are made up. They exist so tests and CI can run the whole pipeline
without network access. Real data comes from `python -m auto_pipeline extract`.

The files deliberately include the messy parts of the real API:
  * each 10-K repeats the two prior years, and only one copy carries a `frame`
  * some companies report revenue under a different concept
  * some companies never tag GrossProfit, only cost of sales
  * 10-Q facts and non-USD units that the loader must ignore

Usage: python scripts/make_sample_data.py [output_dir]
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from auto_pipeline.config import load_companies  # noqa: E402

YEARS = [2022, 2023, 2024, 2025]
ALT_REVENUE = {"GM", "F", "BWA"}  # report RevenueFromContractWithCustomer...
NO_GROSS_PROFIT = {"F", "HOG", "LCID"}  # tag cost of sales instead of GrossProfit


def company_doc(cik: int, name: str, ticker: str, seed: int) -> dict:
    rng = random.Random(seed)
    base = rng.uniform(1, 150) * 1e9
    by_year = {}
    for i, y in enumerate(YEARS):
        rev = base * (1 + rng.uniform(-0.05, 0.25)) ** i
        gross = rev * rng.uniform(0.08, 0.30)
        op = gross - rev * rng.uniform(0.04, 0.15)
        by_year[y] = {
            "revenue": rev,
            "GrossProfit": gross,
            "CostOfGoodsAndServicesSold": rev - gross,
            "OperatingIncomeLoss": op,
            "NetIncomeLoss": op * rng.uniform(0.6, 0.9),
            "ResearchAndDevelopmentExpense": rev * rng.uniform(0.01, 0.08),
            "NetCashProvidedByUsedInOperatingActivities": rev * rng.uniform(0.02, 0.15),
            "PaymentsToAcquirePropertyPlantAndEquipment": rev * rng.uniform(0.02, 0.10),
            "Assets": rev * rng.uniform(0.8, 1.6),
            "Liabilities": rev * rng.uniform(0.4, 1.1),
            "CashAndCashEquivalentsAtCarryingValue": rev * rng.uniform(0.05, 0.3),
        }
    revenue_concept = (
        "RevenueFromContractWithCustomerExcludingAssessedTax"
        if ticker in ALT_REVENUE
        else "Revenues"
    )
    instants = {"Assets", "Liabilities", "CashAndCashEquivalentsAtCarryingValue"}
    facts: dict[str, list] = {}
    # Each 10-K for fiscal year fy reports fy, fy-1 and fy-2 (balance sheet: fy, fy-1).
    for fy in YEARS[2:]:
        filed = f"{fy + 1}-02-15"
        accn = f"0000{cik:06d}-{(fy + 1) % 100:02d}-000001"
        for y in (fy, fy - 1, fy - 2):
            for key, val in by_year[y].items():
                concept = revenue_concept if key == "revenue" else key
                if concept == (
                    "GrossProfit" if ticker in NO_GROSS_PROFIT else "CostOfGoodsAndServicesSold"
                ):
                    continue
                instant = concept in instants
                if instant and y < fy - 1:
                    continue
                # SEC puts the frame on one fact per period: here the latest filing.
                last_filing = min(y + (1 if instant else 2), YEARS[-1])
                latest = fy == last_filing
                fact = {
                    "end": f"{y}-12-31",
                    "val": round(val),
                    "accn": accn,
                    "fy": fy,
                    "fp": "FY",
                    "form": "10-K",
                    "filed": filed,
                }
                if not instant:
                    fact["start"] = f"{y}-01-01"
                if latest:
                    fact["frame"] = f"CY{y}Q4I" if instant else f"CY{y}"
                facts.setdefault(concept, []).append(fact)
    # A quarterly fact that must be filtered out.
    facts[revenue_concept].append(
        {
            "start": "2025-01-01",
            "end": "2025-03-31",
            "val": 1,
            "accn": "q",
            "fy": 2025,
            "fp": "Q1",
            "form": "10-Q",
            "filed": "2025-05-01",
            "frame": "CY2025Q1",
        }
    )
    us_gaap = {c: {"label": c, "units": {"USD": v}} for c, v in facts.items()}
    us_gaap["EarningsPerShareBasic"] = {
        "units": {"USD/shares": [{"end": "2025-12-31", "val": 1.0, "form": "10-K"}]}
    }
    return {"cik": cik, "entityName": name, "facts": {"us-gaap": us_gaap}}


def main(out_dir: Path) -> None:
    out = out_dir / "companyfacts"
    out.mkdir(parents=True, exist_ok=True)
    for c in load_companies():
        path = out / f"CIK{c.cik10}.json"
        path.write_text(json.dumps(company_doc(c.cik, c.name, c.ticker, c.cik), indent=1))
    print(f"wrote synthetic sample data to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/sample"))
