# Demo run results (Dec 27, 2026)

One full run on **real SEC data** for all 10 companies, on DuckDB.

## What ran

| Step | Result |
|---|---|
| Extract (live SEC XBRL API) | 10 of 10 companies downloaded (36 MB raw JSON) in about 8 seconds |
| Load | 5,131 annual 10-K facts loaded into `raw.sec_facts` |
| Idempotency check | Loading the same files a second time left the row count unchanged |
| `dbt build` | 29 nodes: 28 passed, 1 warning (below), 0 errors |
| Python quality checks | passed |
| Airflow (`airflow dags test`, Airflow 3.4.1) | DAG run **succeeded** in 22.8 s: `list_companies`, 10 mapped `extract` tasks, `load`, `dbt_build`, `quality_checks` |
| pytest | 18 passed (SEC client, load, DAG structure, end-to-end on synthetic data) |
| `terraform validate` | passed |

**Not run:** `terraform plan/apply` and the BigQuery target. Both need a Google Cloud
project and credentials. The Terraform config is validated but has not been applied.

Output: `fct_annual_financials` has 156 company-years (FY2006 to FY2025).

## FY2025 KPIs (from `mart_company_kpis`)

| Ticker | Segment | Revenue ($B) | YoY growth | Gross margin | Operating margin | R&D / revenue | Free cash flow ($B) |
|---|---|---|---|---|---|---|---|
| F | Legacy automaker | 187.3 | 1.2% | 6.8% | -4.9% | 5.0% | 12.47 |
| GM | Legacy automaker | 185.0 | -1.3% | n/a | 1.6% | n/a | 17.56 |
| TSLA | EV maker | 94.8 | -2.9% | 18.0% | 4.6% | 6.8% | 6.22 |
| APTV | Supplier | 20.4 | 3.5% | 19.1% | 5.8% | 5.5% | 1.53 |
| CVNA | Auto retail | 20.3 | 48.6% | 20.6% | 9.3% | n/a | 0.89 |
| BWA | Supplier | 14.3 | 1.6% | 18.7% | 3.7% | 5.0% | 1.18 |
| ALV | Supplier | 10.8 | 4.1% | 19.2% | 10.1% | 3.8% | 0.72 |
| RIVN | EV maker | 5.4 | 8.4% | 2.7% | -66.5% | 31.0% | -2.49 |
| HOG | Motorcycles | 4.5 | -13.8% | 38.7% | 8.6% | n/a | 0.42 |
| LCID | EV maker | 1.4 | 67.6% | -92.8% | -258.7% | 89.5% | -3.80 |

Free cash flow = operating cash flow minus capital expenditure. "n/a" means the company
does not tag that line item in XBRL. These are computed from SEC XBRL tags and can differ
from a company's own adjusted figures.

## What real data caught that the synthetic data didn't

1. **Precision bug.** DuckDB's `FLOAT` is 4 bytes, so billion-dollar values were being
   rounded. Fixed by turning on `duckdb_float_as_double` so these columns are 8-byte doubles.
2. **Missing gross profit.** Ford, Harley-Davidson, Lucid and others never tag `GrossProfit`.
   Added cost-of-revenue concepts and derive gross profit as revenue minus cost of revenue,
   with a `gross_profit_is_derived` flag (52 of 156 rows). A dbt unit test covers this.
3. **Different tags for the same metric.** BorgWarner reports operating cash flow under
   `...ContinuingOperations`, and Ford and Aptiv tag capex as `PaymentsToAcquireProductiveAssets`.
   Each fix was one row in the `concept_map` seed, with no code change.
4. **A real outlier.** Rivian FY2021 had a gross margin of -845% ($55M revenue, -$465M gross
   profit) because production had just started. The margin test was split in two: above 100%
   is an error (impossible), below -500% is a warning for a person to review.

## Known gaps

- GM tags no gross profit or cost of sales line, so its gross margin is empty.
- Ford switched its revenue tag in its FY2025 filing. The priority rule picks
  `RevenueFromContractWithCustomerExcludingAssessedTax` that year, which may not cover exactly
  the same revenue as the `Revenues` total used before.
- Years are calendar-aligned through SEC frames.
