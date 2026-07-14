from __future__ import annotations

import json
import sys

from datetime import date
from types import SimpleNamespace

import pytest

from dag_lib.business_runtime.excel_ingress.parse_workbook import parse_workbook


class FakeDataFrame:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self.columns = list(rows[0].keys()) if rows else []

    def to_dict(self, orient: str) -> list[dict]:
        assert orient == "records"
        return list(self._rows)


def install_fake_pandas(monkeypatch: pytest.MonkeyPatch, rows: list[dict]):
    fake_pandas = SimpleNamespace(
        read_excel=lambda *args, **kwargs: FakeDataFrame(rows),
    )
    monkeypatch.setitem(sys.modules, "pandas", fake_pandas)


def test_parse_workbook_writes_jsonl_manifest_without_base_runtime_pandas(
    monkeypatch: pytest.MonkeyPatch, tmp_path
):
    install_fake_pandas(
        monkeypatch,
        [
            {
                "order_id": "ORD-001",
                "customer_id": "CUST-001",
                "order_date": date(2026, 1, 2),
                "amount": "12.50",
            },
            {
                "order_id": "ORD-002",
                "customer_id": "CUST-002",
                "order_date": "2026-01-03",
                "amount": 19.99,
            },
        ],
    )

    manifest = parse_workbook(
        {
            "workbook_path": "/tmp/orders.xlsx",
            "normalized_output_path": str(tmp_path / "normalized_orders.jsonl"),
        }
    )

    assert manifest == {
        "workbook_path": "/tmp/orders.xlsx",
        "normalized_output_path": str(tmp_path / "normalized_orders.jsonl"),
        "sheet_name": "orders",
        "required_columns": ["order_id", "customer_id", "order_date", "amount"],
        "rows_written": 2,
        "artifact_format": "jsonl",
    }

    lines = (tmp_path / "normalized_orders.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {
            "order_id": "ORD-001",
            "customer_id": "CUST-001",
            "order_date": "2026-01-02",
            "amount": 12.5,
        },
        {
            "order_id": "ORD-002",
            "customer_id": "CUST-002",
            "order_date": "2026-01-03",
            "amount": 19.99,
        },
    ]


def test_parse_workbook_rejects_missing_required_columns(monkeypatch: pytest.MonkeyPatch, tmp_path):
    install_fake_pandas(
        monkeypatch,
        [
            {
                "order_id": "ORD-001",
                "customer_id": "CUST-001",
                "amount": 12.5,
            }
        ],
    )

    with pytest.raises(ValueError, match="missing required columns: order_date"):
        parse_workbook(
            {
                "workbook_path": "/tmp/orders.xlsx",
                "normalized_output_path": str(tmp_path / "normalized_orders.jsonl"),
            }
        )


def test_parse_workbook_rejects_blank_required_values(monkeypatch: pytest.MonkeyPatch, tmp_path):
    install_fake_pandas(
        monkeypatch,
        [
            {
                "order_id": " ",
                "customer_id": "CUST-001",
                "order_date": "2026-01-03",
                "amount": 12.5,
            }
        ],
    )

    with pytest.raises(ValueError, match="row 2 is missing required values: order_id"):
        parse_workbook(
            {
                "workbook_path": "/tmp/orders.xlsx",
                "normalized_output_path": str(tmp_path / "normalized_orders.jsonl"),
            }
        )
