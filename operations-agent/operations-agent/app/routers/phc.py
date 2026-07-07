"""Endpoints for managing PHC (Primary Health Centre) master records."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/phc", tags=["PHC"])


@router.get("", response_model=list[schemas.PHCOut])
def list_phcs(conn: sqlite3.Connection = Depends(get_db_conn)):
    """List all registered Primary Health Centres."""
    return crud.list_phcs(conn)


@router.post("", response_model=schemas.PHCOut, status_code=status.HTTP_201_CREATED)
def create_phc(payload: schemas.PHCCreate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Register a new Primary Health Centre."""
    return crud.create_phc(conn, payload.model_dump())
