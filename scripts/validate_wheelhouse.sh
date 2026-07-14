#!/usr/bin/env bash
set -euo pipefail

WHEELHOUSE="${1:?usage: validate_wheelhouse.sh <wheelhouse-dir> <lock-file>}"
LOCK_REQ="${2:?usage: validate_wheelhouse.sh <wheelhouse-dir> <lock-file>}"

python3 - "$WHEELHOUSE" "$LOCK_REQ" <<'PY'
from __future__ import annotations

import re
import sys

from pathlib import Path


wheelhouse = Path(sys.argv[1])
lock_file = Path(sys.argv[2])

if not wheelhouse.is_dir():
    raise SystemExit(f"wheelhouse directory not found: {wheelhouse}")
if not lock_file.is_file():
    raise SystemExit(f"lock file not found: {lock_file}")

expected: dict[str, str] = {}
for raw_line in lock_file.read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#"):
        continue
    if "==" not in line:
        raise SystemExit(f"lock file must contain strict pins only, got: {line}")
    name, version = line.split("==", 1)
    expected[name.strip().lower()] = version.strip()

wheel_pattern = re.compile(
    r"^(?P<name>.+)-(?P<version>[^-]+)-(?P<python_tag>[^-]+)-(?P<abi_tag>[^-]+)-(?P<platform_tag>[^-]+)\.whl$"
)

found: dict[str, list[str]] = {}
errors: list[str] = []

for wheel_path in sorted(wheelhouse.glob("*.whl")):
    match = wheel_pattern.match(wheel_path.name)
    if not match:
        errors.append(f"cannot parse wheel filename: {wheel_path.name}")
        continue

    package_name = match.group("name").replace("_", "-").lower()
    version = match.group("version")
    python_tag = match.group("python_tag")
    abi_tag = match.group("abi_tag")
    platform_tag = match.group("platform_tag")

    if package_name not in expected:
        errors.append(f"unexpected wheel present: {wheel_path.name}")
        continue

    if version != expected[package_name]:
        errors.append(
            f"wheel version mismatch for {package_name}: expected {expected[package_name]}, got {version}"
        )

    universal = abi_tag == "none" and platform_tag == "any"
    if not universal:
        if python_tag != "cp311":
            errors.append(f"binary wheel must target cp311, got {wheel_path.name}")
        if "x86_64" not in platform_tag or "linux" not in platform_tag:
            errors.append(f"binary wheel must target Linux x86_64, got {wheel_path.name}")

    found.setdefault(package_name, []).append(wheel_path.name)

for package_name, version in expected.items():
    wheels = found.get(package_name, [])
    if not wheels:
        errors.append(f"missing wheel for locked package: {package_name}=={version}")
    elif len(wheels) > 1:
        errors.append(f"multiple wheels found for {package_name}: {', '.join(wheels)}")

if errors:
    raise SystemExit("wheelhouse validation failed:\n- " + "\n- ".join(errors))

print(f"wheelhouse validation ok: {wheelhouse}")
PY
