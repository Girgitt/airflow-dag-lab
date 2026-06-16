from __future__ import annotations

import os
from pathlib import Path


VALID_RUNTIME_MODES = {"virtualenv", "external"}


def find_repo_root(start_file: str | Path) -> Path:
    start = Path(start_file).resolve()
    current = start if start.is_dir() else start.parent

    for candidate in [current, *current.parents]:
        if (candidate / "pyproject.toml").exists() and (candidate / "dags").exists():
            return candidate
        if (candidate / "requirements").exists() and (candidate / "dags").exists():
            return candidate

    raise RuntimeError(f"Cannot find repository root starting from {start}")


REPO_ROOT = find_repo_root(__file__)


def repo_root_path() -> Path:
    return REPO_ROOT


def repo_path(relative: str) -> Path:
    return REPO_ROOT / relative


def existing_repo_path(relative: str) -> Path:
    path = repo_path(relative)
    if not path.exists():
        raise FileNotFoundError(f"Missing repo-relative path: {relative}; resolved as {path}")
    return path


def requirements_path(name: str, py_tag: str = "py311") -> Path:
    return existing_repo_path(f"requirements/requirements_{name}_posix-{py_tag}.txt")


def requirements_text(name: str, py_tag: str = "py311") -> str:
    return requirements_path(name, py_tag).read_text(encoding="utf-8")


def wheelhouse_path(platform_tag: str = "linux-x86_64-cp311") -> Path:
    return existing_repo_path(f"pip-offline-modules_{platform_tag}")


def virtualenv_cache_path() -> Path:
    return Path(os.environ.get("AIRFLOW_VIRTUALENV_CACHE", "/opt/airflow/venv-cache"))


def external_python_path() -> str:
    return os.environ.get(
        "IOT_INGRESS_EXTERNAL_PYTHON",
        "/opt/airflow/task-venvs/iot_ingress/prod/bin/python",
    )


def runtime_mode() -> str:
    mode = os.environ.get("IOT_INGRESS_RUNTIME_MODE", "virtualenv").lower()
    if mode not in VALID_RUNTIME_MODES:
        raise ValueError(
            "IOT_INGRESS_RUNTIME_MODE must be one of: " + ", ".join(sorted(VALID_RUNTIME_MODES))
        )
    return mode
