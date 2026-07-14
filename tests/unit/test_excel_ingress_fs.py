from __future__ import annotations

import json

from pathlib import Path

from dag_lib.airflow_runtime.excel_ingress_fs import (
    build_parse_request,
    consume_manifest,
    sample_workbook_path,
)


def test_build_parse_request_uses_repo_fixture_and_small_manifest_path():
    request = build_parse_request("manual__2026-01-01T00:00:00+00:00")

    assert Path(request["workbook_path"]) == sample_workbook_path()
    assert request["normalized_output_path"].endswith("_normalized_orders.jsonl")
    assert request["required_columns"] == ["order_id", "customer_id", "order_date", "amount"]


def test_consume_manifest_reads_artifact_from_disk(tmp_path):
    output_path = tmp_path / "normalized_orders.jsonl"
    output_path.write_text(
        "\n".join(
            [
                json.dumps({"order_id": "ORD-001"}),
                json.dumps({"order_id": "ORD-002"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    summary = consume_manifest(
        {
            "normalized_output_path": str(output_path),
            "rows_written": 2,
            "artifact_format": "jsonl",
        }
    )

    assert summary == {
        "rows_loaded": 2,
        "preview_order_id": "ORD-001",
        "normalized_output_path": str(output_path),
        "artifact_format": "jsonl",
    }
