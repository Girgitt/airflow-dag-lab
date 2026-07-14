#!/usr/bin/env bash
set -euo pipefail

ROOT="${AIRFLOW_DAG_BUNDLE_ROOT:-/opt/airflow/dag_bundle}"
LOCK_REQ="$ROOT/requirements/requirements_excel_ingress_lock_posix-py311.txt"
WHEELHOUSE="$ROOT/pip-offline-modules_excel_ingress_linux-x86_64-cp311"
PROJECT_PYTHONPATH="$ROOT"
BASE="${AIRFLOW_TASK_VENV_BASE:-/opt/airflow/task-venvs}/excel_ingress"
DEST="$BASE/prod"
TMP="$BASE/prod.tmp.$$"
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$ROOT/scripts/validate_wheelhouse.sh" "$WHEELHOUSE" "$LOCK_REQ"

mkdir -p "$BASE"
rm -rf "$TMP"
"$PYTHON_BIN" -m venv "$TMP"
"$TMP/bin/pip" install --upgrade pip
"$TMP/bin/pip" install \
  --no-index \
  --find-links "$WHEELHOUSE" \
  -r "$LOCK_REQ"

PYTHONPATH="$PROJECT_PYTHONPATH" "$TMP/bin/python" - <<'PYCHECK'
from pathlib import Path
from tempfile import TemporaryDirectory

from dag_lib.business_runtime.excel_ingress.parse_workbook import parse_workbook

sample_workbook = Path("/opt/airflow/dag_bundle/tests/fixtures/excel_ingress/basic/orders.xlsx")

with TemporaryDirectory() as tmp_dir:
    manifest = parse_workbook(
        {
            "workbook_path": str(sample_workbook),
            "normalized_output_path": str(Path(tmp_dir) / "normalized_orders.jsonl"),
            "sheet_name": "orders",
            "required_columns": ["order_id", "customer_id", "order_date", "amount"],
        }
    )
    assert manifest["rows_written"] == 3
    assert Path(manifest["normalized_output_path"]).exists()

print("external excel_ingress venv smoke test ok")
PYCHECK

rm -rf "$DEST"
mv "$TMP" "$DEST"
echo "External venv ready: $DEST"
