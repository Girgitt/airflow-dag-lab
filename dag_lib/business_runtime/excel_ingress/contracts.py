from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


DEFAULT_REQUIRED_COLUMNS = ("order_id", "customer_id", "order_date", "amount")


class ParseWorkbookRequest(BaseModel):
    workbook_path: str
    normalized_output_path: str
    sheet_name: str = "orders"
    required_columns: tuple[str, ...] = DEFAULT_REQUIRED_COLUMNS

    @field_validator("required_columns")
    @classmethod
    def validate_required_columns(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        cleaned = tuple(column.strip() for column in value if column.strip())
        if not cleaned:
            raise ValueError("required_columns must not be empty")
        return cleaned


class NormalizedOrderRow(BaseModel):
    order_id: str
    customer_id: str
    order_date: date
    amount: float = Field(gt=0)

    @field_validator("order_id", "customer_id")
    @classmethod
    def validate_non_blank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text fields must not be blank")
        return cleaned


class ParseWorkbookManifest(BaseModel):
    workbook_path: str
    normalized_output_path: str
    sheet_name: str
    required_columns: tuple[str, ...]
    rows_written: int = Field(ge=0)
    artifact_format: str = "jsonl"
