from dag_lib.shared.repo_paths import (
    external_python_path,
    repo_root_path,
    requirements_path,
    runtime_mode,
    wheelhouse_path,
)


def test_repo_relative_paths_are_resolved_from_current_checkout():
    assert repo_root_path().name == "airflow-dag-lab"
    assert requirements_path("iot_ingress").name == "requirements_iot_ingress_posix-py311.txt"
    assert wheelhouse_path().name == "pip-offline-modules_linux-x86_64-cp311"


def test_external_python_path_has_prod_default(monkeypatch):
    monkeypatch.delenv("IOT_INGRESS_EXTERNAL_PYTHON", raising=False)
    assert external_python_path().endswith("/iot_ingress/prod/bin/python")


def test_external_python_path_accepts_pipeline_name(monkeypatch):
    monkeypatch.delenv("EXCEL_INGRESS_EXTERNAL_PYTHON", raising=False)
    assert external_python_path("excel_ingress").endswith("/excel_ingress/prod/bin/python")


def test_locked_requirements_and_named_wheelhouse_are_resolved():
    assert (
        requirements_path("excel_ingress", locked=True).name
        == "requirements_excel_ingress_lock_posix-py311.txt"
    )
    assert (
        wheelhouse_path(name="excel_ingress").name
        == "pip-offline-modules_excel_ingress_linux-x86_64-cp311"
    )


def test_runtime_mode_accepts_pipeline_name(monkeypatch):
    monkeypatch.setenv("EXCEL_INGRESS_RUNTIME_MODE", "external")
    assert runtime_mode("excel_ingress") == "external"
