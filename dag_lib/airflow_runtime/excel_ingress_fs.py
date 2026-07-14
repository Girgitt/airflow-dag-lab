from __future__ import annotations

import json
import re

from pathlib import Path

from dag_lib.shared.repo_paths import existing_repo_path, repo_path


DEFAULT_REQUIRED_COLUMNS = ["order_id", "customer_id", "order_date", "amount"]


def sample_workbook_path() -> Path:
    return existing_repo_path("tests/fixtures/excel_ingress/basic/orders.xlsx")


def artifact_root_path() -> Path:
    path = repo_path(".local/excel_ingress_artifacts")
    path.mkdir(parents=True, exist_ok=True)
    return path


def build_parse_request(run_id: str) -> dict:
    safe_run_id = re.sub(r"[^A-Za-z0-9_.-]+", "-", run_id).strip("-") or "manual"
    output_path = artifact_root_path() / f"{safe_run_id}_normalized_orders.jsonl"
    return {
        "workbook_path": str(sample_workbook_path()),
        "normalized_output_path": str(output_path),
        "sheet_name": "orders",
        "required_columns": DEFAULT_REQUIRED_COLUMNS,
    }


def consume_manifest(manifest: dict) -> dict:
    output_path = Path(manifest["normalized_output_path"])
    if not output_path.exists():
        raise FileNotFoundError(f"normalized artifact not found: {output_path}")

    rows_loaded = 0
    preview_order_id: str | None = None
    with output_path.open(encoding="utf-8") as handle:
        for line in handle:
            rows_loaded += 1
            if preview_order_id is None:
                preview_order_id = json.loads(line)["order_id"]

    if rows_loaded != manifest["rows_written"]:
        raise ValueError(
            f"manifest rows_written={manifest['rows_written']} does not match artifact rows={rows_loaded}"
        )

    return {
        "rows_loaded": rows_loaded,
        "preview_order_id": preview_order_id,
        "normalized_output_path": str(output_path),
        "artifact_format": manifest["artifact_format"],
    }
