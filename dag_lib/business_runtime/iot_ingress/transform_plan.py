from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class StageLoadSummary(BaseModel):
    stage_rows_loaded: int = Field(ge=0)
    window_start: datetime
    window_end: datetime

    @model_validator(mode="after")
    def validate_window(self) -> "StageLoadSummary":
        if self.window_end < self.window_start:
            raise ValueError("window_end must be equal to or greater than window_start")
        return self


class TransformPlan(BaseModel):
    strategy: Literal["sql_in_target_db"] = "sql_in_target_db"
    result_table: str = "result.iot_hourly_metrics"
    stage_table: str = "stage.iot_raw_measurements"
    window_start: datetime
    window_end: datetime
    input_rows: int = Field(ge=0)
    min_samples_per_hour: int = Field(default=2, ge=1)
    note: str


def build_transform_plan(stage_summary: dict) -> dict:
    """Pure runtime logic, deliberately independent from Airflow SDK/providers."""
    summary = StageLoadSummary.model_validate(stage_summary)
    note = (
        "no input rows, transformation will be a no-op"
        if summary.stage_rows_loaded == 0
        else "aggregate stage rows by device_id and measurement hour"
    )
    plan = TransformPlan(
        window_start=summary.window_start,
        window_end=summary.window_end,
        input_rows=summary.stage_rows_loaded,
        min_samples_per_hour=2,
        note=note,
    )
    return plan.model_dump(mode="json")
