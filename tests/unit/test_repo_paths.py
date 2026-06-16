from dag_lib.shared.repo_paths import (
    external_python_path,
    repo_root_path,
    requirements_path,
    wheelhouse_path,
)


def test_repo_relative_paths_are_resolved_from_current_checkout():
    assert repo_root_path().name == "airflow-dag-lab"
    assert requirements_path("iot_ingress").name == "requirements_iot_ingress_posix-py311.txt"
    assert wheelhouse_path().name == "pip-offline-modules_linux-x86_64-cp311"


def test_external_python_path_has_prod_default(monkeypatch):
    monkeypatch.delenv("IOT_INGRESS_EXTERNAL_PYTHON", raising=False)
    assert external_python_path().endswith("/iot_ingress/prod/bin/python")
