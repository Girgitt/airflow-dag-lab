import json
from pathlib import Path

import pytest

from dag_lib.business_runtime.iot_ingress.transform_plan import build_transform_plan

FIXTURE = Path("tests/fixtures/iot_ingress/basic/stage_summary.json")


def load_fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_build_transform_plan_basic_case():
    plan = build_transform_plan(load_fixture())

    assert plan == {
        "strategy": "sql_in_target_db",
        "result_table": "result.iot_hourly_metrics",
        "stage_table": "stage.iot_raw_measurements",
        "window_start": "2026-01-01T00:00:00Z",
        "window_end": "2026-01-01T01:00:00Z",
        "input_rows": 3,
        "min_samples_per_hour": 2,
        "note": "aggregate stage rows by device_id and measurement hour",
    }


def test_build_transform_plan_noop_note_for_empty_stage():
    payload = load_fixture() | {"stage_rows_loaded": 0}

    plan = build_transform_plan(payload)

    assert plan["note"] == "no input rows, transformation will be a no-op"


def test_build_transform_plan_rejects_invalid_window():
    payload = load_fixture() | {"window_end": "2025-12-31T23:59:00+00:00"}

    with pytest.raises(ValueError, match="window_end must be equal to or greater than window_start"):
        build_transform_plan(payload)
