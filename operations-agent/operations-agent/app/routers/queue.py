"""
Patient Queue CRUD endpoints.

New resource added for the Manager's Admin Dashboard. Does not overlap with
any existing endpoint.

Endpoints:
    GET    /queue        - list all queue entries
    GET    /queue/{id}   - get a single queue entry by id
    POST   /queue        - create a new queue entry
    PUT    /queue/{id}   - partially update a queue entry
    DELETE /queue/{id}   - delete a queue entry
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(tags=["Patient Queue"])


@router.get("/queue", response_model=list[schemas.QueueOut])
def list_queue(
    phc_id: Optional[int] = Query(default=None, description="Filter by PHC id"),
    status_filter: Optional[schemas.QueueStatus] = Query(default=None, alias="status"),
    doctor_id: Optional[int] = Query(default=None, description="Filter by doctor id"),
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """List all patient queue entries, optionally filtered by PHC / status / doctor."""
    return crud.list_queue(
        conn,
        phc_id=phc_id,
        status_filter=status_filter.value if status_filter else None,
        doctor_id=doctor_id,
    )


@router.get("/queue/{queue_id}", response_model=schemas.QueueOut)
def get_queue_entry(queue_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Get a single queue entry by id."""
    entry = crud.get_queue_entry(conn, queue_id)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Queue entry with id {queue_id} not found",
        )
    return entry


@router.post("/queue", response_model=schemas.QueueOut, status_code=status.HTTP_201_CREATED)
def create_queue_entry(
    payload: schemas.QueueCreate,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Add a patient to the queue at a PHC.
    If `queue_number` is omitted, the next available number for that PHC
    is assigned automatically.
    """
    data = payload.model_dump()
    data["status"] = payload.status.value
    data["priority"] = payload.priority.value
    return crud.create_queue_entry(conn, data)


@router.put("/queue/{queue_id}", response_model=schemas.QueueOut)
def update_queue_entry(
    queue_id: int,
    payload: schemas.QueuePatch,
    conn: sqlite3.Connection = Depends(get_db_conn),
):
    """
    Update a queue entry by id.
    Only the fields present in the request body are changed.
    """
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") is not None:
        data["status"] = payload.status.value
    if data.get("priority") is not None:
        data["priority"] = payload.priority.value
    return crud.update_queue_entry(conn, queue_id, data)


@router.delete("/queue/{queue_id}", response_model=schemas.DeleteResponse)
def delete_queue_entry(queue_id: int, conn: sqlite3.Connection = Depends(get_db_conn)):
    """Delete a queue entry by id."""
    crud.delete_queue_entry(conn, queue_id)
    return {"detail": "Queue entry deleted successfully", "id": queue_id}
