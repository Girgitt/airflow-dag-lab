from __future__ import annotations

import importlib
import json

from datetime import date, datetime
from pathlib import Path
from typing import Any

from dag_lib.business_runtime.excel_ingress.contracts import (
    DEFAULT_REQUIRED_COLUMNS,
    NormalizedOrderRow,
    ParseWorkbookManifest,
    ParseWorkbookRequest,
)


def _import_pandas():
    try:
        return importlib.import_module("pandas")
    except ModuleNotFoundError as exc:  # pragma: no cover - defensive guard for isolated runtime use
        raise RuntimeError(
            "pandas is required only in the isolated excel_ingress business runtime"
        ) from exc


def _is_missing(value: Any) -> bool:
    return value is None or value != value or (isinstance(value, str) and not value.strip())


def _coerce_order_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return datetime.fromisoformat(value).date()
    if hasattr(value, "date"):
        return value.date()
    raise ValueError(f"unsupported order_date value: {value!r}")


def _normalize_row(row_number: int, record: dict[str, Any]) -> dict[str, Any]:
    missing_fields = [
        field for field in DEFAULT_REQUIRED_COLUMNS if _is_missing(record.get(field))
    ]
    if missing_fields:
        raise ValueError(f"row {row_number} is missing required values: {', '.join(missing_fields)}")

    row = NormalizedOrderRow(
        order_id=str(record["order_id"]),
        customer_id=str(record["customer_id"]),
        order_date=_coerce_order_date(record["order_date"]),
        amount=record["amount"],
    )
    return row.model_dump(mode="json")


def parse_workbook(parse_request: dict) -> dict:
    request = ParseWorkbookRequest.model_validate(parse_request)
    pandas = _import_pandas()
    frame = pandas.read_excel(
        request.workbook_path,
        sheet_name=request.sheet_name,
        engine="openpyxl",
    )

    frame_columns = {str(column) for column in frame.columns}
    missing_columns = [column for column in request.required_columns if column not in frame_columns]
    if missing_columns:
        raise ValueError(
            "workbook is missing required columns: " + ", ".join(sorted(missing_columns))
        )

    output_path = Path(request.normalized_output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows_written = 0
    with output_path.open("w", encoding="utf-8") as handle:
        for row_number, record in enumerate(frame.to_dict(orient="records"), start=2):
            normalized = _normalize_row(row_number, record)
            handle.write(json.dumps(normalized, separators=(",", ":")) + "\n")
            rows_written += 1

    manifest = ParseWorkbookManifest(
        workbook_path=request.workbook_path,
        normalized_output_path=str(output_path),
        sheet_name=request.sheet_name,
        required_columns=request.required_columns,
        rows_written=rows_written,
    )
    return manifest.model_dump(mode="json")
