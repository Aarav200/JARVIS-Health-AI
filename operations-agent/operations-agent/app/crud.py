"""
Data-access layer. All raw SQL lives here so routers stay thin and testable.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, date
from typing import Optional

from fastapi import HTTPException, status

from app.config import get_settings

settings = get_settings()


def _now() -> str:
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row) if row is not None else None


# --------------------------------------------------------------------------
# PHC
# --------------------------------------------------------------------------
def get_phc(conn: sqlite3.Connection, phc_id: int) -> Optional[dict]:
    row = conn.execute("SELECT * FROM phc WHERE id = ?;", (phc_id,)).fetchone()
    return _row_to_dict(row)


def require_phc(conn: sqlite3.Connection, phc_id: int) -> dict:
    phc = get_phc(conn, phc_id)
    if phc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PHC with id {phc_id} does not exist",
        )
    return phc


def list_phcs(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM phc ORDER BY name;").fetchall()
    return [_row_to_dict(r) for r in rows]


def create_phc(conn: sqlite3.Connection, payload: dict) -> dict:
    try:
        cur = conn.execute(
            """
            INSERT INTO phc (name, code, district, address, contact_number)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                payload["name"],
                payload["code"],
                payload["district"],
                payload.get("address"),
                payload.get("contact_number"),
            ),
        )
        conn.commit()
        return get_phc(conn, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"PHC with the same name/code already exists: {exc}",
        )


# --------------------------------------------------------------------------
# Medicine Inventory
# --------------------------------------------------------------------------
INVENTORY_SELECT = """
    SELECT mi.id, mi.phc_id, p.name AS phc_name, mi.medicine_name, mi.quantity,
           mi.unit, mi.reorder_level, mi.last_updated
    FROM medicine_inventory mi
    JOIN phc p ON p.id = mi.phc_id
"""


def _decorate_inventory_row(row: dict) -> dict:
    row["is_low_stock"] = row["quantity"] <= row["reorder_level"]
    return row


def list_inventory(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    medicine_name: Optional[str] = None,
    low_stock_only: bool = False,
) -> list[dict]:
    query = INVENTORY_SELECT
    clauses = []
    params: list = []

    if phc_id is not None:
        clauses.append("mi.phc_id = ?")
        params.append(phc_id)
    if medicine_name:
        clauses.append("mi.medicine_name LIKE ?")
        params.append(f"%{medicine_name}%")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY p.name, mi.medicine_name;"

    rows = [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]
    rows = [_decorate_inventory_row(r) for r in rows]
    if low_stock_only:
        rows = [r for r in rows if r["is_low_stock"]]
    return rows


def get_inventory_item(conn: sqlite3.Connection, item_id: int) -> Optional[dict]:
    row = conn.execute(
        INVENTORY_SELECT + " WHERE mi.id = ?;", (item_id,)
    ).fetchone()
    row = _row_to_dict(row)
    return _decorate_inventory_row(row) if row else None


