"""Dashboard summary endpoint — powers front-end "card" widgets."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

from fastapi import APIRouter, Depends

from app import crud, schemas
from app.deps import get_db_conn
from app.services import redistribution

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("", response_model=schemas.DashboardResponse)
def get_dashboard(conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Aggregate, at-a-glance operational summary across every PHC:
    bed occupancy, doctor attendance, low stock alerts, today's footfall,
    test availability, and pending redistribution recommendations.
    """
    today = date.today().isoformat()

    phcs = crud.list_phcs(conn)
    beds = crud.list_beds(conn)
    doctors_today = crud.list_doctors(conn, attendance_date=today)
    tests = crud.list_tests(conn)
    footfall_today = crud.list_footfall(conn, visit_date=today)
    low_stock = redistribution.compute_low_stock_alerts(conn)
    recommendations = redistribution.compute_redistribution_recommendations(conn)

    total_beds = sum(b["total_beds"] for b in beds)
    occupied_beds = sum(b["occupied_beds"] for b in beds)
    available_beds = total_beds - occupied_beds
    occupancy_rate = round((occupied_beds / total_beds) * 100, 1) if total_beds else 0.0

    doctors_present = sum(1 for d in doctors_today if d["status"] == "present")
    doctors_absent = sum(1 for d in doctors_today if d["status"] == "absent")
    doctors_on_leave = sum(1 for d in doctors_today if d["status"] == "on_leave")
    total_doctor_entries = len(doctors_today) or 1

    tests_available = sum(1 for t in tests if t["available"])
    tests_total = len(tests) or 1

    total_footfall_today = sum(f["patient_count"] for f in footfall_today)

    critical_alerts = sum(1 for a in low_stock if a["severity"] == "critical")

    cards = [
        schemas.DashboardCard(
            title="Registered PHCs",
            value=str(len(phcs)),
            subtitle="Active Primary Health Centres",
            status="normal",
        ),
        schemas.DashboardCard(
            title="Bed Occupancy",
            value=f"{occupied_beds}/{total_beds}",
            subtitle=f"{occupancy_rate}% occupied · {available_beds} available",
            status="critical" if occupancy_rate >= 90 else ("warning" if occupancy_rate >= 75 else "normal"),
        ),
        schemas.DashboardCard(
            title="Doctors Present Today",
            value=f"{doctors_present}/{total_doctor_entries}",
            subtitle=f"{doctors_absent} absent · {doctors_on_leave} on leave",
            status="critical" if doctors_absent > 0 and doctors_present == 0 else (
                "warning" if doctors_absent > 0 or doctors_on_leave > 0 else "normal"
            ),
        ),
        schemas.DashboardCard(
            title="Diagnostic Tests Available",
            value=f"{tests_available}/{tests_total}",
            subtitle="Distinct test offerings currently available",
            status="warning" if tests_available < tests_total else "normal",
        ),
        schemas.DashboardCard(
            title="Patient Footfall Today",
            value=str(total_footfall_today),
            subtitle=f"Across all PHCs as of {today}",
            status="normal",
        ),
        schemas.DashboardCard(
            title="Low Stock Alerts",
            value=str(len(low_stock)),
            subtitle=f"{critical_alerts} critical" if low_stock else "All medicines adequately stocked",
            status="critical" if critical_alerts > 0 else ("warning" if low_stock else "normal"),
        ),
        schemas.DashboardCard(
            title="Redistribution Recommendations",
            value=str(len(recommendations)),
            subtitle="Pending stock transfers between PHCs",
            status="warning" if recommendations else "normal",
        ),
    ]

    return schemas.DashboardResponse(
        generated_at=datetime.utcnow().isoformat(timespec="seconds") + "Z",
        cards=cards,
        low_stock_alerts=low_stock,
        redistribution_recommendations=recommendations,
    )
