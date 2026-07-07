"""Doctor Attendance endpoints."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/doctors", tags=["Doctor Attendance"])


@router.get("", response_model=list[schemas.DoctorOut])
def get_doctors(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    attendance_date: Optional[str] = Query(default=None, description="YYYY-MM-DD"),
    status_filter: Optional[schemas.DoctorStatus] = Query(default=None, alias="status"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List doctor attendance records, optionally filtered by PHC/date/status."""
    return crud.list_doctors(
        conn,
        phc_id=phc_id,
        attendance_date=attendance_date,
        status_filter=status_filter.value if status_filter else None,
    )


@router.get("/{doctor_id}", response_model=schemas.DoctorOut)
def get_doctor(doctor_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    doctor = crud.get_doctor(conn, doctor_id)
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor record not found")
    return doctor


@router.post("/update", response_model=schemas.DoctorOut)
def update_doctor_attendance(payload: schemas.DoctorUpdate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Upsert a doctor's attendance for a given date/shift at a PHC.
    Creates the doctor's record for that date/shift if it does not exist.
    """
    data = payload.model_dump()
    data["status"] = payload.status.value
    data["shift"] = payload.shift.value
    return crud.upsert_doctor_attendance(conn, data)
