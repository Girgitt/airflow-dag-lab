from __future__ import annotations

from datetime import datetime

from dag_lib.airflow_runtime.dbapi import postgres_connection

SOURCE_CONN_ID = "iot_source_db"
TARGET_CONN_ID = "iot_target_db"


def setup_demo_data() -> dict:
    """Create source, stage and result tables and seed deterministic input data."""
    with postgres_connection(SOURCE_CONN_ID) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS source")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS source.iot_raw_measurements (
                    device_id text NOT NULL,
                    measured_at timestamptz NOT NULL,
                    temperature_c numeric(10, 3) NOT NULL,
                    humidity_pct numeric(10, 3) NOT NULL,
                    source_event_id text PRIMARY KEY
                )
                """
            )
            cur.execute(
                """
                INSERT INTO source.iot_raw_measurements
                    (device_id, measured_at, temperature_c, humidity_pct, source_event_id)
                VALUES
                    ('dev-001', '2026-01-01T00:05:00+00:00', 21.100, 44.000, 'evt-001'),
                    ('dev-001', '2026-01-01T00:25:00+00:00', 21.700, 43.000, 'evt-002'),
                    ('dev-002', '2026-01-01T00:10:00+00:00', 19.400, 48.000, 'evt-003'),
                    ('dev-002', '2026-01-01T01:10:00+00:00', 19.900, 47.000, 'evt-004')
                ON CONFLICT (source_event_id) DO NOTHING
                """
            )
        conn.commit()

    with postgres_connection(TARGET_CONN_ID) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS stage")
            cur.execute("CREATE SCHEMA IF NOT EXISTS result")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS stage.iot_raw_measurements (
                    device_id text NOT NULL,
                    measured_at timestamptz NOT NULL,
                    temperature_c numeric(10, 3) NOT NULL,
                    humidity_pct numeric(10, 3) NOT NULL,
                    source_event_id text PRIMARY KEY,
                    loaded_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS result.iot_hourly_metrics (
                    device_id text NOT NULL,
                    hour_start timestamptz NOT NULL,
                    samples int NOT NULL,
                    avg_temperature_c numeric(10, 3) NOT NULL,
                    avg_humidity_pct numeric(10, 3) NOT NULL,
                    transformed_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (device_id, hour_start)
                )
                """
            )
        conn.commit()

    return {"status": "demo data ready"}


def load_source_to_stage(window_start: str | datetime, window_end: str | datetime) -> dict:
    """EL part: read from source DB and load raw rows into target staging table."""
    with postgres_connection(SOURCE_CONN_ID) as source_conn:
        with source_conn.cursor() as cur:
            cur.execute(
                """
                SELECT device_id, measured_at, temperature_c, humidity_pct, source_event_id
                FROM source.iot_raw_measurements
                WHERE measured_at >= %s AND measured_at < %s
                ORDER BY measured_at, device_id
                """,
                (window_start, window_end),
            )
            rows = cur.fetchall()

    with postgres_connection(TARGET_CONN_ID) as target_conn:
        with target_conn.cursor() as cur:
            for row in rows:
                cur.execute(
                    """
                    INSERT INTO stage.iot_raw_measurements
                        (device_id, measured_at, temperature_c, humidity_pct, source_event_id)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (source_event_id) DO UPDATE SET
                        device_id = EXCLUDED.device_id,
                        measured_at = EXCLUDED.measured_at,
                        temperature_c = EXCLUDED.temperature_c,
                        humidity_pct = EXCLUDED.humidity_pct,
                        loaded_at = now()
                    """,
                    row,
                )
        target_conn.commit()

    return {
        "stage_rows_loaded": len(rows),
        "window_start": str(window_start),
        "window_end": str(window_end),
    }


def apply_transform_plan(plan: dict) -> dict:
    """(t) part: perform SQL transformation inside target DB."""
    with postgres_connection(TARGET_CONN_ID) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO result.iot_hourly_metrics
                    (device_id, hour_start, samples, avg_temperature_c, avg_humidity_pct, transformed_at)
                SELECT
                    device_id,
                    date_trunc('hour', measured_at) AS hour_start,
                    count(*) AS samples,
                    round(avg(temperature_c), 3) AS avg_temperature_c,
                    round(avg(humidity_pct), 3) AS avg_humidity_pct,
                    now() AS transformed_at
                FROM stage.iot_raw_measurements
                WHERE measured_at >= %s AND measured_at < %s
                GROUP BY device_id, date_trunc('hour', measured_at)
                HAVING count(*) >= %s
                ON CONFLICT (device_id, hour_start) DO UPDATE SET
                    samples = EXCLUDED.samples,
                    avg_temperature_c = EXCLUDED.avg_temperature_c,
                    avg_humidity_pct = EXCLUDED.avg_humidity_pct,
                    transformed_at = now()
                """,
                (plan["window_start"], plan["window_end"], plan["min_samples_per_hour"]),
            )
            affected = cur.rowcount
        conn.commit()

    return {"result_rows_upserted": affected, "plan": plan}
