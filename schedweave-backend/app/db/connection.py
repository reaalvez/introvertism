from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.core.config import Settings, get_settings


def open_connection(settings: Settings | None = None) -> psycopg.Connection[dict[str, Any]]:
    """Open a psycopg 3 connection configured with dict rows.

    Replace with `psycopg_pool.ConnectionPool` once pooling is added.
    """
    cfg = settings or get_settings()
    return psycopg.connect(
        cfg.database_url,
        connect_timeout=cfg.db_connect_timeout_seconds,
        row_factory=dict_row,
    )


@contextmanager
def db_session(
    settings: Settings | None = None,
) -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
    """Context manager yielding a transactional PostgreSQL connection."""
    conn = open_connection(settings)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_db() -> Generator[psycopg.Connection[dict[str, Any]], None, None]:
    """FastAPI dependency providing a request-scoped PostgreSQL connection."""
    with db_session() as conn:
        yield conn


def check_database_health(settings: Settings | None = None) -> dict[str, Any]:
    """Verify PostgreSQL connectivity and return basic server metadata."""
    try:
        with open_connection(settings) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database() AS database, version() AS server_version;")
                row = cur.fetchone() or {}
        return {
            "status": "ok",
            "database": row.get("database"),
            "server_version": row.get("server_version"),
        }
    except Exception as exc:  # pragma: no cover - depends on local DB state
        return {
            "status": "error",
            "detail": str(exc),
        }
