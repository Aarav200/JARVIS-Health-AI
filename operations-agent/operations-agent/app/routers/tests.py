"""Test Availability endpoints."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/tests", tags=["Test Availability"])


@router.get("", response_model=list[schemas.TestOut])
def get_tests(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    test_name: Optional[str] = Query(default=None, description="Partial match"),
    available_only: bool = Query(default=False),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List diagnostic test availability across PHCs."""
    return crud.list_tests(conn, phc_id=phc_id, test_name=test_name, available_only=available_only)


@router.get("/{test_id}", response_model=schemas.TestOut)
def get_test(test_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    test = crud.get_test(conn, test_id)
    if test is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test record not found")
    return test


@router.post("/update", response_model=schemas.TestOut)
def update_test(payload: schemas.TestUpdate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Upsert whether a diagnostic test is available at a PHC, plus turnaround time."""
    return crud.upsert_test(conn, payload.model_dump())
