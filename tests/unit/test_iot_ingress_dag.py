from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

DAG_FILE = Path("dags/iot_ingress_dag.py")


class FakeTaskNamespace:
    def __init__(self) -> None:
        self.decorated: list[tuple[str, str]] = []

    def __call__(self, func=None, **_kwargs):
        return self._decorate("task", func)

    def virtualenv(self, **_kwargs):
        return lambda func: self._decorate("virtualenv", func)

    def external_python(self, **_kwargs):
        return lambda func: self._decorate("external_python", func)

    def _decorate(self, kind: str, func):
        self.decorated.append((kind, func.__name__))

        def wrapper(*args, **kwargs):
            return {
                "kind": kind,
                "task": func.__name__,
                "args": args,
                "kwargs": kwargs,
            }

        return wrapper


class FakeDagDecorator:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def __call__(self, **dag_kwargs):
        def decorate(func):
            def wrapper(*args, **kwargs):
                self.calls.append(
                    {"dag_id": dag_kwargs["dag_id"], "tags": dag_kwargs.get("tags", [])}
                )
                func(*args, **kwargs)
                return {"dag_id": dag_kwargs["dag_id"], "tags": dag_kwargs.get("tags", [])}

            return wrapper

        return decorate


def import_dag_module(monkeypatch: pytest.MonkeyPatch, runtime_mode: str | None = None):
    if runtime_mode is None:
        monkeypatch.delenv("IOT_INGRESS_RUNTIME_MODE", raising=False)
    else:
        monkeypatch.setenv("IOT_INGRESS_RUNTIME_MODE", runtime_mode)

    fake_task = FakeTaskNamespace()
    fake_dag = FakeDagDecorator()

    airflow_sdk = ModuleType("airflow.sdk")
    airflow_sdk.dag = fake_dag
    airflow_sdk.task = fake_task
    airflow_sdk.get_current_context = lambda: {
        "data_interval_start": "2026-01-01T00:00:00+00:00",
        "data_interval_end": "2026-01-01T01:00:00+00:00",
    }

    airflow_mod = ModuleType("airflow")
    airflow_mod.sdk = airflow_sdk

    monkeypatch.setitem(sys.modules, "airflow", airflow_mod)
    monkeypatch.setitem(sys.modules, "airflow.sdk", airflow_sdk)

    module_name = f"test_iot_ingress_dag_{runtime_mode or 'default'}"
    spec = importlib.util.spec_from_file_location(module_name, DAG_FILE)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module, fake_dag.calls, fake_task.decorated


def test_import_defines_both_dags(monkeypatch: pytest.MonkeyPatch):
    module, dag_calls, _decorated = import_dag_module(monkeypatch)

    assert callable(module.iot_ingress_dev)
    assert callable(module.iot_ingress)
    assert [call["dag_id"] for call in dag_calls] == ["iot_ingress_dev", "iot_ingress"]


def test_dev_always_uses_virtualenv(monkeypatch: pytest.MonkeyPatch):
    _module, _dag_calls, decorated = import_dag_module(monkeypatch, runtime_mode="external")

    assert decorated.count(("virtualenv", "build_transform_plan_callable")) == 1


def test_prod_defaults_to_virtualenv(monkeypatch: pytest.MonkeyPatch):
    _module, _dag_calls, decorated = import_dag_module(monkeypatch)

    assert decorated.count(("virtualenv", "build_transform_plan_callable")) == 2
    assert ("external_python", "build_transform_plan_callable") not in decorated


def test_prod_switches_to_external_python(monkeypatch: pytest.MonkeyPatch):
    _module, _dag_calls, decorated = import_dag_module(monkeypatch, runtime_mode="external")

    assert decorated.count(("external_python", "build_transform_plan_callable")) == 1


def test_invalid_runtime_mode_raises_clear_error(monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(ValueError, match="IOT_INGRESS_RUNTIME_MODE must be one of"):
        import_dag_module(monkeypatch, runtime_mode="bad-mode")
