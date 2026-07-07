"""
Admin Dashboard CRUD endpoints for Beds.

These endpoints are ADDITIVE ONLY and were created for the Manager's new
Admin Dashboard. They live at unprefixed paths (`/beds`, `/beds/{id}`) and
are completely separate from the existing `/api/v1/beds` endpoints defined
in `app/routers/beds.py`, which are untouched and remain fully backward
compatible.

Note: `{id}` here refers to the bed record's own primary key, not the PHC
id (the existing `/api/v1/beds/{phc_id}` endpoint looks records up by PHC
id instead).

Endpoints:
    GET    /beds        - list all bed records
    GET    /beds/{id}   - get a single bed record by id
    POST   /beds        - create a new bed record
    PUT    /beds/{id}   - partially update a bed record
    DELETE /beds/{id}   - delete a bed record
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(tags=["Admin Dashboard - Beds"])


@router.get("/beds", response_model=list[schemas.BedsOut])
def admin_list_beds(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List all bed capacity/occupancy records."""
    return crud.list_beds(conn, phc_id=phc_id)


@router.get("/beds/{bed_id}", response_model=schemas.BedsOut)
def admin_get_bed(bed_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Get a single bed record by its own id."""
    bed = crud.get_bed_by_id(conn, bed_id)
    if bed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Bed record with id {bed_id} not found",
        )
    return bed


@router.post("/beds", response_model=schemas.BedsOut, status_code=status.HTTP_201_CREATED)
def admin_create_bed(
    payload: schemas.BedsCreate,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """Create a new bed capacity record for a PHC."""
    return crud.create_beds_record(conn, payload.model_dump())


@router.put("/beds/{bed_id}", response_model=schemas.BedsOut)
def admin_update_bed(
    bed_id: int,
    payload: schemas.BedsPatch,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Update a bed record by id.
    Only the fields present in the request body are changed.
    """
    data = payload.model_dump(exclude_unset=True)
    return crud.update_beds_full(conn, bed_id, data)


@router.delete("/beds/{bed_id}", response_model=schemas.DeleteResponse)
def admin_delete_bed(bed_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Delete a bed record by id."""
    crud.delete_beds_record(conn, bed_id)
    return {"detail": "Bed record deleted successfully", "id": bed_id}