def upsert_inventory(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    reorder_level = payload.get("reorder_level")
    if reorder_level is None:
        reorder_level = settings.DEFAULT_REORDER_LEVEL

    existing = conn.execute(
        "SELECT id FROM medicine_inventory WHERE phc_id = ? AND medicine_name = ?;",
        (payload["phc_id"], payload["medicine_name"]),
    ).fetchone()

    now = _now()
    if existing:
        conn.execute(
            """
            UPDATE medicine_inventory
            SET quantity = ?, unit = ?, reorder_level = ?, last_updated = ?
            WHERE id = ?;
            """,
            (
                payload["quantity"],
                payload.get("unit", "units"),
                reorder_level,
                now,
                existing["id"],
            ),
        )
        item_id = existing["id"]
    else:
        cur = conn.execute(
            """
            INSERT INTO medicine_inventory
                (phc_id, medicine_name, quantity, unit, reorder_level, last_updated)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload["medicine_name"],
                payload["quantity"],
                payload.get("unit", "units"),
                reorder_level,
                now,
            ),
        )
        item_id = cur.lastrowid

    conn.commit()
    return get_inventory_item(conn, item_id)


def adjust_inventory(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    existing = conn.execute(
        "SELECT * FROM medicine_inventory WHERE phc_id = ? AND medicine_name = ?;",
        (payload["phc_id"], payload["medicine_name"]),
    ).fetchone()
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medicine not found for this PHC; use the update endpoint to create it first.",
        )
    new_qty = existing["quantity"] + payload["delta"]
    if new_qty < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Resulting quantity cannot be negative.",
        )
    conn.execute(
        "UPDATE medicine_inventory SET quantity = ?, last_updated = ? WHERE id = ?;",
        (new_qty, _now(), existing["id"]),
    )
    conn.commit()
    return get_inventory_item(conn, existing["id"])


# --------------------------------------------------------------------------
# Beds
# --------------------------------------------------------------------------
BEDS_SELECT = """
    SELECT b.id, b.phc_id, p.name AS phc_name, b.total_beds, b.occupied_beds,
           b.last_updated
    FROM beds b
    JOIN phc p ON p.id = b.phc_id
"""


def _decorate_bed_row(row: dict) -> dict:
    row["available_beds"] = row["total_beds"] - row["occupied_beds"]
    row["occupancy_rate_percent"] = (
        round((row["occupied_beds"] / row["total_beds"]) * 100, 2)
        if row["total_beds"] > 0
        else 0.0
    )
    return row


def list_beds(conn: sqlite3.Connection, phc_id: Optional[int] = None) -> list[dict]:
    query = BEDS_SELECT
    params: list = []
    if phc_id is not None:
        query += " WHERE b.phc_id = ?"
        params.append(phc_id)
    query += " ORDER BY p.name;"
    rows = [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]
    return [_decorate_bed_row(r) for r in rows]


def get_bed_by_phc(conn: sqlite3.Connection, phc_id: int) -> Optional[dict]:
    row = conn.execute(BEDS_SELECT + " WHERE b.phc_id = ?;", (phc_id,)).fetchone()
    row = _row_to_dict(row)
    return _decorate_bed_row(row) if row else None


def upsert_beds(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    existing = conn.execute(
        "SELECT id FROM beds WHERE phc_id = ?;", (payload["phc_id"],)
    ).fetchone()
    now = _now()
    if existing:
        conn.execute(
            """
            UPDATE beds
            SET total_beds = ?, occupied_beds = ?, last_updated = ?
            WHERE id = ?;
            """,
            (payload["total_beds"], payload["occupied_beds"], now, existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO beds (phc_id, total_beds, occupied_beds, last_updated)
            VALUES (?, ?, ?, ?);
            """,
            (payload["phc_id"], payload["total_beds"], payload["occupied_beds"], now),
        )
    conn.commit()
    return get_bed_by_phc(conn, payload["phc_id"])


# --------------------------------------------------------------------------
# Doctors
# --------------------------------------------------------------------------
DOCTORS_SELECT = """
    SELECT d.id, d.phc_id, p.name AS phc_name, d.name, d.specialization,
           d.status, d.attendance_date, d.shift, d.last_updated
    FROM doctors d
    JOIN phc p ON p.id = d.phc_id
"""


def list_doctors(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    attendance_date: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> list[dict]:
    query = DOCTORS_SELECT
    clauses = []
    params: list = []
    if phc_id is not None:
        clauses.append("d.phc_id = ?")
        params.append(phc_id)
    if attendance_date:
        clauses.append("d.attendance_date = ?")
        params.append(attendance_date)
    if status_filter:
        clauses.append("d.status = ?")
        params.append(status_filter)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY d.attendance_date DESC, p.name, d.name;"
    return [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]


def get_doctor(conn: sqlite3.Connection, doctor_id: int) -> Optional[dict]:
    row = conn.execute(DOCTORS_SELECT + " WHERE d.id = ?;", (doctor_id,)).fetchone()
    return _row_to_dict(row)


def upsert_doctor_attendance(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    attendance_date = str(payload["attendance_date"])
    existing = conn.execute(
        """
        SELECT id FROM doctors
        WHERE phc_id = ? AND name = ? AND attendance_date = ? AND shift = ?;
        """,
        (payload["phc_id"], payload["name"], attendance_date, payload["shift"]),
    ).fetchone()

    now = _now()
    if existing:
        conn.execute(
            """
            UPDATE doctors
            SET specialization = ?, status = ?, last_updated = ?
            WHERE id = ?;
            """,
            (payload["specialization"], payload["status"], now, existing["id"]),
        )
        doctor_id = existing["id"]
    else:
        cur = conn.execute(
            """
            INSERT INTO doctors
                (phc_id, name, specialization, status, attendance_date, shift, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload["name"],
                payload["specialization"],
                payload["status"],
                attendance_date,
                payload["shift"],
                now,
            ),
        )
        doctor_id = cur.lastrowid
    conn.commit()
    return get_doctor(conn, doctor_id)


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------
TESTS_SELECT = """
    SELECT t.id, t.phc_id, p.name AS phc_name, t.test_name, t.available,
           t.turnaround_time_hours, t.last_updated
    FROM tests t
    JOIN phc p ON p.id = t.phc_id
"""


def _decorate_test_row(row: dict) -> dict:
    row["available"] = bool(row["available"])
    return row


def list_tests(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    test_name: Optional[str] = None,
    available_only: bool = False,
) -> list[dict]:
    query = TESTS_SELECT
    clauses = []
    params: list = []
    if phc_id is not None:
        clauses.append("t.phc_id = ?")
        params.append(phc_id)
    if test_name:
        clauses.append("t.test_name LIKE ?")
        params.append(f"%{test_name}%")
    if available_only:
        clauses.append("t.available = 1")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY p.name, t.test_name;"
    rows = [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]
    return [_decorate_test_row(r) for r in rows]


def get_test(conn: sqlite3.Connection, test_id: int) -> Optional[dict]:
    row = conn.execute(TESTS_SELECT + " WHERE t.id = ?;", (test_id,)).fetchone()
    row = _row_to_dict(row)
    return _decorate_test_row(row) if row else None


def upsert_test(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    existing = conn.execute(
        "SELECT id FROM tests WHERE phc_id = ? AND test_name = ?;",
        (payload["phc_id"], payload["test_name"]),
    ).fetchone()
    now = _now()
    available_int = 1 if payload["available"] else 0
    if existing:
        conn.execute(
            """
            UPDATE tests
            SET available = ?, turnaround_time_hours = ?, last_updated = ?
            WHERE id = ?;
            """,
            (available_int, payload["turnaround_time_hours"], now, existing["id"]),
        )
        test_id = existing["id"]
    else:
        cur = conn.execute(
            """
            INSERT INTO tests
                (phc_id, test_name, available, turnaround_time_hours, last_updated)
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload["test_name"],
                available_int,
                payload["turnaround_time_hours"],
                now,
            ),
        )
        test_id = cur.lastrowid
    conn.commit()
    return get_test(conn, test_id)


# --------------------------------------------------------------------------
# Footfall
# --------------------------------------------------------------------------
FOOTFALL_SELECT = """
    SELECT f.id, f.phc_id, p.name AS phc_name, f.visit_date, f.department,
           f.patient_count, f.last_updated
    FROM footfall f
    JOIN phc p ON p.id = f.phc_id
"""


def list_footfall(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    visit_date: Optional[str] = None,
    department: Optional[str] = None,
) -> list[dict]:
    query = FOOTFALL_SELECT
    clauses = []
    params: list = []
    if phc_id is not None:
        clauses.append("f.phc_id = ?")
        params.append(phc_id)
    if visit_date:
        clauses.append("f.visit_date = ?")
        params.append(visit_date)
    if department:
        clauses.append("f.department = ?")
        params.append(department)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY f.visit_date DESC, p.name;"
    return [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]


def get_footfall(conn: sqlite3.Connection, footfall_id: int) -> Optional[dict]:
    row = conn.execute(
        FOOTFALL_SELECT + " WHERE f.id = ?;", (footfall_id,)
    ).fetchone()
    return _row_to_dict(row)


def upsert_footfall(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    visit_date = str(payload["visit_date"])
    department = payload.get("department", "general")
    existing = conn.execute(
        "SELECT id, patient_count FROM footfall WHERE phc_id = ? AND visit_date = ? AND department = ?;",
        (payload["phc_id"], visit_date, department),
    ).fetchone()

    now = _now()
    mode = payload.get("mode", "set")
    if existing:
        new_count = (
            existing["patient_count"] + payload["patient_count"]
            if mode == "increment"
            else payload["patient_count"]
        )
        conn.execute(
            "UPDATE footfall SET patient_count = ?, last_updated = ? WHERE id = ?;",
            (new_count, now, existing["id"]),
        )
        footfall_id = existing["id"]
    else:
        cur = conn.execute(
            """
            INSERT INTO footfall (phc_id, visit_date, department, patient_count, last_updated)
            VALUES (?, ?, ?, ?, ?);
            """,
            (payload["phc_id"], visit_date, department, payload["patient_count"], now),
        )
        footfall_id = cur.lastrowid
    conn.commit()
    return get_footfall(conn, footfall_id)


# ==========================================================================
# ADMIN DASHBOARD CRUD API — ADDITIVE ONLY
#
# Everything below this line is new and supports the full CRUD endpoints
# added for the Manager's new Admin Dashboard (/doctor, /inventory, /beds,
# /patients, /queue). Nothing above this line was modified.
# ==========================================================================

# --------------------------------------------------------------------------
# Admin CRUD: Doctors
# --------------------------------------------------------------------------
def require_doctor(conn: sqlite3.Connection, doctor_id: int) -> dict:
    doctor = get_doctor(conn, doctor_id)
    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with id {doctor_id} not found",
        )
    return doctor


def create_doctor(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    now = _now()
    try:
        cur = conn.execute(
            """
            INSERT INTO doctors
                (phc_id, name, specialization, status, attendance_date, shift, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload["name"],
                payload["specialization"],
                payload["status"],
                str(payload["attendance_date"]),
                payload["shift"],
                now,
            ),
        )
        conn.commit()
        return get_doctor(conn, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A doctor record with the same name/date/shift already exists at this PHC: {exc}",
        )


def update_doctor_full(conn: sqlite3.Connection, doctor_id: int, payload: dict) -> dict:
    require_doctor(conn, doctor_id)
    if payload.get("phc_id") is not None:
        require_phc(conn, payload["phc_id"])

    fields: list[str] = []
    params: list = []
    for key in ("phc_id", "name", "specialization", "status", "attendance_date", "shift"):
        if key in payload and payload[key] is not None:
            value = payload[key]
            if key == "attendance_date":
                value = str(value)
            fields.append(f"{key} = ?")
            params.append(value)

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )

    fields.append("last_updated = ?")
    params.append(_now())
    params.append(doctor_id)

    try:
        conn.execute(f"UPDATE doctors SET {', '.join(fields)} WHERE id = ?;", params)
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Update conflicts with an existing doctor record: {exc}",
        )
    return get_doctor(conn, doctor_id)


def delete_doctor(conn: sqlite3.Connection, doctor_id: int) -> None:
    require_doctor(conn, doctor_id)
    conn.execute("DELETE FROM doctors WHERE id = ?;", (doctor_id,))
    conn.commit()


# --------------------------------------------------------------------------
# Admin CRUD: Medicine Inventory
# --------------------------------------------------------------------------
def require_inventory_item(conn: sqlite3.Connection, item_id: int) -> dict:
    item = get_inventory_item(conn, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory item with id {item_id} not found",
        )
    return item


def create_inventory_item(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    reorder_level = payload.get("reorder_level")
    if reorder_level is None:
        reorder_level = settings.DEFAULT_REORDER_LEVEL
    now = _now()
    try:
        cur = conn.execute(
            """
            INSERT INTO medicine_inventory
                (phc_id, medicine_name, quantity, unit, reorder_level, last_updated)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload["medicine_name"],
                payload["quantity"],
                payload.get("unit", "units"),
                reorder_level,
                now,
            ),
        )
        conn.commit()
        return get_inventory_item(conn, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An inventory item with this medicine name already exists for this PHC: {exc}",
        )


def update_inventory_item_full(conn: sqlite3.Connection, item_id: int, payload: dict) -> dict:
    require_inventory_item(conn, item_id)
    if payload.get("phc_id") is not None:
        require_phc(conn, payload["phc_id"])

    fields: list[str] = []
    params: list = []
    for key in ("phc_id", "medicine_name", "quantity", "unit", "reorder_level"):
        if key in payload and payload[key] is not None:
            fields.append(f"{key} = ?")
            params.append(payload[key])

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )

    fields.append("last_updated = ?")
    params.append(_now())
    params.append(item_id)

    try:
        conn.execute(f"UPDATE medicine_inventory SET {', '.join(fields)} WHERE id = ?;", params)
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Update conflicts with an existing inventory record: {exc}",
        )
    return get_inventory_item(conn, item_id)


