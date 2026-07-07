"""
SQLite connection management and schema initialization.

Uses the standard library `sqlite3` module directly (no ORM) as per the
project's tech stack (Python, FastAPI, SQLite, Pandas). A single helper
`get_connection()` provides a `sqlite3.Row`-backed connection with foreign
keys enabled, and `init_db()` creates all tables if they do not yet exist.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import get_settings

settings = get_settings()


def _resolve_db_path() -> str:
    path = Path(settings.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


DB_PATH = _resolve_db_path()


def get_connection() -> sqlite3.Connection:
    """Create a new SQLite connection with sane defaults."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI-friendly context-managed connection (used as a dependency)."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS phc (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        code TEXT NOT NULL UNIQUE,
        district TEXT NOT NULL,
        address TEXT,
        contact_number TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS medicine_inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        medicine_name TEXT NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
        unit TEXT NOT NULL DEFAULT 'units',
        reorder_level INTEGER NOT NULL DEFAULT 20 CHECK (reorder_level >= 0),
        last_updated TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (phc_id, medicine_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS beds (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL UNIQUE REFERENCES phc(id) ON DELETE CASCADE,
        total_beds INTEGER NOT NULL CHECK (total_beds >= 0),
        occupied_beds INTEGER NOT NULL DEFAULT 0 CHECK (occupied_beds >= 0),
        last_updated TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        specialization TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'present'
            CHECK (status IN ('present', 'absent', 'on_leave')),
        attendance_date TEXT NOT NULL,
        shift TEXT NOT NULL DEFAULT 'morning'
            CHECK (shift IN ('morning', 'evening', 'night', 'full_day')),
        last_updated TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (phc_id, name, attendance_date, shift)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        test_name TEXT NOT NULL,
        available INTEGER NOT NULL DEFAULT 1 CHECK (available IN (0, 1)),
        turnaround_time_hours REAL NOT NULL DEFAULT 24,
        last_updated TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (phc_id, test_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS footfall (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        visit_date TEXT NOT NULL,
        department TEXT NOT NULL DEFAULT 'general',
        patient_count INTEGER NOT NULL DEFAULT 0 CHECK (patient_count >= 0),
        last_updated TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (phc_id, visit_date, department)
    );
    """,
    # ------------------------------------------------------------------
    # Added for the Admin Dashboard CRUD API (patients & queue).
    # These are new tables; nothing above this point was changed.
    # ------------------------------------------------------------------
    """
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        age INTEGER CHECK (age IS NULL OR age >= 0),
        gender TEXT NOT NULL DEFAULT 'other'
            CHECK (gender IN ('male', 'female', 'other')),
        contact_number TEXT,
        address TEXT,
        diagnosis TEXT,
        status TEXT NOT NULL DEFAULT 'outpatient'
            CHECK (status IN ('admitted', 'discharged', 'outpatient')),
        admission_date TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        last_updated TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS patient_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phc_id INTEGER NOT NULL REFERENCES phc(id) ON DELETE CASCADE,
        patient_id INTEGER REFERENCES patients(id) ON DELETE SET NULL,
        patient_name TEXT NOT NULL,
        doctor_id INTEGER REFERENCES doctors(id) ON DELETE SET NULL,
        queue_number INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'waiting'
            CHECK (status IN ('waiting', 'in_progress', 'completed', 'cancelled')),
        priority TEXT NOT NULL DEFAULT 'normal'
            CHECK (priority IN ('normal', 'urgent', 'emergency')),
        created_at TEXT NOT NULL DEFAULT (datetime('now')),
        last_updated TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
]

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_inventory_phc ON medicine_inventory(phc_id);",
    "CREATE INDEX IF NOT EXISTS idx_inventory_name ON medicine_inventory(medicine_name);",
    "CREATE INDEX IF NOT EXISTS idx_doctors_phc_date ON doctors(phc_id, attendance_date);",
    "CREATE INDEX IF NOT EXISTS idx_tests_phc ON tests(phc_id);",
    "CREATE INDEX IF NOT EXISTS idx_footfall_phc_date ON footfall(phc_id, visit_date);",
    # Added for patients / queue (Admin Dashboard CRUD API).
    "CREATE INDEX IF NOT EXISTS idx_patients_phc ON patients(phc_id);",
    "CREATE INDEX IF NOT EXISTS idx_patients_status ON patients(status);",
    "CREATE INDEX IF NOT EXISTS idx_queue_phc ON patient_queue(phc_id);",
    "CREATE INDEX IF NOT EXISTS idx_queue_status ON patient_queue(status);",
    "CREATE INDEX IF NOT EXISTS idx_queue_doctor ON patient_queue(doctor_id);",
]


def init_db() -> None:
    """Create all tables and indexes if they do not already exist."""
    conn = get_connection()
    try:
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)
        for statement in INDEX_STATEMENTS:
            conn.execute(statement)
        conn.commit()
    finally:
        conn.close()


def is_database_empty() -> bool:
    conn = get_connection()
    try:
        cur = conn.execute("SELECT COUNT(*) AS cnt FROM phc;")
        row = cur.fetchone()
        return (row["cnt"] if row else 0) == 0
    finally:
        conn.close()
