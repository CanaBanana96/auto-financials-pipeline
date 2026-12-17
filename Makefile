PY ?= .venv/bin/python
DBT = .venv/bin/dbt --no-send-anonymous-usage-stats
DBT_ARGS = --project-dir dbt --profiles-dir dbt

.PHONY: install sample demo extract load dbt quality test lint tf-check airflow

install:            ## create venv and install everything
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"
	.venv/bin/pip install "apache-airflow==3.4.1" --constraint \
	  "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.13.txt"

sample:             ## write synthetic data to data/sample
	$(PY) scripts/make_sample_data.py data/sample

demo: sample        ## full pipeline on synthetic data, no network needed
	RAW_DATA_DIR=data/sample $(PY) -m auto_pipeline load
	$(DBT) build $(DBT_ARGS)
	$(PY) -m auto_pipeline quality

extract:            ## live pull from SEC (needs SEC_USER_AGENT)
	$(PY) -m auto_pipeline extract

load:
	$(PY) -m auto_pipeline load

dbt:
	$(DBT) build $(DBT_ARGS)

quality:
	$(PY) -m auto_pipeline quality

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check . && .venv/bin/ruff format --check .

tf-check:
	terraform -chdir=terraform fmt -check -recursive
	terraform -chdir=terraform init -backend=false -input=false
	terraform -chdir=terraform validate

airflow:            ## run Airflow locally at http://localhost:8080
	AIRFLOW_HOME=$(PWD)/.airflow AIRFLOW__CORE__DAGS_FOLDER=$(PWD)/dags \
	AIRFLOW__CORE__LOAD_EXAMPLES=False .venv/bin/airflow standalone
