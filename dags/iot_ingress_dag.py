from __future__ import annotations

import os
from collections.abc import Callable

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

PIPELINE = "iot_ingress"
PLATFORM_TAG = os.environ.get("IOT_INGRESS_PLATFORM_TAG", "linux-x86_64-cp311")
COMMON_DAG_ARGS = {
    "schedule": "@hourly",
    "start_date": datetime(2026, 1, 1, tzinfo=timezone.utc),
    "catchup": False,
}


def build_transform_plan_callable(stage_summary: dict) -> dict:
    """Callable executed in isolated Python. No airflow.* imports here."""
    from dag_lib.business_runtime.iot_ingress.transform_plan import build_transform_plan

    return build_transform_plan(stage_summary)


def _virtualenv_transform_task(python_callable: Callable[[dict], dict]):
    return task.virtualenv(
        requirements=requirements_text(PIPELINE, "py311"),
        index_urls=[],
        pip_install_options=[
            f"--find-links={wheelhouse_path(PLATFORM_TAG)}",
            "--no-cache-dir",
        ],
        system_site_packages=False,
        venv_cache_path=str(virtualenv_cache_path()),
        expect_airflow=False,
        env_vars={"PYTHONPATH": str(repo_root_path())},
    )(python_callable)


def _prod_transform_task(python_callable: Callable[[dict], dict]):
    mode = runtime_mode()
    if mode == "external":
        return task.external_python(
            python=external_python_path(),
            expect_airflow=False,
            env_vars={"PYTHONPATH": str(repo_root_path())},
        )(python_callable)
    return _virtualenv_transform_task(python_callable)


def _wire_pipeline(
    setup_task: Callable[[], dict],
    load_task: Callable[[dict], dict],
    transform_task: Callable[[dict], dict],
    apply_task: Callable[[dict], dict],
) -> None:
    setup_result = setup_task()
    stage_summary = load_task(setup_result)
    transform_plan = transform_task(stage_summary)
    apply_task(transform_plan)


@dag(dag_id="iot_ingress_dev", tags=["training", "elt", "dev", "virtualenv"], **COMMON_DAG_ARGS)
def iot_ingress_dev():
    @task
    def setup_demo_data_task() -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import setup_demo_data

        return setup_demo_data()

    @task
    def load_source_to_stage_task(_setup_result: dict) -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import load_source_to_stage

        context = get_current_context()
        window_start = context["data_interval_start"]
        window_end = context["data_interval_end"]
        return load_source_to_stage(str(window_start), str(window_end))

    build_transform_plan_task = _virtualenv_transform_task(build_transform_plan_callable)

    @task
    def apply_transform_task(plan: dict) -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import apply_transform_plan

        return apply_transform_plan(plan)

    _wire_pipeline(
        setup_demo_data_task,
        load_source_to_stage_task,
        build_transform_plan_task,
        apply_transform_task,
    )


@dag(dag_id="iot_ingress", tags=["training", "elt", "prod"], **COMMON_DAG_ARGS)
def iot_ingress():
    @task
    def setup_demo_data_task() -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import setup_demo_data

        return setup_demo_data()

    @task
    def load_source_to_stage_task(_setup_result: dict) -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import load_source_to_stage

        context = get_current_context()
        window_start = context["data_interval_start"]
        window_end = context["data_interval_end"]
        return load_source_to_stage(str(window_start), str(window_end))

    build_transform_plan_task = _prod_transform_task(build_transform_plan_callable)

    @task
    def apply_transform_task(plan: dict) -> dict:
        from dag_lib.airflow_runtime.iot_ingress_db import apply_transform_plan

        return apply_transform_plan(plan)

    _wire_pipeline(
        setup_demo_data_task,
        load_source_to_stage_task,
        build_transform_plan_task,
        apply_transform_task,
    )


iot_ingress_dev()
iot_ingress()
