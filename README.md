# Auto Financials Pipeline

[![CI](https://github.com/CanaBanana96/auto-financials-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/CanaBanana96/auto-financials-pipeline/actions/workflows/ci.yml)

A batch data pipeline that pulls annual financial statements for ten US auto
companies from the SEC, loads them into a warehouse, models them with dbt, and
runs on a schedule with Airflow. It has been run end to end on DuckDB. Terraform
code for a BigQuery cloud target and its access controls is included and validated
in CI, but has not been applied yet.

**Companies:** Tesla, General Motors, Ford, Rivian, Lucid, Aptiv, BorgWarner,
Autoliv, Harley-Davidson, Carvana (the same set as my
[10-K Analyst](https://github.com/CanaBanana96/10-K-Analyst-Application) project).

**Stack:** Python 3.13 · Apache Airflow 3 · dbt Core · DuckDB · Terraform (BigQuery target, not yet applied) · pytest · GitHub Actions

**Latest run on real SEC data:** Airflow DAG succeeded, dbt 28 passed and 1 warning, quality checks passed.
See [docs/demo-results.md](docs/demo-results.md) for the FY2025 KPIs and what the real data uncovered.

## Architecture

```mermaid
flowchart LR
    SEC[SEC XBRL<br/>company facts API] -->|extract<br/>1 mapped task per company| RAW[(raw JSON<br/>landing folder)]
    RAW -->|load<br/>idempotent per company| WH[(Warehouse: raw.sec_facts<br/>DuckDB or BigQuery)]
    WH --> STG[dbt staging<br/>stg_sec__facts]
    STG --> INT[dbt intermediate<br/>int_annual_metrics]
    INT --> MART[dbt marts<br/>dim_company<br/>fct_annual_financials<br/>mart_company_kpis]
    MART --> QC[quality checks]
    TF[Terraform<br/>BigQuery config, not yet applied] -.defines.-> WH
    AF[Airflow DAG<br/>daily 06:00] -.orchestrates.-> SEC
```

The Airflow DAG `sec_auto_financials` runs:

```
list_companies >> extract (x10, mapped) >> load >> dbt_build >> quality_checks
```

## Data model

| Model | Grain | What it holds |
|---|---|---|
| `stg_sec__facts` | one reported fact | typed columns, calendar year parsed from SEC's `frame` |
| `int_annual_metrics` | company, year, metric | one value per metric after de-duplication and concept priority |
| `dim_company` | company | ticker, name, segment (EV maker, legacy automaker, supplier, retail) |
| `fct_annual_financials` | company, year | revenue, gross profit, operating and net income, R&D, cash flow, capex, assets, liabilities, cash |
| `mart_company_kpis` | company, year | YoY revenue growth, gross/operating/net margin, R&D intensity, free cash flow, leverage, revenue rank within segment |

Example question the marts answer: *how do EV makers' gross margins compare with
legacy automakers' over the last three years?*

```sql
select segment, fiscal_year, avg(gross_margin) as avg_gross_margin
from analytics.mart_company_kpis
where fiscal_year >= 2023
group by 1, 2
order by 1, 2;
```

## Design decisions

- **Idempotent loads.** Each load deletes and re-inserts the rows for the companies
  it loads, inside one transaction. Re-running a day, or back-filling one company,
  never creates duplicates (covered by tests).
- **De-duplicating SEC facts.** Every 10-K repeats the two prior years, so the same
  number appears in several filings. SEC tags exactly one copy with a `frame`
  (`CY2024` for annual amounts, `CY2024Q4I` for year-end balances), and the
  staging model uses it to keep one value per period.
- **Real data drives the mappings.** The first real run surfaced a float precision bug,
  missing tags and an outlier that synthetic data didn't. Details are in
  [docs/demo-results.md](docs/demo-results.md).
- **Concept priority.** Companies tag revenue differently (`Revenues` vs
  `RevenueFromContractWithCustomerExcludingAssessedTax`). The `concept_map` seed
  maps XBRL concepts to metrics with a priority, so adding a metric is a CSV edit,
  not a code change. Python and dbt both read the same seeds.
- **Written for two warehouses.** Models use dbt's cross-database macros and a
  `safe_divide` macro so the same SQL can target BigQuery with `DBT_TARGET=bigquery`.
  Only the DuckDB target has been run so far.
- **Polite, resilient extraction.** The SEC client throttles to under 10 requests
  per second, sends the required User-Agent, retries 429 and 5xx with exponential
  backoff, and writes files atomically so a crash never leaves a half-written file.
- **Least-privilege infrastructure as code.** The Terraform config defines a service
  account that can edit only the `raw` and `analytics` datasets and run query jobs,
  nothing else (validated, not yet applied).

## Tests

| Layer | What is tested |
|---|---|
| pytest: SEC client | User-Agent and URL, retry on 429/503, no retry on 404, CIK mismatch guard, atomic writes |
| pytest: load | only annual USD mapped facts kept, idempotent reloads, partial reload leaves other companies untouched |
| pytest: Airflow | DAG imports cleanly, task list and order, retries, no catchup |
| pytest: end to end | load, `dbt build` and quality checks on synthetic data in a temp warehouse, incl. derived gross profit |
| dbt data tests | uniqueness of each model's grain, not-null keys, relationships, non-negative revenue, impossible margins (error), extreme negative margins (warning), every company has recent revenue |
| dbt unit tests | margin, growth, free cash flow and divide-by-zero logic in `mart_company_kpis`; gross profit fallback in `fct_annual_financials` |
| Terraform | `fmt` and `validate` in CI |

CI (GitHub Actions) runs all of it on every push with synthetic data, so it needs
no network access to the SEC and no cloud credentials.

## Run it locally

```bash
make install                # venv + Python deps + Airflow
make demo                   # synthetic data -> DuckDB -> dbt build -> quality checks
make test                   # pytest (unit, DAG, end to end)
```

With real SEC data:

```bash
cp .env.example .env        # set SEC_USER_AGENT to your name and email
set -a; source .env; set +a
make extract load dbt quality
```

Run the DAG in Airflow (UI at http://localhost:8080, login printed in the terminal):

```bash
set -a; source .env; set +a
make airflow
```

## Deploy the BigQuery target with Terraform (not yet run)

These steps have not been run yet. They are written for the free [BigQuery sandbox](https://cloud.google.com/bigquery/docs/sandbox)
(no billing account; sandbox tables expire after 60 days).

```bash
gcloud auth application-default login
cd terraform
cp terraform.tfvars.example terraform.tfvars   # set project_id
terraform init && terraform plan && terraform apply

cd ..
pip install -e ".[bigquery]"
export DBT_TARGET=bigquery GCP_PROJECT_ID=your-project-id
make extract load dbt
```

The Airflow DAG is written to switch to BigQuery when `DBT_TARGET=bigquery` (untested).

## Project layout

```
dags/                    Airflow DAG
src/auto_pipeline/       extract, load, quality checks, SEC client, CLI
dbt/                     dbt project: seeds, staging, intermediate, marts, tests, macros
terraform/               BigQuery datasets, service account, IAM, optional GCS landing bucket
scripts/                 synthetic sample data generator
tests/                   pytest suite
.github/workflows/ci.yml CI
```

## Limitations and next steps

- Terraform is validated in CI but has not been applied, and the BigQuery target
  has not been run yet.
- GM tags no gross profit or cost of sales, so its gross margin is empty. Gross profit is
  derived from revenue minus cost of revenue for companies that don't tag it.

- Years are calendar-aligned through SEC frames, so companies with non-calendar
  fiscal years map to the calendar year their fiscal year mostly covers.
- Next: incremental dbt models keyed on filing date, dbt source freshness in the
  DAG, Workload Identity Federation for CI instead of keys, and swapping the custom
  extractor for a managed connector (Fivetran or Airbyte) to compare the two.

## Data source

[SEC EDGAR XBRL company facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces).
Public data; please follow the SEC's fair access rules (User-Agent, at most 10 requests per second).
