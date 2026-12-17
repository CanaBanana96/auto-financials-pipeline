import pytest

pytest.importorskip("airflow")

from airflow.dag_processing.dagbag import DagBag  # noqa: E402


@pytest.fixture(scope="module")
def dagbag():
    return DagBag(dag_folder="dags")


def test_dag_imports_without_errors(dagbag):
    assert dagbag.import_errors == {}


def test_dag_shape(dagbag):
    dag = dagbag.dags["sec_auto_financials"]
    assert dag is not None
    assert set(dag.task_ids) == {
        "list_companies",
        "extract",
        "load",
        "dbt_build",
        "quality_checks",
    }
    assert dag.catchup is False
    assert dag.max_active_runs == 1


def test_task_order(dagbag):
    dag = dagbag.dags["sec_auto_financials"]
    downstream = {t.task_id: set(t.downstream_task_ids) for t in dag.tasks}
    assert downstream["list_companies"] == {"extract"}
    assert downstream["extract"] == {"load"}
    assert downstream["load"] == {"dbt_build"}
    assert downstream["dbt_build"] == {"quality_checks"}


def test_retries_configured(dagbag):
    dag = dagbag.dags["sec_auto_financials"]
    assert all(t.retries >= 2 for t in dag.tasks)
