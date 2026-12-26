"""Postgres connection helpers for the travel planner."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import quote_plus

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv()

_pool: ConnectionPool | None = None
_checkpointer: PostgresSaver | None = None


def get_database_url() -> str:
    """Return DATABASE_URL, or build one from POSTGRES_* variables."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    user = os.getenv("POSTGRES_USER", "nithyasrir")
    password = os.getenv("POSTGRES_PASSWORD", "")
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    dbname = os.getenv("POSTGRES_DB", "travel_planner")

    auth = quote_plus(user)
    if password:
        auth = f"{auth}:{quote_plus(password)}"

    return f"postgresql://{auth}@{host}:{port}/{dbname}"


def get_pool() -> ConnectionPool:
    """Return a process-wide connection pool."""
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            conninfo=get_database_url(),
            min_size=1,
            max_size=10,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
            },
            open=True,
        )
    return _pool


@contextmanager
def get_connection() -> Iterator[Connection]:
    """Borrow a pooled connection and return it when the block exits."""
    with get_pool().connection() as conn:
        yield conn


def ping() -> dict[str, str]:
    """Verify the database is reachable and return basic server info."""
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT
                current_database() AS database,
                current_user AS user,
                inet_server_addr()::text AS host,
                inet_server_port()::text AS port,
                version() AS version
            """
        ).fetchone()
    if row is None:
        raise RuntimeError("Postgres ping returned no rows")
    return {key: "" if value is None else str(value) for key, value in row.items()}


def get_checkpointer() -> PostgresSaver:
    """Return a LangGraph Postgres checkpointer backed by the shared pool."""
    global _checkpointer
    if _checkpointer is None:
        _checkpointer = PostgresSaver(get_pool())
    return _checkpointer


def setup_checkpointer() -> PostgresSaver:
    """Create LangGraph checkpoint tables if they do not already exist."""
    checkpointer = get_checkpointer()
    checkpointer.setup()
    return checkpointer


def close_pool() -> None:
    """Close the shared pool. Call this on application shutdown."""
    global _pool, _checkpointer
    if _pool is not None:
        _pool.close()
        _pool = None
        _checkpointer = None