def delete_inventory_item(conn: sqlite3.Connection, item_id: int) -> None:
    require_inventory_item(conn, item_id)
    conn.execute("DELETE FROM medicine_inventory WHERE id = ?;", (item_id,))
    conn.commit()


# --------------------------------------------------------------------------
# Admin CRUD: Beds
# --------------------------------------------------------------------------
def get_bed_by_id(conn: sqlite3.Connection, bed_id: int) -> Optional[dict]:
    row = conn.execute(BEDS_SELECT + " WHERE b.id = ?;", (bed_id,)).fetchone()
    row = _row_to_dict(row)
    return _decorate_bed_row(row) if row else None


def require_bed(conn: sqlite3.Connection, bed_id: int) -> dict:
    bed = get_bed_by_id(conn, bed_id)
    if bed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bed record with id {bed_id} not found",
        )
    return bed


def create_beds_record(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    if payload["occupied_beds"] > payload["total_beds"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="occupied_beds cannot exceed total_beds",
        )
    now = _now()
    try:
        cur = conn.execute(
            """
            INSERT INTO beds (phc_id, total_beds, occupied_beds, last_updated)
            VALUES (?, ?, ?, ?);
            """,
            (payload["phc_id"], payload["total_beds"], payload["occupied_beds"], now),
        )
        conn.commit()
        return get_bed_by_id(conn, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A bed record already exists for this PHC: {exc}",
        )


def update_beds_full(conn: sqlite3.Connection, bed_id: int, payload: dict) -> dict:
    existing = require_bed(conn, bed_id)
    if payload.get("phc_id") is not None:
        require_phc(conn, payload["phc_id"])

    new_total = payload.get("total_beds", existing["total_beds"])
    new_occupied = payload.get("occupied_beds", existing["occupied_beds"])
    if new_total is None:
        new_total = existing["total_beds"]
    if new_occupied is None:
        new_occupied = existing["occupied_beds"]
    if new_occupied > new_total:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="occupied_beds cannot exceed total_beds",
        )

    fields: list[str] = []
    params: list = []
    if payload.get("phc_id") is not None:
        fields.append("phc_id = ?")
        params.append(payload["phc_id"])
    if "total_beds" in payload and payload["total_beds"] is not None:
        fields.append("total_beds = ?")
        params.append(payload["total_beds"])
    if "occupied_beds" in payload and payload["occupied_beds"] is not None:
        fields.append("occupied_beds = ?")
        params.append(payload["occupied_beds"])

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )

    fields.append("last_updated = ?")
    params.append(_now())
    params.append(bed_id)

    try:
        conn.execute(f"UPDATE beds SET {', '.join(fields)} WHERE id = ?;", params)
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Update conflicts with an existing bed record: {exc}",
        )
    return get_bed_by_id(conn, bed_id)


