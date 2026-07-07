"""
Unified `POST /api/v1/update` endpoint.

Provides a single dispatch point that routes a payload to the correct
resource-specific upsert logic based on a `resource` discriminator. This
complements (rather than replaces) the resource-specific `POST .../update`
endpoints, which remain the recommended integration point for typed clients.
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from app import crud, schemas
from app.deps import get_db_conn

router = APIRouter(prefix="/api/v1", tags=["Generic Update"])


@router.post("/update")
def generic_update(payload: schemas.GenericUpdateRequest, conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Update any PHC operational resource through one endpoint.

    Body shape:
        {
          "resource": "inventory" | "beds" | "doctors" | "tests" | "footfall",
          "data": { ... resource-specific fields ... }
        }
    """
    resource = payload.resource
    data = payload.data

    try:
        if resource == schemas.ResourceType.inventory:
            validated = schemas.InventoryUpdate(**data)
            return crud.upsert_inventory(conn, validated.model_dump())

        if resource == schemas.ResourceType.beds:
            validated = schemas.BedsUpdate(**data)
            return crud.upsert_beds(conn, validated.model_dump())

        if resource == schemas.ResourceType.doctors:
            validated = schemas.DoctorUpdate(**data)
            dump = validated.model_dump()
            dump["status"] = validated.status.value
            dump["shift"] = validated.shift.value
            return crud.upsert_doctor_attendance(conn, dump)

        if resource == schemas.ResourceType.tests:
            validated = schemas.TestUpdate(**data)
            return crud.upsert_test(conn, validated.model_dump())

        if resource == schemas.ResourceType.footfall:
            validated = schemas.FootfallUpdate(**data)
            return crud.upsert_footfall(conn, validated.model_dump())

    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported resource type: {resource}",
    )
