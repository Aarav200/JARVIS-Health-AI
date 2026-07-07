"""Patient Footfall endpoints."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/footfall", tags=["Patient Footfall"])


@router.get("", response_model=list[schemas.FootfallOut])
def get_footfall(
    phc_id: Optional[int] = Query(default=None),
    visit_date: Optional[str] = Query(default=None, description="YYYY-MM-DD"),
    department: Optional[str] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List patient footfall records, optionally filtered by PHC/date/department."""
    return crud.list_footfall(conn, phc_id=phc_id, visit_date=visit_date, department=department)


@router.post("/update", response_model=schemas.FootfallOut)
def update_footfall(payload: schemas.FootfallUpdate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Upsert patient footfall for a PHC/date/department.
    `mode="set"` overwrites the count; `mode="increment"` adds to it
    (useful for logging patients as they arrive throughout the day).
    """
    return crud.upsert_footfall(conn, payload.model_dump())
