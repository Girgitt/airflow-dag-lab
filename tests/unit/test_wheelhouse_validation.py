from __future__ import annotations

import subprocess

from pathlib import Path


SCRIPT = Path("scripts/validate_wheelhouse.sh")


def write_lock_file(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "pandas==2.2.3",
                "openpyxl==3.1.5",
                "python-dateutil==2.9.0.post0",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def test_validate_wheelhouse_accepts_strict_cp311_linux_set(tmp_path):
    wheelhouse = tmp_path / "wheelhouse"
    wheelhouse.mkdir()
    lock_file = tmp_path / "requirements.lock"
    write_lock_file(lock_file)

    for filename in [
        "pandas-2.2.3-cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "openpyxl-3.1.5-py2.py3-none-any.whl",
        "python_dateutil-2.9.0.post0-py2.py3-none-any.whl",
    ]:
        (wheelhouse / filename).touch()

    result = subprocess.run(
        ["bash", str(SCRIPT), str(wheelhouse), str(lock_file)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "wheelhouse validation ok" in result.stdout


def test_validate_wheelhouse_rejects_cp312_binary_wheel(tmp_path):
    wheelhouse = tmp_path / "wheelhouse"
    wheelhouse.mkdir()
    lock_file = tmp_path / "requirements.lock"
    write_lock_file(lock_file)

    for filename in [
        "pandas-2.2.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "openpyxl-3.1.5-py2.py3-none-any.whl",
        "python_dateutil-2.9.0.post0-py2.py3-none-any.whl",
    ]:
        (wheelhouse / filename).touch()

    result = subprocess.run(
        ["bash", str(SCRIPT), str(wheelhouse), str(lock_file)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "binary wheel must target cp311" in result.stderr
