"""
Admin Dashboard CRUD endpoints for Doctors.

These endpoints are ADDITIVE ONLY and were created for the Manager's new
Admin Dashboard. They live at unprefixed paths (`/doctors`, `/doctor/{id}`)
and are completely separate from the existing `/api/v1/doctors` endpoints
defined in `app/routers/doctors.py`, which are untouched and remain fully
backward compatible.

Endpoints:
    GET    /doctors          - list all doctors
    GET    /doctor/{id}      - get a single doctor by id
    POST   /doctor           - create a new doctor record
    PUT    /doctor/{id}      - partially update a doctor record
    DELETE /doctor/{id}      - delete a doctor record
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(tags=["Admin Dashboard - Doctors"])


@router.get("/doctors", response_model=list[schemas.DoctorOut])
def admin_list_doctors(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    attendance_date: Optional[str] = Query(default=None, description="YYYY-MM-DD"),
    status_filter: Optional[schemas.DoctorStatus] = Query(default=None, alias="status"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List all doctors, optionally filtered by PHC / date / status."""
    return crud.list_doctors(
        conn,
        phc_id=phc_id,
        attendance_date=attendance_date,
        status_filter=status_filter.value if status_filter else None,
    )


@router.get("/doctor/{doctor_id}", response_model=schemas.DoctorOut)
def admin_get_doctor(doctor_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Get a single doctor record by id."""
    doctor = crud.get_doctor(conn, doctor_id)
    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Doctor with id {doctor_id} not found",
        )
    return doctor


@router.post("/doctor", response_model=schemas.DoctorOut, status_code=status.HTTP_201_CREATED)
def admin_create_doctor(
    payload: schemas.DoctorCreate,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """Create a new doctor record."""
    data = payload.model_dump()
    data["status"] = payload.status.value
    data["shift"] = payload.shift.value
    return crud.create_doctor(conn, data)


@router.put("/doctor/{doctor_id}", response_model=schemas.DoctorOut)
def admin_update_doctor(
    doctor_id: int,
    payload: schemas.DoctorPatch,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Update a doctor record by id.
    Only the fields present in the request body are changed.
    """
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") is not None:
        data["status"] = payload.status.value
    if data.get("shift") is not None:
        data["shift"] = payload.shift.value
    return crud.update_doctor_full(conn, doctor_id, data)


@router.delete("/doctor/{doctor_id}", response_model=schemas.DeleteResponse)
def admin_delete_doctor(doctor_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Delete a doctor record by id."""
    crud.delete_doctor(conn, doctor_id)
    return {"detail": "Doctor deleted successfully", "id": doctor_id}
