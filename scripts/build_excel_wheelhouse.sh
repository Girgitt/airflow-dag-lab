#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK_REQ="$ROOT/requirements/requirements_excel_ingress_lock_posix-py311.txt"
WHEELHOUSE="$ROOT/pip-offline-modules_excel_ingress_linux-x86_64-cp311"
PYTHON_BIN="${PYTHON_BIN:-python3}"

mkdir -p "$WHEELHOUSE"
rm -f "$WHEELHOUSE"/*.whl

"$PYTHON_BIN" -m pip download \
  --only-binary=:all: \
  --implementation cp \
  --python-version 3.11 \
  --abi cp311 \
  --platform manylinux2014_x86_64 \
  --dest "$WHEELHOUSE" \
  -r "$LOCK_REQ"

"$ROOT/scripts/validate_wheelhouse.sh" "$WHEELHOUSE" "$LOCK_REQ"
echo "Strict excel_ingress wheelhouse ready: $WHEELHOUSE"
