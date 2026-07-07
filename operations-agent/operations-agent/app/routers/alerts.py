"""Low Stock Alerts and Redistribution Recommendation endpoints."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from app import schemas
from app.deps import get_db_conn
from app.services import redistribution

router = APIRouter(prefix="/api/v1/alerts", tags=["Alerts & Redistribution"])


@router.get("/low-stock", response_model=list[schemas.LowStockAlert])
def get_low_stock_alerts(conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Return every medicine that is at or below its reorder level across all
    PHCs, ranked with the most critical shortages first.
    """
    return redistribution.compute_low_stock_alerts(conn)


@router.get("/redistribution", response_model=list[schemas.RedistributionRecommendation])
def get_redistribution_recommendations(conn: sqlite3.Connection = Depends(get_db_conn)):
    """
    Recommend medicine transfers from PHCs with a safe surplus to PHCs
    running low, preferring donors in the same district.

    Example: PHC A has 10 Paracetamol left (below reorder level) while a
    nearby PHC has 100 available — this endpoint recommends transferring
    stock from the nearby PHC to PHC A.
    """
    return redistribution.compute_redistribution_recommendations(conn)
