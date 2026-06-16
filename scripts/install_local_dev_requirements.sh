#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$ROOT/.venv"
PYTHON_BIN="$VENV_DIR/bin/python"
PIP_BIN="$VENV_DIR/bin/pip"
WHEELHOUSE="$ROOT/pip-offline-modules_linux-x86_64-cp311"
RUNTIME_REQ="$ROOT/requirements/requirements_iot_ingress_posix-py311.txt"
DEV_REQ="$ROOT/requirements/requirements_dev_posix-py311.txt"

if [[ ! -x "$PYTHON_BIN" ]]; then
  echo "Missing local venv at $VENV_DIR"
  echo "Create it first with: scripts/create_local_venv.sh <python-command>"
  exit 1
fi

if [[ ! -d "$WHEELHOUSE" ]]; then
  echo "Missing wheelhouse at $WHEELHOUSE"
  echo "Prepare it first with: scripts/download_iot_wheelhouse.sh"
  exit 1
fi

"$PIP_BIN" install \
  --no-index \
  --find-links "$WHEELHOUSE" \
  -r "$RUNTIME_REQ" \
  -r "$DEV_REQ"

"$PIP_BIN" install \
  --no-build-isolation \
  -e "$ROOT"

echo "Local development dependencies installed into $VENV_DIR"
echo "Next steps:"
echo "  . .venv/bin/activate"
echo "  pytest"
