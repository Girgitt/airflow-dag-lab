#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_REQ="$ROOT/requirements/requirements_iot_ingress_posix-py311.txt"
DEV_REQ="$ROOT/requirements/requirements_dev_posix-py311.txt"
WHEELHOUSE="$ROOT/pip-offline-modules_linux-x86_64-cp311"
PYTHON_BIN="${PYTHON_BIN:-python3}"

mkdir -p "$WHEELHOUSE"
"$PYTHON_BIN" -m pip download \
  --only-binary=:all: \
  --dest "$WHEELHOUSE" \
  -r "$RUNTIME_REQ" \
  -r "$DEV_REQ"

echo "Wheelhouse ready for local dev and isolated business runtime: $WHEELHOUSE"