def delete_beds_record(conn: sqlite3.Connection, bed_id: int) -> None:
    require_bed(conn, bed_id)
    conn.execute("DELETE FROM beds WHERE id = ?;", (bed_id,))
    conn.commit()


# --------------------------------------------------------------------------
# Admin CRUD: Patients
# --------------------------------------------------------------------------
PATIENTS_SELECT = """
    SELECT pt.id, pt.phc_id, p.name AS phc_name, pt.name, pt.age, pt.gender,
           pt.contact_number, pt.address, pt.diagnosis, pt.status,
           pt.admission_date, pt.created_at, pt.last_updated
    FROM patients pt
    JOIN phc p ON p.id = pt.phc_id
"""


def list_patients(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    name: Optional[str] = None,
) -> list[dict]:
    query = PATIENTS_SELECT
    clauses = []
    params: list = []
    if phc_id is not None:
        clauses.append("pt.phc_id = ?")
        params.append(phc_id)
    if status_filter:
        clauses.append("pt.status = ?")
        params.append(status_filter)
    if name:
        clauses.append("pt.name LIKE ?")
        params.append(f"%{name}%")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY pt.last_updated DESC;"
    return [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]


def get_patient(conn: sqlite3.Connection, patient_id: int) -> Optional[dict]:
    row = conn.execute(PATIENTS_SELECT + " WHERE pt.id = ?;", (patient_id,)).fetchone()
    return _row_to_dict(row)


