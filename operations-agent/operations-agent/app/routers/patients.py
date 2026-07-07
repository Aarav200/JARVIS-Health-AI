"""
Patients CRUD endpoints.

New resource added for the Manager's Admin Dashboard. Does not overlap with
any existing endpoint.

Endpoints:
    GET    /patients        - list all patients
    GET    /patients/{id}   - get a single patient by id
    POST   /patients        - create a new patient
    PUT    /patients/{id}   - partially update a patient
    DELETE /patients/{id}   - delete a patient
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(tags=["Patients"])


@router.get("/patients", response_model=list[schemas.PatientOut])
def list_patients(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    status_filter: Optional[schemas.PatientStatus] = Query(default=None, alias="status"),
    name: Optional[str] = Query(default=None, description="Partial, case-insensitive match on name"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List all patients, optionally filtered by PHC / status / name."""
    return crud.list_patients(
        conn,
        phc_id=phc_id,
        status_filter=status_filter.value if status_filter else None,
        name=name,
    )


@router.get("/patients/{patient_id}", response_model=schemas.PatientOut)
def get_patient(patient_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Get a single patient by id."""
    patient = crud.get_patient(conn, patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with id {patient_id} not found",
        )
    return patient


@router.post("/patients", response_model=schemas.PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(
    payload: schemas.PatientCreate,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """Register a new patient at a PHC."""
    data = payload.model_dump()
    data["gender"] = payload.gender.value
    data["status"] = payload.status.value
    return crud.create_patient(conn, data)


@router.put("/patients/{patient_id}", response_model=schemas.PatientOut)
def update_patient(
    patient_id: int,
    payload: schemas.PatientPatch,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Update a patient by id.
    Only the fields present in the request body are changed.
    """
    data = payload.model_dump(exclude_unset=True)
    if data.get("gender") is not None:
        data["gender"] = payload.gender.value
    if data.get("status") is not None:
        data["status"] = payload.status.value
    return crud.update_patient(conn, patient_id, data)


@router.delete("/patients/{patient_id}", response_model=schemas.DeleteResponse)
def delete_patient(patient_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Delete a patient by id."""
    crud.delete_patient(conn, patient_id)
    return {"detail": "Patient deleted successfully", "id": patient_id}
