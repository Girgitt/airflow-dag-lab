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


def requirements_path(name: str, py_tag: str = "py311", locked: bool = False) -> Path:
    lock_suffix = "_lock" if locked else ""
    return existing_repo_path(f"requirements/requirements_{name}{lock_suffix}_posix-{py_tag}.txt")


def requirements_text(name: str, py_tag: str = "py311", locked: bool = False) -> str:
    return requirements_path(name, py_tag, locked=locked).read_text(encoding="utf-8")


def wheelhouse_path(platform_tag: str = "linux-x86_64-cp311", name: str | None = None) -> Path:
    prefix = f"pip-offline-modules_{name}_{platform_tag}" if name else f"pip-offline-modules_{platform_tag}"
    return existing_repo_path(prefix)


def virtualenv_cache_path() -> Path:
    return Path(os.environ.get("AIRFLOW_VIRTUALENV_CACHE", "/opt/airflow/venv-cache"))


def runtime_mode_env_var(name: str) -> str:
    return f"{name.upper()}_RUNTIME_MODE"


def external_python_env_var(name: str) -> str:
    return f"{name.upper()}_EXTERNAL_PYTHON"


def external_python_path(name: str = "iot_ingress") -> str:
    return os.environ.get(
        external_python_env_var(name),
        f"/opt/airflow/task-venvs/{name}/prod/bin/python",
    )


def runtime_mode(name: str = "iot_ingress") -> str:
    env_var = runtime_mode_env_var(name)
    mode = os.environ.get(env_var, "virtualenv").lower()
    if mode not in VALID_RUNTIME_MODES:
        raise ValueError(f"{env_var} must be one of: " + ", ".join(sorted(VALID_RUNTIME_MODES)))
    return mode
