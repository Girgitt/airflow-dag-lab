#!/usr/bin/env bash
set -euo pipefail

# Rebuilds the fixed external runtime used by the prod DAG in external mode.
# Run this only while no task is actively using the external interpreter path.

ROOT="${AIRFLOW_DAG_BUNDLE_ROOT:-/opt/airflow/dag_bundle}"
REQ="$ROOT/requirements/requirements_iot_ingress_posix-py311.txt"
WHEELHOUSE="$ROOT/pip-offline-modules_linux-x86_64-cp311"
PROJECT_PYTHONPATH="$ROOT"
BASE="${AIRFLOW_TASK_VENV_BASE:-/opt/airflow/task-venvs}/iot_ingress"
DEST="$BASE/prod"
TMP="$BASE/prod.tmp.$$"
PYTHON_BIN="${PYTHON_BIN:-python3}"

mkdir -p "$BASE"
rm -rf "$TMP"
"$PYTHON_BIN" -m venv "$TMP"
"$TMP/bin/pip" install --upgrade pip
"$TMP/bin/pip" install \
  --no-index \
  --find-links "$WHEELHOUSE" \
  -r "$REQ"

PYTHONPATH="$PROJECT_PYTHONPATH" "$TMP/bin/python" - <<'PYCHECK'
from dag_lib.business_runtime.iot_ingress.transform_plan import build_transform_plan

result = build_transform_plan({
    "stage_rows_loaded": 2,
    "window_start": "2026-01-01T00:00:00+00:00",
    "window_end": "2026-01-01T01:00:00+00:00",
})
assert result["strategy"] == "sql_in_target_db"
print("external venv smoke test ok")
PYCHECK

rm -rf "$DEST"
mv "$TMP" "$DEST"
echo "External venv ready: $DEST"
