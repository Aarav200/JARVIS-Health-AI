"""Medicine Inventory endpoints."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1/inventory", tags=["Medicine Inventory"])


@router.get("", response_model=list[schemas.InventoryOut])
def get_inventory(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    medicine_name: Optional[str] = Query(default=None, description="Partial, case-insensitive match"),
    low_stock_only: bool = Query(default=False, description="Only return items at/under reorder level"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List medicine inventory across all PHCs, with optional filters."""
    return crud.list_inventory(conn, phc_id=phc_id, medicine_name=medicine_name, low_stock_only=low_stock_only)


@router.get("/{item_id}", response_model=schemas.InventoryOut)
def get_inventory_item(item_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    item = crud.get_inventory_item(conn, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory item not found")
    return item


@router.post("/update", response_model=schemas.InventoryOut)
def update_inventory(payload: schemas.InventoryUpdate, conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Upsert a medicine's stock level for a given PHC.
    Creates the inventory record if it does not already exist.
    """
    return crud.upsert_inventory(conn, payload.model_dump())


@router.post("/adjust", response_model=schemas.InventoryOut)
def adjust_inventory(payload: schemas.InventoryAdjust, conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Adjust an existing medicine's quantity by a relative delta
    (e.g. -5 when dispensed, +100 when restocked).
    """
    return crud.adjust_inventory(conn, payload.model_dump())
