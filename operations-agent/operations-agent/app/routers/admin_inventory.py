"""
Admin Dashboard CRUD endpoints for Medicine Inventory.

These endpoints are ADDITIVE ONLY and were created for the Manager's new
Admin Dashboard. They live at unprefixed paths (`/inventory`,
`/inventory/{id}`) and are completely separate from the existing
`/api/v1/inventory` endpoints defined in `app/routers/inventory.py`, which
are untouched and remain fully backward compatible.

Endpoints:
    GET    /inventory        - list all medicine inventory items
    GET    /inventory/{id}   - get a single inventory item by id
    POST   /inventory        - create a new inventory item
    PUT    /inventory/{id}   - partially update an inventory item
    DELETE /inventory/{id}   - delete an inventory item
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(tags=["Admin Dashboard - Medicines"])


@router.get("/inventory", response_model=list[schemas.InventoryOut])
def admin_list_inventory(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    medicine_name: Optional[str] = Query(default=None, description="Partial, case-insensitive match"),
    low_stock_only: bool = Query(default=False, description="Only return items at/under reorder level"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List all medicine inventory items, with optional filters."""
    return crud.list_inventory(conn, phc_id=phc_id, medicine_name=medicine_name, low_stock_only=low_stock_only)


@router.get("/inventory/{item_id}", response_model=schemas.InventoryOut)
def admin_get_inventory_item(item_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Get a single inventory item by id."""
    item = crud.get_inventory_item(conn, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory item with id {item_id} not found",
        )
    return item


@router.post("/inventory", response_model=schemas.InventoryOut, status_code=status.HTTP_201_CREATED)
def admin_create_inventory_item(
    payload: schemas.InventoryCreate,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """Create a new medicine inventory item for a PHC."""
    return crud.create_inventory_item(conn, payload.model_dump())


@router.put("/inventory/{item_id}", response_model=schemas.InventoryOut)
def admin_update_inventory_item(
    item_id: int,
    payload: schemas.InventoryPatch,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Update an inventory item by id.
    Only the fields present in the request body are changed.
    """
    data = payload.model_dump(exclude_unset=True)
    return crud.update_inventory_item_full(conn, item_id, data)


@router.delete("/inventory/{item_id}", response_model=schemas.DeleteResponse)
def admin_delete_inventory_item(item_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Delete an inventory item by id."""
    crud.delete_inventory_item(conn, item_id)
    return {"detail": "Inventory item deleted successfully", "id": item_id}
