"""Shared FastAPI dependencies."""
from __future__ import annotations

import sqlite3
from typing import Iterator

from app.database import get_connection


def get_db_conn() -> Iterator[sqlite3.Connection]:
    """Per-request SQLite connection dependency."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
