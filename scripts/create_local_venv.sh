#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <python-command>"
  echo "Example: $0 python3.11"
  exit 1
fi

PYTHON_BIN="$1"
VENV_DIR="$ROOT/.venv"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python interpreter not found in PATH: $PYTHON_BIN"
  exit 1
fi

if [[ -e "$VENV_DIR" ]]; then
  echo "Refusing to overwrite existing venv: $VENV_DIR"
  echo "Remove it manually if you really want to recreate it."
  exit 1
fi

"$PYTHON_BIN" -m venv "$VENV_DIR"

echo "Local development venv created: $VENV_DIR"
echo "Next step:"
echo "  scripts/install_local_dev_requirements.sh"
