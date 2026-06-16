from __future__ import annotations

from contextlib import contextmanager


def _postgres_kwargs_from_airflow_connection(conn_id: str) -> dict:
    """Airflow-side helper. It is intentionally outside isolated task runtime."""
    from airflow.sdk import Connection

    conn = Connection.get(conn_id)
    return {
        "host": conn.host,
        "port": conn.port or 5432,
        "dbname": conn.schema,
        "user": conn.login,
        "password": conn.password,
    }


@contextmanager
def postgres_connection(conn_id: str):
    """Open psycopg2 connection using an Airflow Connection."""
    import psycopg2
    import psycopg2.extras  # noqa: F401

    kwargs = _postgres_kwargs_from_airflow_connection(conn_id)
    connection = psycopg2.connect(**kwargs)
    try:
        yield connection
    finally:
        connection.close()