def require_patient(conn: sqlite3.Connection, patient_id: int) -> dict:
    patient = get_patient(conn, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with id {patient_id} not found",
        )
    return patient


def create_patient(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    now = _now()
    admission_date = payload.get("admission_date")
    cur = conn.execute(
        """
        INSERT INTO patients
            (phc_id, name, age, gender, contact_number, address, diagnosis,
             status, admission_date, created_at, last_updated)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (
            payload["phc_id"],
            payload["name"],
            payload.get("age"),
            payload.get("gender", "other"),
            payload.get("contact_number"),
            payload.get("address"),
            payload.get("diagnosis"),
            payload.get("status", "outpatient"),
            str(admission_date) if admission_date else None,
            now,
            now,
        ),
    )
    conn.commit()
    return get_patient(conn, cur.lastrowid)


def update_patient(conn: sqlite3.Connection, patient_id: int, payload: dict) -> dict:
    require_patient(conn, patient_id)
    if payload.get("phc_id") is not None:
        require_phc(conn, payload["phc_id"])

    fields: list[str] = []
    params: list = []
    for key in (
        "phc_id", "name", "age", "gender", "contact_number",
        "address", "diagnosis", "status", "admission_date",
    ):
        if key in payload and payload[key] is not None:
            value = payload[key]
            if key == "admission_date":
                value = str(value)
            fields.append(f"{key} = ?")
            params.append(value)

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )

    fields.append("last_updated = ?")
    params.append(_now())
    params.append(patient_id)

    conn.execute(f"UPDATE patients SET {', '.join(fields)} WHERE id = ?;", params)
    conn.commit()
    return get_patient(conn, patient_id)


def delete_patient(conn: sqlite3.Connection, patient_id: int) -> None:
    require_patient(conn, patient_id)
    conn.execute("DELETE FROM patients WHERE id = ?;", (patient_id,))
    conn.commit()


# --------------------------------------------------------------------------
# Admin CRUD: Queue
# --------------------------------------------------------------------------
QUEUE_SELECT = """
    SELECT q.id, q.phc_id, p.name AS phc_name, q.patient_id, q.patient_name,
           q.doctor_id, d.name AS doctor_name, q.queue_number, q.status,
           q.priority, q.created_at, q.last_updated
    FROM patient_queue q
    JOIN phc p ON p.id = q.phc_id
    LEFT JOIN doctors d ON d.id = q.doctor_id
"""


def list_queue(
    conn: sqlite3.Connection,
    phc_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    doctor_id: Optional[int] = None,
) -> list[dict]:
    query = QUEUE_SELECT
    clauses = []
    params: list = []
    if phc_id is not None:
        clauses.append("q.phc_id = ?")
        params.append(phc_id)
    if status_filter:
        clauses.append("q.status = ?")
        params.append(status_filter)
    if doctor_id is not None:
        clauses.append("q.doctor_id = ?")
        params.append(doctor_id)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY q.phc_id, q.queue_number;"
    return [_row_to_dict(r) for r in conn.execute(query, params).fetchall()]


def get_queue_entry(conn: sqlite3.Connection, queue_id: int) -> Optional[dict]:
    row = conn.execute(QUEUE_SELECT + " WHERE q.id = ?;", (queue_id,)).fetchone()
    return _row_to_dict(row)


def require_queue_entry(conn: sqlite3.Connection, queue_id: int) -> dict:
    entry = get_queue_entry(conn, queue_id)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Queue entry with id {queue_id} not found",
        )
    return entry


def _next_queue_number(conn: sqlite3.Connection, phc_id: int) -> int:
    row = conn.execute(
        "SELECT MAX(queue_number) AS max_num FROM patient_queue WHERE phc_id = ?;",
        (phc_id,),
    ).fetchone()
    max_num = row["max_num"] if row and row["max_num"] is not None else 0
    return max_num + 1


def create_queue_entry(conn: sqlite3.Connection, payload: dict) -> dict:
    require_phc(conn, payload["phc_id"])
    if payload.get("patient_id") is not None:
        require_patient(conn, payload["patient_id"])
    if payload.get("doctor_id") is not None:
        require_doctor(conn, payload["doctor_id"])

    queue_number = payload.get("queue_number")
    if queue_number is None:
        queue_number = _next_queue_number(conn, payload["phc_id"])

    now = _now()
    try:
        cur = conn.execute(
            """
            INSERT INTO patient_queue
                (phc_id, patient_id, patient_name, doctor_id, queue_number,
                 status, priority, created_at, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload["phc_id"],
                payload.get("patient_id"),
                payload["patient_name"],
                payload.get("doctor_id"),
                queue_number,
                payload.get("status", "waiting"),
                payload.get("priority", "normal"),
                now,
                now,
            ),
        )
        conn.commit()
        return get_queue_entry(conn, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Could not create queue entry: {exc}",
        )


def update_queue_entry(conn: sqlite3.Connection, queue_id: int, payload: dict) -> dict:
    require_queue_entry(conn, queue_id)
    if payload.get("phc_id") is not None:
        require_phc(conn, payload["phc_id"])
    if payload.get("patient_id") is not None:
        require_patient(conn, payload["patient_id"])
    if payload.get("doctor_id") is not None:
        require_doctor(conn, payload["doctor_id"])

    fields: list[str] = []
    params: list = []
    for key in (
        "phc_id", "patient_id", "patient_name", "doctor_id",
        "queue_number", "status", "priority",
    ):
        if key in payload and payload[key] is not None:
            fields.append(f"{key} = ?")
            params.append(payload[key])

    if not fields:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided to update",
        )

    fields.append("last_updated = ?")
    params.append(_now())
    params.append(queue_id)

    try:
        conn.execute(f"UPDATE patient_queue SET {', '.join(fields)} WHERE id = ?;", params)
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Update conflicts with an existing queue entry: {exc}",
        )
    return get_queue_entry(conn, queue_id)


def delete_queue_entry(conn: sqlite3.Connection, queue_id: int) -> None:
    require_queue_entry(conn, queue_id)
    conn.execute("DELETE FROM patient_queue WHERE id = ?;", (queue_id,))
    conn.commit()
