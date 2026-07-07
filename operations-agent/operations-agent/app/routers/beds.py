"""Bed Management endpoints."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/beds", tags=["Bed Management"])


@router.get("", response_model=list[schemas.BedsOut])
def get_beds(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List bed capacity/occupancy for all PHCs (or a specific one)."""
    return crud.list_beds(conn, phc_id=phc_id)


@router.get("/{phc_id}", response_model=schemas.BedsOut)
def get_beds_for_phc(phc_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    bed = crud.get_bed_by_phc(conn, phc_id)
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No bed record for this PHC")
    return bed


@router.post("/update", response_model=schemas.BedsOut)
def update_beds(payload: schemas.BedsUpdate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Upsert total/occupied bed counts for a PHC."""
    return crud.upsert_beds(conn, payload.model_dump())
