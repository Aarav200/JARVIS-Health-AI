"""
Populates the database with realistic sample data so the API and dashboard
are immediately usable after a fresh install. Only runs when the `phc` table
is empty (see `database.is_database_empty`) and `SEED_ON_STARTUP=true`.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.database import get_connection


def seed_database() -> None:
    conn = get_connection()
    try:
        _seed_phcs(conn)
        _seed_inventory(conn)
        _seed_beds(conn)
        _seed_doctors(conn)
        _seed_tests(conn)
        _seed_footfall(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_phcs(conn) -> None:
    phcs = [
        ("PHC A - Whitefield", "PHC-A", "Bengaluru Urban", "Whitefield Main Road, Bengaluru", "080-1000001"),
        ("PHC B - Yelahanka", "PHC-B", "Bengaluru Urban", "Yelahanka New Town, Bengaluru", "080-1000002"),
        ("PHC C - Hosakote", "PHC-C", "Bengaluru Rural", "Hosakote Taluk, Bengaluru Rural", "080-1000003"),
        ("PHC D - Devanahalli", "PHC-D", "Bengaluru Rural", "Devanahalli Taluk, Bengaluru Rural", "080-1000004"),
        ("PHC E - Nelamangala", "PHC-E", "Bengaluru Rural", "Nelamangala Taluk, Bengaluru Rural", "080-1000005"),
    ]
    conn.executemany(
        """
        INSERT INTO phc (name, code, district, address, contact_number)
        VALUES (?, ?, ?, ?, ?);
        """,
        phcs,
    )


def _seed_inventory(conn) -> None:
    # (phc_code, medicine_name, quantity, unit, reorder_level)
    items = [
        # PHC A is critically low on Paracetamol -> should trigger an alert
        # and a redistribution recommendation from a PHC with surplus.
        ("PHC-A", "Paracetamol", 10, "strips", 40),
        ("PHC-A", "Amoxicillin", 60, "strips", 30),
        ("PHC-A", "Ors Sachets", 25, "packets", 50),
        ("PHC-A", "Insulin", 8, "vials", 15),

        ("PHC-B", "Paracetamol", 100, "strips", 40),
        ("PHC-B", "Amoxicillin", 20, "strips", 30),
        ("PHC-B", "Ors Sachets", 200, "packets", 50),
        ("PHC-B", "Insulin", 40, "vials", 15),

        ("PHC-C", "Paracetamol", 35, "strips", 40),
        ("PHC-C", "Amoxicillin", 5, "strips", 30),
        ("PHC-C", "Ors Sachets", 90, "packets", 50),
        ("PHC-C", "Insulin", 12, "vials", 15),

        ("PHC-D", "Paracetamol", 150, "strips", 40),
        ("PHC-D", "Amoxicillin", 80, "strips", 30),
        ("PHC-D", "Ors Sachets", 10, "packets", 50),
        ("PHC-D", "Insulin", 5, "vials", 15),

        ("PHC-E", "Paracetamol", 45, "strips", 40),
        ("PHC-E", "Amoxicillin", 45, "strips", 30),
        ("PHC-E", "Ors Sachets", 60, "packets", 50),
        ("PHC-E", "Insulin", 30, "vials", 15),
    ]
    code_to_id = _phc_code_to_id(conn)
    conn.executemany(
        """
        INSERT INTO medicine_inventory (phc_id, medicine_name, quantity, unit, reorder_level)
        VALUES (?, ?, ?, ?, ?);
        """,
        [(code_to_id[c], name, qty, unit, reorder) for c, name, qty, unit, reorder in items],
    )


def _seed_beds(conn) -> None:
    beds = [
        ("PHC-A", 20, 18),
        ("PHC-B", 30, 12),
        ("PHC-C", 15, 15),
        ("PHC-D", 25, 9),
        ("PHC-E", 18, 6),
    ]
    code_to_id = _phc_code_to_id(conn)
    conn.executemany(
        """
        INSERT INTO beds (phc_id, total_beds, occupied_beds)
        VALUES (?, ?, ?);
        """,
        [(code_to_id[c], total, occ) for c, total, occ in beds],
    )


def _seed_doctors(conn) -> None:
    today = date.today().isoformat()
    doctors = [
        ("PHC-A", "Dr. Anita Rao", "General Medicine", "present", today, "morning"),
        ("PHC-A", "Dr. Vikram Shah", "Pediatrics", "on_leave", today, "morning"),
        ("PHC-B", "Dr. Meera Nair", "General Medicine", "present", today, "morning"),
        ("PHC-B", "Dr. Suresh Kumar", "Gynecology", "present", today, "evening"),
        ("PHC-C", "Dr. Farah Sheikh", "General Medicine", "absent", today, "morning"),
        ("PHC-D", "Dr. Ramesh Iyer", "General Medicine", "present", today, "morning"),
        ("PHC-D", "Dr. Kavya Reddy", "Pediatrics", "present", today, "evening"),
        ("PHC-E", "Dr. Arjun Menon", "General Medicine", "present", today, "morning"),
    ]
    code_to_id = _phc_code_to_id(conn)
    conn.executemany(
        """
        INSERT INTO doctors (phc_id, name, specialization, status, attendance_date, shift)
        VALUES (?, ?, ?, ?, ?, ?);
        """,
        [
            (code_to_id[c], name, spec, status, dt, shift)
            for c, name, spec, status, dt, shift in doctors
        ],
    )


def _seed_tests(conn) -> None:
    tests = [
        ("PHC-A", "Blood Sugar", True, 1),
        ("PHC-A", "Malaria Rdt", True, 0.5),
        ("PHC-A", "Covid-19 Rat", False, 0.5),
        ("PHC-B", "Blood Sugar", True, 1),
        ("PHC-B", "Malaria Rdt", True, 0.5),
        ("PHC-B", "Covid-19 Rat", True, 0.5),
        ("PHC-B", "X-Ray", True, 4),
        ("PHC-C", "Blood Sugar", True, 1),
        ("PHC-C", "Malaria Rdt", False, 0.5),
        ("PHC-D", "Blood Sugar", True, 1),
        ("PHC-D", "Covid-19 Rat", True, 0.5),
        ("PHC-D", "X-Ray", False, 4),
        ("PHC-E", "Blood Sugar", True, 1),
        ("PHC-E", "Malaria Rdt", True, 0.5),
    ]
    code_to_id = _phc_code_to_id(conn)
    conn.executemany(
        """
        INSERT INTO tests (phc_id, test_name, available, turnaround_time_hours)
        VALUES (?, ?, ?, ?);
        """,
        [
            (code_to_id[c], name, 1 if avail else 0, hours)
            for c, name, avail, hours in tests
        ],
    )


def _seed_footfall(conn) -> None:
    code_to_id = _phc_code_to_id(conn)
    today = date.today()
    rows = []
    base_counts = {
        "PHC-A": 45,
        "PHC-B": 60,
        "PHC-C": 22,
        "PHC-D": 38,
        "PHC-E": 15,
    }
    departments = ["general", "pediatrics", "gynecology"]
    for days_ago in range(7):
        visit_date = (today - timedelta(days=days_ago)).isoformat()
        for code, base in base_counts.items():
            for i, dept in enumerate(departments):
                # Slight variation per day/department so the data looks real.
                count = max(0, base // (i + 2) - days_ago)
                rows.append((code_to_id[code], visit_date, dept, count))

    conn.executemany(
        """
        INSERT INTO footfall (phc_id, visit_date, department, patient_count)
        VALUES (?, ?, ?, ?);
        """,
        rows,
    )


def _phc_code_to_id(conn) -> dict:
    rows = conn.execute("SELECT id, code FROM phc;").fetchall()
    return {row["code"]: row["id"] for row in rows}
