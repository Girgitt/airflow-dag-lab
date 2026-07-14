from __future__ import annotations

import os

from datetime import datetime, timezone
from airflow.sdk import dag, get_current_context, task

from dag_lib.shared.repo_paths import (
    external_python_path,
    repo_root_path,
    requirements_text,
    runtime_mode,
    virtualenv_cache_path,
    wheelhouse_path,
)

PIPELINE = "excel_ingress"
PLATFORM_TAG = os.environ.get("EXCEL_INGRESS_PLATFORM_TAG", "linux-x86_64-cp311")
COMMON_DAG_ARGS = {
    "schedule": "@daily",
    "start_date": datetime(2026, 1, 1, tzinfo=timezone.utc),
    "catchup": False,
}


def parse_workbook_callable(parse_request: dict) -> dict:
    from dag_lib.business_runtime.excel_ingress.parse_workbook import parse_workbook

    return parse_workbook(parse_request)


def _virtualenv_parse_task():
    return task.virtualenv(
        requirements=requirements_text(PIPELINE, "py311", locked=True),
        index_urls=[],
        pip_install_options=[
            f"--find-links={wheelhouse_path(PLATFORM_TAG, name=PIPELINE)}",
            "--no-cache-dir",
        ],
        system_site_packages=False,
        venv_cache_path=str(virtualenv_cache_path()),
        expect_airflow=False,
        env_vars={"PYTHONPATH": str(repo_root_path())},
    )(parse_workbook_callable)


def _prod_parse_task():
    if runtime_mode(PIPELINE) == "external":
        return task.external_python(
            python=external_python_path(PIPELINE),
            expect_airflow=False,
            env_vars={"PYTHONPATH": str(repo_root_path())},
        )(parse_workbook_callable)
    return _virtualenv_parse_task()


def _wire_pipeline(resolve_parse_request_task, parse_workbook_task, load_normalized_rows_task) -> None:
    parse_request = resolve_parse_request_task()
    manifest = parse_workbook_task(parse_request)
    load_normalized_rows_task(manifest)


@dag(
    dag_id="excel_ingress_dev",
    tags=["training", "elt", "excel", "dev", "virtualenv"],
    **COMMON_DAG_ARGS,
)
def excel_ingress_dev():
    @task
    def resolve_parse_request_task() -> dict:
        from dag_lib.airflow_runtime.excel_ingress_fs import build_parse_request

        context = get_current_context()
        return build_parse_request(context["run_id"])

    parse_workbook_task = _virtualenv_parse_task()

    @task
    def load_normalized_rows_task(manifest: dict) -> dict:
        from dag_lib.airflow_runtime.excel_ingress_fs import consume_manifest

        return consume_manifest(manifest)

    _wire_pipeline(resolve_parse_request_task, parse_workbook_task, load_normalized_rows_task)


@dag(dag_id="excel_ingress", tags=["training", "elt", "excel", "prod"], **COMMON_DAG_ARGS)
def excel_ingress():
    @task
    def resolve_parse_request_task() -> dict:
        from dag_lib.airflow_runtime.excel_ingress_fs import build_parse_request

        context = get_current_context()
        return build_parse_request(context["run_id"])

    parse_workbook_task = _prod_parse_task()

    @task
    def load_normalized_rows_task(manifest: dict) -> dict:
        from dag_lib.airflow_runtime.excel_ingress_fs import consume_manifest

        return consume_manifest(manifest)

    _wire_pipeline(resolve_parse_request_task, parse_workbook_task, load_normalized_rows_task)


excel_ingress_dev()
excel_ingress()
